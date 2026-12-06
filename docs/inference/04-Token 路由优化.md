# Token 路由优化

> **学习目标**：掌握多模型与多实例层面的路由架构设计（快路径规则、意图分类路由、级联升级、端云协同与前缀亲和路由），在保证任务成功率的前提下系统性降低推理时延与 Token 成本。
> **关联文档**：[`02-云端推理架构设计.md`](02-云端推理架构设计.md) · [`03-时延优化策略.md`](03-时延优化策略.md) · [`05-模型服务化案例.md`](05-模型服务化案例.md)

---

## 一、为什么需要 Token / 模型路由

线上真实流量具有显著的**二八分布**：在车载座舱与个人助手场景中，70%~80% 的请求是确定性单步指令（“空调调到 24 度”“播放周杰伦的歌”“总结这段文本”），只有 10%~20% 需要复杂多步规划、隐式意图推理或长文档分析。

若所有请求一律走顶级大模型：
- **时延浪费**：简单车控白白付出 1~3 秒云端 TTFT + 网络往返；
- **成本失控**：大模型单价往往是小模型的 10~30 倍，Token 账单线性膨胀；
- **可用性脆弱**：弱网/地库场景下纯云端方案直接不可用。

**路由优化的核心目标**：在不突破任务成功率红线的前提下，将**恰好够用的模型算力与 Token 预算**分配给每一条请求。

---

## 二、路由的四个核心策略维度

| 路由层次 | 核心决策问题 | 典型策略 | 主要收益 |
| :--- | :--- | :--- | :--- |
| **L0 规则/正则快路径** | 是否根本不需要 LLM？ | 词典/正则/轻量 NLU 命中高频明确指令 | 延迟 < 20ms，零 Token 成本，离线可用 |
| **L1 端云与隐私路由** | 在端侧跑还是云端跑？ | 按隐私等级（PII/车控状态）、网络可达性、时延 SLO 分流 | 隐私合规、地库离线可用、压低首响 |
| **L2 模型能力路由（Model Routing）** | 选小模型、中模型还是大模型？ | 分类器/Embedding 路由（如 RouteLLM）+ 预算/上下文长度约束 | 成本降低 50%~80%，吞吐显著提升 |
| **L3 级联升级（Cascading）** | 小模型答不好怎么办？ | 先走小模型，由校验器/置信度判定不通过再升级大模型 | 兼顾小模型低价与大模型准确率兜底 |

> **补充（L4 实例级 Prefix-Aware 路由）**：选定目标模型后，将请求转发到已缓存相同 System Prompt / 对话前缀 KV Cache 的计算节点，详见 [`02-云端推理架构设计.md`](02-云端推理架构设计.md)。

---

## 三、核心路由模式详解

### 3.1 静态预测路由 vs 级联路由（Routing vs Cascading）

```mermaid
flowchart LR
    Q["用户请求"] --> L0{"L0 规则快路径"}
    L0 -->|命中高频明确指令| EXEC["直接执行工具<br/>(< 20ms, 0 Token)"]
    L0 -->|未命中| CLS{"L1/L2 路由器<br/>隐私 · 复杂度 · 长度 · 预算"}
    CLS -->|简单/端侧可解| SMALL["端侧 / 轻量模型<br/>(如 Qwen2.5-3B / 7B)"]
    CLS -->|复杂推理 / 超长上下文| LARGE["云端大模型<br/>(如 70B+ / 旗舰 API)"]
    SMALL --> VER{"L3 确定性校验器<br/>Schema · 参数范围 · 置信度"}
    VER -->|校验通过| OUT["返回结果"]
    VER -->|格式非法 / 低置信度 / 越界| LARGE
    LARGE --> OUT
```

两种模式的工程权衡：
- **预测路由（Pre-Routing）**：请求前一步到位选模型，无二次调用延迟；但依赖路由器本身分类准确度，容易误判边界样本。
- **级联路由（Cascading）**：先用极快的小模型试跑，再由**零成本确定性校验器**（JSON Schema 校验、工具名白名单、参数范围检查、模型 Logprobs 均值置信度）决定是否升级大模型。
  - **最适合 Tool Calling / 结构化抽取场景**：因为工具调用的格式合法性与参数合法性可以在 1ms 内确定性验证，不会像开放问答那样难以自动判错。
  - **成本注意点**：级联失败的样本会产生“小模型 + 大模型”双重延迟，因此小模型首轮通过率必须足够高（通常需 ≥ 75%），整体 P95 延迟才会划算。

### 3.2 分类器 / 语义路由（Semantic & Trained Router）

