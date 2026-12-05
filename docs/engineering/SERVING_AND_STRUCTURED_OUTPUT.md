# 推理引擎、Serving 选型与结构化输出实战指南

> **文档定位**：补齐 Agent 工程链路中最贴近底层算力的一环——**云端与端侧推理引擎选型、面向 Agent 负载的 Serving 专项调优、确定性结构化输出（约束解码）及升级验收闭环**。  
> **边界与前置阅读**：C++/Go 编排框架选型见 [`AGENT_FRAMEWORKS_CPP_GO.md`](../architecture/AGENT_FRAMEWORKS_CPP_GO.md)；本地微调见 [`LLM_FINETUNING_BEGINNER_GUIDE.md`](../training/LLM_FINETUNING_BEGINNER_GUIDE.md)；边缘硬件规范见 [`perception/edge_platforms/README.md`](../../perception/edge_platforms/README.md)；Serving+能力联合评测原理见 [`GBENCH_EVALUATION_DEEP_DIVE.md`](../architecture/GBENCH_EVALUATION_DEEP_DIVE.md)。
> **资料基准时间**：2026-12（vLLM / SGLang / llama.cpp 启动参数随小版本迭代较快，部署前请以 `--help` 输出为准）。

---

## 一、云端与端侧推理引擎全景选型

Agent 负载与普通单轮问答有三个显著差异：**极高的前缀重合度（静态 System Prompt + 多轮历史追加）、突发长上下文（大段工具输出/代码文件）与强结构化输出要求（JSON / Tool Call）**。选引擎必须紧扣这三个特征，而不是只看单条吞吐跑分。

### 1.1 云端 GPU 阵营

| 引擎 | 核心技术特点 | Agent 场景优势 | 主要短板 / 注意事项 | 典型适用场景 |
| :--- | :--- | :--- | :--- | :--- |
| **vLLM** | PagedAttention、Automatic Prefix Caching (APC)、Chunked Prefill、广泛支持各类模型与量化 | 模型首发支持最快、生态最成熟、OpenAI 兼容接口与 Tool Parser 覆盖广、支持 XGrammar / Outlines 约束解码 | 复杂多分支共享前缀调度略弱于树状 Radix 设计 | **绝大多数云端团队的默认首选**，尤其需要频繁切换新模型时 |
| **SGLang** | **RadixAttention**（基数树自动复用跨请求/多分支 KV Cache）、零开销 CPU 调度器、原生编译型 FSM（`xgrammar` / 压缩状态机） | **多轮 Agent、Tree-of-Thought、批量并行 Subagent 与高密度结构化输出**场景下吞吐和缓存复用极强 | 版本迭代快，需盯紧特定模型 Tool Parser 与量化核兼容性 | 高并发 Agent 平台、多分支搜索/评估裁判、结构化抽取重负载 |
| **TensorRT-LLM** | 算子级图融合、FP8/FP4 硬件极致优化（Hopper/Blackwell） | 同卡下极限 TTFT 与吞吐最优 | 编译 Engine 绑定具体 GPU 架构与模型形状，换模型/升级成本高 | 模型长期锁定、对单机极限 QPS 和 P99 延迟极度敏感的大规模产线 |

### 1.2 桌面与端侧阵营

