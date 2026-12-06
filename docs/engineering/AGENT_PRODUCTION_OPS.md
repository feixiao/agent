# AI Agent 生产可观测性、运维与发布治理指南

> **文档定位**：覆盖 Agent 上线后的**可观测性埋点、SLO 与成本告警、多租户限流降级、变更灰度回滚、线上 Bad Case 数据飞轮**。  
> **边界与前置阅读**：单机 Harness 执行回路见 [`harness/05`](../../harness/05_harness_developer_implementation_notes.md)；离线评测指标与统计方法见 [`evals/README.md`](../../evals/README.md)；客户现场导入方法论见 [`CLAUDE_FDE_GUIDE.md`](../delivery/CLAUDE_FDE_GUIDE.md)；安全基线见 [`AGENT_SECURITY_THREAT_MODEL.md`](AGENT_SECURITY_THREAT_MODEL.md)。
> **资料基准时间**：2026-12（OTel GenAI Semantic Conventions 持续演进，接入前请核对所用 SDK 版本）。

---

## 一、全链路可观测性模型（Tracing & Telemetry）

传统微服务 APM 只看 HTTP 状态码与接口耗时，无法解释 Agent 的**多步概率轨迹退化**。生产级 Agent 必须以 **Session → Turn → Atomic Operation** 四层 Span 树记录完整因果链：

```mermaid
flowchart TD
    S["Session Span<br/>(tenant_id, user_id, subject_hash, scaffold_hash)"]
    S --> T1["Turn Span #1<br/>(step_index, agent_state, budget_remaining)"]
    S --> T2["Turn Span #2<br/>(step_index, breaker_reason)"]

    T1 --> L1["LLM Call Span<br/>(model, ttft_ms, cache_read_tokens, finish_reason)"]
    T1 --> R1["Retrieval Span<br/>(retriever, top_k, hit_scores, latency_ms)"]
    T1 --> G1["Guardrail Span<br/>(policy_id, verdict, pii_redacted_count)"]
    T1 --> W1["Tool Call Span<br/>(tool_name, idempotency_key, error_class, retry_count)"]
```

### 1.1 OpenTelemetry GenAI 必填属性契约

建议沿用 OpenTelemetry GenAI Semantic Conventions 命名风格，并强制补齐 Harness 运维字段：

| 层级 | 必填属性 | 运维用途 |
| :--- | :--- | :--- |
| **Session / Request** | `agent.session_id`、`tenant.id`、`eval.subject_hash`、`eval.scaffold_hash`、`routing.tier` | 租户归账；将线上异常精确锚定到模型版本（Subject）与提示词/工具脚手架版本（Scaffold） |
| **Turn** | `agent.turn.index`、`agent.state`、`agent.budget.steps_left`、`agent.breaker.reason` | 定位死循环、步数打满、连续报错熔断的具体轮次 |
| **LLM Call** | `gen_ai.system`、`gen_ai.request.model`、`gen_ai.usage.input_tokens`、`gen_ai.usage.output_tokens`、`gen_ai.usage.cache_read_tokens`、`gen_ai.usage.cache_creation_tokens`、`llm.ttft_ms`、`llm.tpot_ms`、`gen_ai.response.finish_reason` | 监控前缀缓存命中率、区分首字延迟 vs 生成速度、捕获 `length` 截断 |
| **Tool Call** | `tool.name`、`tool.args_hash`、`tool.idempotency_key`、`tool.error_class`（`expected` / `unexpected`）、`tool.duration_ms`、`tool.output_bytes` | 区分可自愈业务错误与底层基础设施故障；定位超大工具返回引发的上下文膨胀 |
| **Guardrail** | `guardrail.stage`（`input` / `tool_pre` / `output`）、`guardrail.verdict`、`guardrail.rule_id` | 统计误拦率与攻击频次，支撑安全审计 |

> **日志体积治理**：Trace 索引库只存结构化指标、哈希与截断摘要；原始 Prompt / Tool Payload 经脱敏后按 `trace_id` 异步落对象存储（S3/OSS），设置分租户 TTL（如 7–30 天），避免把完整长上下文直接写入高成本 APM 热索引。

### 1.2 线上轨迹与离线归因闭环