关键词匹配（如 `if "代码" in prompt`）在真实业务中极易误杀（如“帮我看看空调错误代码 E03 什么意思”并不是写代码）。生产中通常采用以下两种升级方案：
1. **Embedding 语义路由**：预先为每类意图准备 20~50 条锚点样本并计算向量，在线计算余弦相似度匹配最近类别（耗时 5~15ms，易维护）；
2. **轻量分类器路由（如 DeBERTa / Qwen-0.5B 分类头 / RouteLLM）**：利用离线评测集上“小模型是否答对”的 0/1 标签直接训练二分类器，预测 $P(\text{small\_model\_correct} \mid x)$，根据业务成本阈值 $\tau$ 决定是否升级大模型。

### 3.3 Token 预算与上下文路由

除了选模型，路由层还需管理 **Token 预算（Token Budget）**：
- **超长上下文自动切换**：端侧小模型上下文窗口小（4K~8K）且长文 Prefill 慢，当估算输入 Token 超过阈值时自动路由至支持 128K 的云端长文模型；
- **动态 `max_tokens` 与思考模式控制**：车控工具调用限 `max_tokens=128` 且关闭长推理；代码重构与复杂规划才放开 `max_tokens=4096` 与推理模式；
- **高价值 Prompt Cache 对齐**：避免不同路由分支随意改动 System Prompt 模板，确保同一模型池内前缀缓存高命中。

---

## 四、可运行的多级路由器实现示例

下面给出一个结构完整、可直接运行的路由决策器（包含配置化的模型规格、规则快路径、隐私/离线约束、上下文长度门控、成本与复杂度打分、以及面向 Tool Calling 的级联升级校验）：