| 引擎 | 核心技术特点 | 硬件甜点 | 结构化输出能力 | 典型适用场景 |
| :--- | :--- | :--- | :--- | :--- |
| **llama.cpp** | 零依赖 C/C++、GGUF 统一量化格式（Q4_K_M / Q8_0）、CPU/Metal/CUDA/Vulkan 全平台 | 跨平台桌面、车载/嵌入式、混合 CPU+GPU | **原生 GBNF 语法约束解码**（JSON Schema 自动转 GBNF） | 跨平台 C++20 Harness 内嵌（见 [`ON_DEVICE_HARNESS_DESIGN.md`](../architecture/ON_DEVICE_HARNESS_DESIGN.md)） |
| **MLX / `mlx-lm`** | Apple 官方框架、零拷贝统一内存（UMA）与 Metal 原生算子 | **Apple Silicon（Mac Studio / MacBook）** | 支持基础采样与外部语法器扩展，与本地 LoRA 微调无缝衔接 | Mac 本地开发推理 + 同机微调闭环（见 [`LLM_FINETUNING_BEGINNER_GUIDE.md`](../training/LLM_FINETUNING_BEGINNER_GUIDE.md)） |
| **LiteRT-LM / MNN-LLM** | 针对移动端 NPU/DSP/GPU 深度裁剪、极小包体积与低功耗调度 | Android（Pixel / 高通 / 联发科）、iOS、低功耗边缘板卡 | 受限，常需结合轻量端侧规则与 C++ 后置校验 | 手机/端侧开放助手（≤3B 模型，4096 上下文预算） |

### 1.3 量化选型经验基线

- **云端 Hopper/Ada GPU**：优先 **FP8**（精度损耗极小、吞吐翻倍）；显存紧张的 70B+ 模型可选 **AWQ INT4**（务必跑过工具调用回归再上线）。
- **端侧 / 桌面**：主力甜点位为 **Q4_K_M（GGUF）或 4-bit（MLX）**；对 1.5B–3B 超小模型，**严禁盲目压到 2-bit/3-bit**（会导致 JSON 括号闭合与工具参数抽取准确率断崖式下跌），必要时保留 Q6_K / Q8_0。

---

## 二、面向 Agent 负载的 Serving 专项调优

### 2.1 Prefix Caching / RadixAttention 命中铁律
多轮 Agent 每次调用都在上一轮末尾追加新消息，理论上 70%–90% 的输入 Token 都可以跳过 Prefill 计算。以下 4 个隐蔽坑点会**静默击穿缓存**：
1. **前缀动态污染**：System Prompt 开头塞入当前时间、随机 Request ID 或动态剩余步数（正确做法：放到最后一条 User 消息尾部 `<status_bar>`）。
2. **工具定义乱序**：每次请求由字典迭代动态序列化 `tools[]`，导致键顺序或工具排列变化（必须按名称确定性排序）。
3. **跨请求截断/重排历史**：滑窗裁剪时每轮都改动前部消息，导致整段前缀哈希失效（应采用分阶段压缩：仅在越过水位线时做一次定点摘要，而非每步微调前面消息）。
4. **KV Cache 容量不足被提前换出**：高并发下短 TTL 缓存块被挤出显存，表现为同一会话间隔 15 秒再发请求就重算全部 Prefill。

### 2.2 Chunked Prefill 与 Prefill/Decode 分离
- **痛点**：Agent 调用一次搜索或读文件工具，可能突然塞进 24K Token；如果推理引擎一次性做完 24K Prefill，同卡上正在流式输出的其他用户会被卡住数百毫秒（ITL 尖刺）。
- **对策**：云端 vLLM / SGLang 务必开启 **Chunked Prefill**（将大 Prefill 切成小块与 Decode 步交错执行）；高并发产线可进一步采用 **P/D Disaggregation（Prefill 与 Decode 实例分离）**，让长工具返回不再抖动交互式首字延迟。

### 2.3 Chat Template 与 Tool Call Parser 错配（最高发静默故障）
自部署开源模型（Qwen / DeepSeek / Llama / GLM）时，**一半以上的“模型变笨/不调工具”其实是 Serving 层的模板与解析器配错了**：
- 症状：模型输出纯文本问答完全正常，但一进多轮工具调用就吐出 `<tool_call>` 原始特殊 Token、参数截断或无限复读。
- 诊断闭环：不要靠肉眼猜，直接运行本仓 [`evals/benchmarks/golden_set.py`](../../evals/benchmarks/golden_set.py) 的 **Chat Template 成对隔离测试**——对照组纯文本通过而工具/多轮组失败时，直接定性为 `template_broken`（修 Serving 启动参数 `--chat-template` / `--tool-call-parser`），而非误判为模型能力不足（`model_weak`）。