本仓库的离线评测底座可直接消费线上导出轨迹：
1. **导出转换**：将 OTel `Turn + LLM + Tool` Span 序列按时间戳映射为 `ATIF-v1.8`（见 [`evals/frameworks/harbor.py`](../../evals/frameworks/harbor.py)）或 `TrajectoryStep` 列表；
2. **首错定位**：使用 [`evals/prefix_regression/locator.py`](../../evals/prefix_regression/locator.py) 对失败长轨迹做前缀二分/扫描，锁定最早偏离步及故障层（`harness_template` / `tool_contract` / `model_reasoning` / `env_infra`），而非只看末端超时报错；
3. **误差隔离**：对 `tool.error_class == "unexpected"` 或端点超时/5xx 统一打标 `infra_required=True`（见 [`evals/metrics/reliability.py`](../../evals/metrics/reliability.py)），绝不混入模型质量分母。

---

### 1.3 最小可运行 OTel 埋点示例（Python）

```python
from opentelemetry import trace

tracer = trace.get_tracer("agent.harness")

def run_turn(session_id: str, tenant_id: str, subject_hash: str, scaffold_hash: str):
    with tracer.start_as_current_span("agent.session") as s_span:
        s_span.set_attributes({
            "agent.session_id": session_id,
            "tenant.id": tenant_id,
            "eval.subject_hash": subject_hash,
            "eval.scaffold_hash": scaffold_hash,
        })
        with tracer.start_as_current_span("agent.turn") as t_span:
            t_span.set_attributes({"agent.turn.index": 1, "agent.state": "EXECUTING"})
            with tracer.start_as_current_span("gen_ai.chat") as llm_span:
                # 调用模型后写入核心观测字段
                llm_span.set_attributes({
                    "gen_ai.request.model": "qwen3-32b",
                    "gen_ai.usage.input_tokens": 4200,
                    "gen_ai.usage.cache_read_tokens": 3500,
                    "gen_ai.usage.output_tokens": 180,
                    "llm.ttft_ms": 340,
                    "gen_ai.response.finish_reason": "tool_calls",
                })
            with tracer.start_as_current_span("agent.tool.call") as tool_span:
                tool_span.set_attributes({
                    "tool.name": "create_ticket",
                    "tool.idempotency_key": "create_ticket:a91f3c:8d02e1",
                    "tool.error_class": "none",  # none | expected | unexpected
                    "tool.output_bytes": 512,
                })
```

## 二、SLO、成本与缓存监控体系

### 2.1 四维核心指标矩阵

| 维度 | 核心指标 | 建议基线 / 告警原则 | 统计注意事项 |
| :--- | :--- | :--- | :--- |
| **可靠性** | 端到端任务完成率、$Pass^k$、熔断触发率（`CIRCUIT_BROKEN`）、基础设施错误率（`infra_required`） | 拆开监控「模型/逻辑失败」与「设施错误」；设施错误 > 1% 立即 P1 告警 | 避免把端点 429/503 算成模型退化 |
| **延迟** | TTFT P50/P95/P99、单步 Tool 耗时 P95、端到端任务墙钟耗时 | 交互式对话 TTFT P95 < 1.5s；后台异步任务盯紧墙钟超时率 | 用 [`evals/metrics/statistics.py`](../../evals/metrics/statistics.py) 的 `tail_validity(n, p, min_tail=10)` 校核样本量（评估 P99 至少需 $n \ge 1000$，否则不触发自动回滚） |
| **缓存经济性** | Prompt Cache 命中率（`cache_read_tokens / total_input_tokens`）、无效写入比（`cache_creation / cache_read`） | 稳态多轮 Agent 命中率应 > 60%–80%；跌破基线 15 个百分点触发告警 | 区分单轮短任务与多轮长会话分桶统计 |
| **成本与效率** | 单成功任务平均成本（Cost per Resolved Task）、平均步数（Turns/Task）、重试放大倍率 | 盯「每成功交付成本」而非单次调用单价；便宜小模型重试 5 次往往比一次做对更贵 | 结合 Token 单价与重试/失败浪费一并核算 |

### 2.2 生产高频异常 → 根因速查表

| 线上告警现象 | 最高概率根因 | 立即排查动作 |
| :--- | :--- | :--- |
| **Prompt Cache 命中率突然腰斩** | System Prompt 前缀混入时间戳/随机 ID；工具列表排序不稳定；超过缓存 TTL 才发下一轮 | 抓两条连续请求的完整前缀做字节级 `diff`；检查工具注册顺序是否已按名称排序（详见 [`kv-cache-design`](../../experiments/ai-agents-in-depth/skills/kv-cache-design/SKILL.md)） |
| **TTFT P99 飙升但模型负载未满** | 大体积 Tool 输出未截断撑爆 Prefill；未开启 Chunked Prefill；上游连接池耗尽 | 查 `tool.output_bytes` Top-10 与并发 Prefill 队列深度（详见 [`SERVING_AND_STRUCTURED_OUTPUT.md`](SERVING_AND_STRUCTURED_OUTPUT.md)） |
| **单任务成本飙升、步数拉满** | 外部工具持续返回模糊错误，模型反复微调参数重试；或缺少连续错误/重复调用熔断 | 按 `agent.breaker.reason` 与 `tool.name` 聚合，核查工具错误提示是否给出明确可操作修复建议 |
| **Tool Call 解析失败率突然上升** | 升级模型或推理引擎后 Chat Template / Tool Parser 错配 | 立即运行 [`evals/benchmarks/golden_set.py`](../../evals/benchmarks/golden_set.py) 的 Chat Template 成对隔离诊断（`template_broken` vs `model_weak`） |