```python
from dataclasses import dataclass
from enum import Enum
import json
import re
from typing import Any, Callable


class Tier(str, Enum):
    FAST_RULE = "fast_rule"
    LOCAL_SMALL = "local_small"
    CLOUD_MEDIUM = "cloud_medium"
    CLOUD_LARGE = "cloud_large"


@dataclass(frozen=True)
class ModelSpec:
    tier: Tier
    model_id: str
    max_context_tokens: int
    est_ttft_ms: int
    cost_per_1k_tokens: float
    is_local: bool


@dataclass(frozen=True)
class RouteRequest:
    prompt: str
    estimated_input_tokens: int
    latency_budget_ms: int = 1500
    max_cost_usd: float = 0.05
    privacy_sensitive: bool = False
    network_online: bool = True


@dataclass(frozen=True)
class RouteDecision:
    tier: Tier
    model_id: str | None
    reason: str
    fast_result: dict[str, Any] | None = None


class MultiStageTokenRouter:
    """结合规则快路径、端云约束、复杂度/成本评分与级联校验的路由器"""

    # L0 确定性高频车控规则示例
    _FAST_RULES: list[tuple[re.Pattern[str], Callable[[re.Match[str]], dict[str, Any]]]] = [
        (
            re.compile(r"^(?:把)?空调(?:温度)?调到\s*(\d{2})\s*度?$"),
            lambda m: {"tool": "ac_control", "params": {"action": "set", "temperature": int(m.group(1))}},
        ),
        (
            re.compile(r"^(打开|关闭)(?:主驾)?座椅加热$"),
            lambda m: {
                "tool": "seat_control",
                "params": {"position": "driver", "feature": "heating", "enabled": m.group(1) == "打开"},
            },
        ),
    ]

    def __init__(self, specs: dict[Tier, ModelSpec]) -> None:
        self.specs = specs

    def _score_complexity(self, req: RouteRequest) -> float:
        """基于归一化长度与多意图/推理特征估算复杂度（0.0 ~ 1.0）"""
        length_score = min(1.0, req.estimated_input_tokens / 4000.0)
        text = req.prompt.lower()

        multi_clause = 0.25 if any(sep in text for sep in ("并且", "同时", "然后", "顺便", "如果")) else 0.0
        heavy_reasoning = (
            0.55
            if any(kw in text for kw in ("架构", "对比分析", "排查原因", "规划路线", "重构", "为什么"))
            else 0.0
        )
        return min(1.0, 0.35 * length_score + multi_clause + heavy_reasoning)

    def route(self, req: RouteRequest) -> RouteDecision:
        # L0: 确定性快路径（零 Token、极低延迟）
        cleaned = req.prompt.strip()
        for pattern, builder in self._FAST_RULES:
            match = pattern.match(cleaned)
            if match:
                result = builder(match)
                # 安全边界：越界温度不走快路径，交由模型/安全层处理
                temp = result.get("params", {}).get("temperature")
                if temp is None or 16 <= temp <= 30:
                    return RouteDecision(
                        tier=Tier.FAST_RULE,
                        model_id=None,
                        reason="matched_deterministic_fast_rule",
                        fast_result=result,
                    )

        # L1: 隐私或离线硬约束 → 强制端侧本地模型
        local_spec = self.specs[Tier.LOCAL_SMALL]
        if req.privacy_sensitive or not req.network_online:
            return RouteDecision(
                tier=Tier.LOCAL_SMALL,
                model_id=local_spec.model_id,
                reason="privacy_or_offline_constraint",
            )

        # L2: 过滤满足上下文长度、时延预算与成本预算的候选模型
        complexity = self._score_complexity(req)
        desired_order = (
            [Tier.LOCAL_SMALL, Tier.CLOUD_MEDIUM, Tier.CLOUD_LARGE]
            if complexity < 0.35
            else [Tier.CLOUD_MEDIUM, Tier.CLOUD_LARGE, Tier.LOCAL_SMALL]
            if complexity < 0.70
            else [Tier.CLOUD_LARGE, Tier.CLOUD_MEDIUM, Tier.LOCAL_SMALL]
        )

        for tier in desired_order:
            spec = self.specs[tier]
            est_cost = (req.estimated_input_tokens / 1000.0) * spec.cost_per_1k_tokens
            if (
                req.estimated_input_tokens <= spec.max_context_tokens
                and spec.est_ttft_ms <= req.latency_budget_ms
                and est_cost <= req.max_cost_usd
            ):
                return RouteDecision(
                    tier=tier,
                    model_id=spec.model_id,
                    reason=f"complexity={complexity:.2f}_within_budget",
                )

        # 兜底：选上下文放得下且最便宜的可用模型
        fallback = min(
            (s for s in self.specs.values() if req.estimated_input_tokens <= s.max_context_tokens),
            key=lambda s: s.cost_per_1k_tokens,
            default=self.specs[Tier.CLOUD_LARGE],
        )
        return RouteDecision(tier=fallback.tier, model_id=fallback.model_id, reason="budget_fallback")

    @staticmethod
    def should_escalate_tool_output(raw_output: str, allowed_tools: set[str]) -> bool:
        """L3 级联校验：小模型输出非法 JSON 或未知工具时触发升级大模型"""
        try:
            obj = json.loads(raw_output)
        except json.JSONDecodeError:
            return True
        if not isinstance(obj, dict):
            return True
        tool = obj.get("tool")
        params = obj.get("params")
        if tool not in allowed_tools or not isinstance(params, dict):
            return True
        if tool == "ac_control" and "temperature" in params:
            temp = params["temperature"]
            if not isinstance(temp, (int, float)) or not (16 <= temp <= 30):
                return True
        return False


# 使用示例（模型实例由独立服务池常驻托管，路由层只传递 model_id，绝不在请求中加载权重）
DEFAULT_SPECS = {
    Tier.LOCAL_SMALL: ModelSpec(Tier.LOCAL_SMALL, "qwen2.5-3b-instruct-q4", 8192, 180, 0.0, True),
    Tier.CLOUD_MEDIUM: ModelSpec(Tier.CLOUD_MEDIUM, "qwen2.5-14b-instruct", 32768, 450, 0.001, False),
    Tier.CLOUD_LARGE: ModelSpec(Tier.CLOUD_LARGE, "qwen2.5-72b-instruct", 131072, 900, 0.008, False),
}
```

---

## 五、路由效果评估指标

路由策略上线必须通过离线回放与线上 A/B 验收，避免“省了钱却把成功率打崩”：

| 指标 | 定义 | 目标方向 |
| :--- | :--- | :--- |
| **综合成本降幅** | 对比“全量走大模型基线”的每千次请求平均 Token 费用 | 显著下降（典型目标 -40% ~ -70%） |
| **质量保持率（Quality Retention）** | 路由系统任务成功率 / 全量大模型任务成功率 | ≥ 98%~99%（车控安全类误控率绝不恶化） |
| **L0 / 小模型拦截率** | 无需升级到大模型即正确完成的请求占比 | 越高越好，同时监控升级触发率（Escalation Rate） |
| **路由自身开销** | 分类器/Embedding 推理耗时 + 级联重试带来的尾延迟增量 | 分类耗时 < 20ms；整体 P95 延迟低于纯大模型基线 |

---

## 六、核心要点总结

1. **路由层绝不加载模型权重**：路由只做轻量决策与流量分发，模型常驻在端侧或云端服务池中。
2. **规则快路径 + 轻量小模型 + 级联校验**是座舱与 Agent 工具调用场景性价比最高的组合。
3. **关键词规则只是冷启动**：线上稳定后应基于离线评测日志训练二分类/语义路由器，持续校准成本-质量帕累托前沿。
4. **隐私与离线属于硬约束**：必须高于成本与复杂度打分，优先拦截在端侧闭环。