### 2.4 KV Cache 显存预算速算

单条序列的 KV Cache 显存近似公式（含 GQA 分组查询注意力系数）：

$$\text{KV}_{\text{bytes}} \approx 2 \times L_{\text{layers}} \times N_{\text{kv\_heads}} \times D_{\text{head}} \times S_{\text{seq}} \times B_{\text{dtype}}$$

其中 $B_{\text{dtype}}$ 为单元素字节数（FP16/BF16 取 `2`，FP8 KV Cache 取 `1`）。  
**工程估算原则**：可用显存先扣除「模型权重 + 激活/CUDA Graph 预留（约 10%–15%）」，剩余显存除以单条平均上下文的 $\text{KV}_{\text{bytes}}$，即得不发生换出（Preemption）的**安全最大并发数**；长上下文 Agent 并发受限的瓶颈几乎总是 KV Cache 显存而非算力。

---

### 2.5 典型生产启动参数模板（vLLM / SGLang / llama.cpp）

```bash
# 1) vLLM（云端通用默认：开启前缀缓存 + Chunked Prefill + 工具解析器）
vllm serve Qwen/Qwen3-32B-FP8 \
  --host 0.0.0.0 --port 8000 \
  --tensor-parallel-size 2 \
  --enable-prefix-caching \
  --enable-chunked-prefill \
  --max-model-len 32768 \
  --gpu-memory-utilization 0.90 \
  --enable-auto-tool-choice \
  --tool-call-parser hermes

# 2) SGLang（多分支 Agent / 高密度结构化输出：默认启用 RadixAttention）
python3 -m sglang.launch_server \
  --model-path Qwen/Qwen3-32B-FP8 \
  --host 0.0.0.0 --port 30000 \
  --tp 2 \
  --context-length 32768 \
  --mem-fraction-static 0.88 \
  --tool-call-parser qwen25

# 3) llama.cpp（跨平台端侧/桌面：GGUF Q4_K_M + 前缀缓存复用）
llama-server \
  -m models/qwen2.5-3b-instruct-q4_k_m.gguf \
  --host 127.0.0.1 --port 8080 \
  --ctx-size 4096 \
  --parallel 2 \
  --cache-reuse 256
```

## 三、结构化输出与约束解码（Constrained Decoding）

当 Agent 需要输出严格 JSON、路由枚举、SQL 或固定参数协议时，有三条递进工程路线：

| 路线 | 工作方式 | 格式合规率 | 延迟开销 | 局限与适用场景 |
| :--- | :--- | :--- | :--- | :--- |
| **1. Prompt 软约束 + 重试** | 在提示词里写 JSON 示例，解析失败则把报错回灌重试 | 85%–98%（小模型极低） | 失败重试带来 2×–3× 延迟与 Token 浪费 | 仅适合原型验证，或云端超强模型非关键路径 |
| **2. 原生 Tool / Function Calling** | 依托模型后训练的工具调用格式 + Serving Parser 提取 | 95%–99.5% | 低 | 强依赖模型训练质量与服务端 Parser 精确匹配 |
| **3. 语法约束解码（FSM / CFG）** | 每步采样前用有限状态机/上下文无关文法屏蔽非法 Token（**GBNF / XGrammar / Outlines / llguidance**） | **100% 语法合规** | 现代预编译索引引擎开销已压至 **< 0.1ms/token** | 保证语法合法但**不保证语义正确**；Schema 写得过差会伤害模型推理质量 |

### 3.1 约束解码的 4 个高频坑点与最佳实践