---

### 2.3 核心告警规则示例（PromQL）

```yaml
groups:
  - name: agent-production-slo
    rules:
      # 1. 基础设施故障率 > 1%（与模型逻辑失败严格隔离）
      - alert: AgentInfraErrorSpike
        expr: |
          sum(rate(agent_requests_total{infra_required="true"}[5m]))
          / clamp_min(sum(rate(agent_requests_total[5m])), 1) > 0.01
        for: 5m
        labels: { severity: critical }

      # 2. 多轮会话 Prompt Cache 命中率跌破 55%
      - alert: AgentPromptCacheHitDrop
        expr: |
          sum(rate(gen_ai_usage_cache_read_tokens_total{turn_index!="1"}[15m]))
          / clamp_min(sum(rate(gen_ai_usage_input_tokens_total{turn_index!="1"}[15m])), 1) < 0.55
        for: 10m
        labels: { severity: warning }

      # 3. 交互式 TTFT P95 超 1.5s（仅在 10m 样本量 >= 200 时触发，防低流量毛刺）
      - alert: AgentTTFTP95Breach
        expr: |
          histogram_quantile(0.95, sum by (le) (rate(llm_ttft_seconds_bucket{mode="interactive"}[10m]))) > 1.5
          and sum(increase(llm_ttft_seconds_count{mode="interactive"}[10m])) >= 200
        for: 10m
        labels: { severity: warning }
```

## 三、多租户限流、预算与阶梯降级

### 3.1 四层预算与限流闸门

生产网关不能只限制 QPS（一次 Agent 请求可能衍生 15 次 LLM 调用 + 20 次工具调用），必须落实四层硬边界：

1. **租户入口限流**：按 Tenant 维度的并发 Session 数、RPM、TPM（输入+输出加权），防止单租户长上下文打满共享配额。
2. **单任务硬预算**：在 Harness 入口强绑定四元组 `(max_steps, max_wall_clock_sec, max_total_tokens, max_usd_cost)`，任一触顶立即优雅收尾并返还已产出的部分进度。
3. **工具并发槽位（Bulkhead 舱壁隔离）**：浏览器/代码沙箱/慢速外部 API 各自独立信号量，避免单个慢工具拖死整个 Worker 进程池。
4. **子代理派生配额**：限制最大派生深度（通常 $\le 2$）与单 Session 子任务总数，防递归扇出造成费用失控。

### 3.2 跨厂商故障转移与阶梯降级

参考 [`experiments/ai-agents-in-depth/chapter5/provider-failover/README.md`](../../experiments/ai-agents-in-depth/chapter5/provider-failover/README.md) 与 [`error-recovery`](../../experiments/ai-agents-in-depth/skills/error-recovery/SKILL.md)，生产路由按三级阶梯降级：

| 级别 | 触发条件 | 降级动作 | 约束条件 |
| :--- | :--- | :--- | :--- |
| **Level 0 正常态** | 主厂商健康、延迟在 SLO 内 | 主力路由（如规划用强模型、执行用均衡模型） | 保持同一会话粘性，避免中途切模型击穿前缀缓存 |
| **Level 1 跨厂商/模型切换** | 429 持续 > 30s、5xx > 5% 或 TTFT > 3×SLO | 自动切换热备端点/备用厂商；已生成半截的流式回合做原子丢弃并重放当前 Turn | 切模型时需校验备模型的 Tool Schema 兼容性；不可逆写工具依赖 `idempotency_key` 防重放 |
| **Level 2 能力降级** | 全线大模型不可用或租户预算告急 | 降级为确定性 Workflow / 规则路由 / 只读检索问答，关闭高成本自治循环与写工具 | 明确向前端透传降级状态标识，不静默返回低质幻觉 |

---

## 四、变更发布、Shadow 回放与灰度回滚

Agent 系统的“代码”不止是 Python/Go 源码，**四类变更都会显著改变线上行为**：

| 变更类别 | 典型改动 | 风险等级 | 强制发布门禁 |
| :--- | :--- | :--- | :--- |
| **A. 模型变更** | 切换模型版本、升级量化精度、修改 `temperature`/推理档位 | 极高 | 双轴固定 `ScaffoldSpec`，跑 Golden Set + Chat Template 成对测试 + 延迟压测 |
| **B. 提示词 / Skill 变更** | 修改 System Prompt、压缩策略、新增或改写 `SKILL.md` | 高 | 固定 `SubjectSpec`，验证 Cache 命中率无回归 + 离线轨迹回归 |
| **C. 工具契约变更** | 修改 Tool Schema、增删工具、改变工具错误返回格式 | 高 | 检查 L0/L1 Token 增量 + 工具调用参数单测 + 幂等性校验 |
| **D. Serving 变更** | 升级 vLLM/SGLang 版本、改并发/批处理参数 | 中-高 | 跑 `gbench` Serving+能力联合验收（防模板解析静默退化） |

### 标准化四步发布流

```mermaid
flowchart LR
    P1["1. 双轴版本锁<br/>evals.scaffold 校验<br/>禁止 Subject 与 Scaffold 混改"] --> P2["2. 离线回归门禁<br/>Golden Set + 历史 Bad Case 集<br/>Pass^k 与安全断言全绿"]
    P2 --> P3["3. Shadow / 回放对比<br/>1%~5% 线上只读流量旁路<br/>比对工具选择、延迟与成本"]
    P3 --> P4["4. Canary 灰度放量<br/>5% → 25% → 100%<br/>异常自动触发配置回滚"]
```

- **铁律**：严禁把模型升级和 Prompt 大改塞进同一次发布（[`evals/scaffold.py`](../../evals/scaffold.py) 会直接判定为 `both_changed_uninterpretable`）；
- **Shadow 安全红线**：旁路流量严禁真实执行有外部副作用的写工具（L2/L3 写工具在 Shadow 模式下必须走 Dry-Run Stub，只比对工具名与参数契约）。

---

## 五、线上 Bad Case → 评测集 / 后训练数据飞轮

线上故障如果没有回流机制，团队会陷入“修完一个 Prompt 又弄坏三个旧场景”的打地鼠循环：

1. **自动捕获（Trigger）**：满足以下任一条件自动进入候选队列——用户显式点踩/重试、触发 `CircuitBreaker`、人工接管（Escalation）、单任务耗时或成本超 P95 阈值、Guardrail 拦截。
2. **隐私脱敏与切片（Sanitize）**：在落盘前执行 PII 与凭证脱敏（姓名/手机号/Token/内部域名替换为稳定占位符），确保样本可安全供研发与评测使用。
3. **首错归因分流（Triage）**：用 [`evals/prefix_regression/locator.py`](../../evals/prefix_regression/locator.py) 定位首个出错步后按根因分流：
   - **模板/协议/工具边界问题** → 立即修 Harness/Tool 代码，并导出为 `PrefixRegressionCase` 固化进 CI Golden Set；
   - **推理习惯/过早宣称完成/格式漂移** → 积累为成对 `(chosen, rejected)` 偏好数据，按 [`bad-case-to-dpo`](../../experiments/ai-agents-in-depth/skills/bad-case-to-dpo/SKILL.md) 流程定期做 SFT/DPO 迭代。
4. **防回归闭环**：每新增一条线上 P1 Bad Case，必须伴随至少一条可自动复现的回归用例合入评测集。

---

## 六、上线前 Ops 核对清单

- [ ] 全链路 Trace 已覆盖 Session / Turn / LLM / Tool / Guardrail 四层，并携带 `subject_hash` 与 `scaffold_hash`。
- [ ] 原始 Prompt/Tool 大字段与指标索引分离存储，已完成 PII/密钥脱敏并配置 TTL。
- [ ] 监控看板已区分「模型/逻辑失败」与 `infra_required` 基础设施故障。
- [ ] Prompt Cache 命中率、单成功任务成本、熔断率、TTFT P95/P99 均已配置告警阈值。
- [ ] 单任务四重硬预算（步数 / 墙钟 / Token / 费用）与租户级 RPM/TPM 限流已在网关层强制生效。
- [ ] 外部写工具全部绑定 `idempotency_key`，确认重试与跨厂商切换不会重复触发副作用。
- [ ] Prompt、Tool Schema、Model 路由配置均支持不发版热回滚，且 Shadow 模式屏蔽全部写工具副作用。
- [ ] 线上 Bad Case 自动采样 → 脱敏 → `evals/` 回归集回流管道已跑通。