1. **避免“强约束导致降智”：永远先思考、后结论**
   - 直接要求模型一上来就输出 `{"action": "approve", "reason": "..."}`，模型在没展开分析前就被迫先吐出结论 Token，准确率会明显下降。
   - **修正**：把自由文本推理字段放在 JSON **最前面**：`{"reasoning": "...", "action": "approve"}`，或在支持 Thinking 块的模型中允许自由思考后再对最终输出段加约束。
2. **Schema 必须扁平、克制**
   - 避免深层嵌套对象、`anyOf` 复杂联合、带回溯的长正则表达式（容易造成 FSM 编译耗时暴增或首次请求冷启动卡顿）。
   - 用显式 `enum` 替代模糊字符串，用清晰字段名承载语义（如 `severity_level` 比 `lvl` 更不易选错）。
3. **警惕 Token 边界分裂与空白死循环**
   - 严禁允许任意长度无上限空白符或无上限数组重复，否则小模型在语法合法前提下可能连续输出数千个空格或重复项直到打满 `max_tokens`；配置合理的 `maxItems` / `maxLength` 与输出 Token 硬上限。
4. **语法合规 ≠ 业务安全**
   - 约束解码只能保证 JSON 能被 `json.loads()` 解析且字段类型对，**绝不能替代业务层校验**（如金额范围、枚举权限、跨字段一致性与幂等键检查）。

---

### 3.2 “先思考、后结论”的约束 Schema 与 GBNF 示例

```json
{
  "type": "object",
  "additionalProperties": false,
  "required": ["reasoning", "action", "target_tool"],
  "properties": {
    "reasoning": { "type": "string", "maxLength": 400 },
    "action": { "type": "string", "enum": ["call_tool", "ask_user", "finish"] },
    "target_tool": { "type": ["string", "null"], "enum": ["search_docs", "create_ticket", null] }
  }
}
```

对应端侧 `llama.cpp` GBNF 语法（强制字段出现顺序，杜绝空白死循环）：

```ebnf
root        ::= "{" ws "\"reasoning\":" ws string "," ws "\"action\":" ws action "," ws "\"target_tool\":" ws tool "}"
action      ::= "\"call_tool\"" | "\"ask_user\"" | "\"finish\""
tool        ::= "\"search_docs\"" | "\"create_ticket\"" | "null"
string      ::= "\"" ([^"\\\x00-\x1F] | "\\" ["\\/bfnrt]){1,400} "\""
ws          ::= [ \t\n]{0,2}
```

## 四、Serving 升级与量化验收闭环

修改推理引擎版本、量化方式、KV Cache 精度（如 BF16 → FP8）或 Tool Parser，都属于高危变更，必须执行 **能力 + 延迟联合验收**（详见 [`GBENCH_EVALUATION_DEEP_DIVE.md`](../architecture/GBENCH_EVALUATION_DEEP_DIVE.md)）：

1. **双轴锁定**：在 [`evals/scaffold.py`](../../evals/scaffold.py) 中明确将引擎版本、量化档位、解码参数与 `serving_environment`、`load_shape` 全部锁入元数据，确保新旧实验具备可比性。
2. **模板成对冒烟**：先跑确定性 Golden Set + Chat Template 成对诊断，确认工具调用与特殊 Token 无静默退化。
3. **阶梯并发压测 + 统计有效性审计**：按目标 QPS 阶梯（如 1 / 4 / 16 / 32 并发）采集 TTFT、ITL、E2E 延迟与 Prefill Cache 命中率；使用 [`evals/metrics/statistics.py`](../../evals/metrics/statistics.py) 的 `tail_validity(n, p)` 与 `block_bootstrap_percentile_ci` 校验 P95/P99 置信区间，样本不足时严禁拿抖动毛刺做放量依据。
4. **验收通过标准（缺一不可）**：核心能力指标无统计学退化 + 结构化/工具调用 0 模板错误 + 目标并发下 P95 TTFT 与显存水位留有 ≥25% 安全冗余。
