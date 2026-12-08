# 深入 AI Agent 工程与专家体系 (Agent in Depth)

> **核心公式**：$$\text{Agent} = \text{Model（概率模型引擎）} + \text{Harness（确定性工程底盘）}$$
>
> 商业级 Agent 的本质，是用确定性的 Harness 工程对抗模型单步不确定性的复合放大（$Pass^k = p^k$）。本仓库是面向工程落地与架构进阶的 **AI Agent 全栈专家实战体系**——覆盖编排模式、确定性微内核、五层生态协议、记忆与数据工程、评测归因、端云推理优化、后训练对齐（SFT/DPO/GRPO）、生产安全运维与跨语言（Python / C++20 / Go）垂类落地。
>
> 全仓知识库总索引与高频架构决策速查表见 [`docs/README.md`](docs/README.md)；分阶段闯关打卡清单见 [`todolist.md`](todolist.md)；AI 产品经理方法论见 [`AI-Agent-Product-Manager-Guide.md`](AI-Agent-Product-Manager-Guide.md)；AI 协作与工程规范见 [`AGENT.md`](AGENT.md)；零基础速通先看 [`docs/books/AI-Agents-in-Depth-QuickStart.md`](docs/books/AI-Agents-in-Depth-QuickStart.md)。

---

## 🧭 按角色快速入口

| 你的角色 / 目标 | 推荐直达路径 |
| :--- | :--- |
| **体系入门 / 全局速览** | [`docs/books/AI-Agents-in-Depth-QuickStart.md`](docs/books/AI-Agents-in-Depth-QuickStart.md) → [`todolist.md`](todolist.md) → [`patterns/README.md`](patterns/README.md) → [`core/README.md`](core/README.md) |
| **AI 产品经理 / 技术负责人** | [`AI-Agent-Product-Manager-Guide.md`](AI-Agent-Product-Manager-Guide.md) → [`AI-Agent-Application-Development-Guide.md`](AI-Agent-Application-Development-Guide.md) → [`todolist.md`](todolist.md) |
| **Harness 内核与架构师** | [`harness/README.md`](harness/README.md)（`01`–`05` 全套）→ [`docs/architecture/01_general_agent_harness_architecture_specification.md`](docs/architecture/01_general_agent_harness_architecture_specification.md) → [`docs/architecture/AGENT_PROTOCOLS_LANDSCAPE.md`](docs/architecture/AGENT_PROTOCOLS_LANDSCAPE.md) → [`docs/architecture/OMP_VS_CLAUDE_CODE_COMPARISON.md`](docs/architecture/OMP_VS_CLAUDE_CODE_COMPARISON.md) |
| **端侧 / C++20 / 多模态工程师** | [`docs/architecture/ON_DEVICE_HARNESS_DESIGN.md`](docs/architecture/ON_DEVICE_HARNESS_DESIGN.md) → [`docs/architecture/02_personal_voice_assistant_harness_architecture.md`](docs/architecture/02_personal_voice_assistant_harness_architecture.md) → [`core/native_cpp/README.md`](core/native_cpp/README.md) → [`perception/edge_platforms/README.md`](perception/edge_platforms/README.md) → [`mac_standalone_tts/README.md`](mac_standalone_tts/README.md) |
| **评测、推理与微调工程师** | [`evals/README.md`](evals/README.md) → [`docs/engineering/SERVING_AND_STRUCTURED_OUTPUT.md`](docs/engineering/SERVING_AND_STRUCTURED_OUTPUT.md) → [`docs/inference/`](docs/inference/) → [`docs/training/00-模型训练与微调.md`](docs/training/00-模型训练与微调.md) · [`docs/training/LLM_FINETUNING_BEGINNER_GUIDE.md`](docs/training/LLM_FINETUNING_BEGINNER_GUIDE.md) → [`docs/data/`](docs/data/) |
| **生产运维 / 安全 / FDE 工程师** | [`docs/engineering/AGENT_PRODUCTION_OPS.md`](docs/engineering/AGENT_PRODUCTION_OPS.md) → [`docs/engineering/AGENT_SECURITY_THREAT_MODEL.md`](docs/engineering/AGENT_SECURITY_THREAT_MODEL.md) → [`docs/delivery/CLAUDE_FDE_GUIDE.md`](docs/delivery/CLAUDE_FDE_GUIDE.md) |

---

## 🎓 AI Agent 全栈专家成长路径（Stage 1 – Stage 8）

本路径按工业级 Agent 系统的真实工程层级组织，覆盖从概率失效建模到生产级端云部署的完整能力闭环。每个阶段均对应仓内权威文档、白盒代码与可验证的工程过关标准：

```text
┌────────────────────────────────────────────────────────────────────────────┐
│  基础与内核层                                                                │
│  Stage 1 失效模型与编排模式  ──►  Stage 2 确定性 Harness 内核与五层生态协议    │
└─────────────────────────────────────┬──────────────────────────────────────┘
                                      ▼
┌────────────────────────────────────────────────────────────────────────────┐
│  数据与评测层                                                                │
│  Stage 3 上下文、记忆与数据工程 ──► Stage 4 评测基准、双轴锁定与首错归因飞轮   │
└─────────────────────────────────────┬──────────────────────────────────────┘
                                      ▼
┌────────────────────────────────────────────────────────────────────────────┐
│  算力与模型层                                                                │
│  Stage 5 端云推理优化与约束解码 ──► Stage 6 模型微调与后训练对齐 (SFT/DPO/GRPO)│
└─────────────────────────────────────┬──────────────────────────────────────┘
                                      ▼
┌────────────────────────────────────────────────────────────────────────────┐
│  生产与落地层                                                                │
│  Stage 7 生产运维、安全治理与交付 ──► Stage 8 跨语言端云底座与垂类系统落地     │
└────────────────────────────────────────────────────────────────────────────┘
```

### Stage 1 · 失效模型与编排模式（Workflow vs Agent）
- **核心问题**：量化多步误差复合衰减（$Pass^k = p^k$，单步 $p=95\%$ 连续 10 步仅剩 $59.8\%$）；划清确定性 Workflow（~80% 业务流）与开放式 Agent 循环的边界。
- **权威深读**：[`docs/books/AI-Agents-in-Depth-QuickStart.md`](docs/books/AI-Agents-in-Depth-QuickStart.md)（12 大排雷归因地图）· [`docs/design_patterns/README.md`](docs/design_patterns/README.md) · [`docs/books/README.md`](docs/books/README.md)
- **代码与实验**：[`patterns/README.md`](patterns/README.md)（[LangChain](patterns/langchain/ReadMe.md) / [AutoGen 0.4+](patterns/autogen/ReadMe.md) 8 大模式对照）· [`experiments/ai-agents-in-depth/chapter1/README.md`](experiments/ai-agents-in-depth/chapter1/README.md)
- **验收标准**：能用单步可靠性公式评估给定多步流程的可行性，并独立实现 Chaining、Routing、Reflection、Tool Use 与 Multi-Agent 编排。

### Stage 2 · 确定性 Harness 内核与五层生态协议
- **核心问题**：消除大框架带来的“高线束税（High Harness Tax）”，用极简白盒底盘实现状态机控制、死循环熔断、KV-Cache 前缀静止、工具沙箱幂等与渐进式协议治理（Model Wire × MCP × ACP × A2A × Skills）。
- **权威深读**：[`harness/README.md`](harness/README.md)（`01`–`05` 全套，重点精读 [`04_hermes_agent_harness_deep_dive.md`](harness/04_hermes_agent_harness_deep_dive.md) 与 [`05_harness_developer_implementation_notes.md`](harness/05_harness_developer_implementation_notes.md)）· [`docs/architecture/01_general_agent_harness_architecture_specification.md`](docs/architecture/01_general_agent_harness_architecture_specification.md) · [`docs/architecture/AGENT_PROTOCOLS_LANDSCAPE.md`](docs/architecture/AGENT_PROTOCOLS_LANDSCAPE.md)
- **代码与实验**：[`core/README.md`](core/README.md) · [`tools/README.md`](tools/README.md) · [`harness/examples/`](harness/examples/) · [`experiments/ai-agents-in-depth/chapter4/README.md`](experiments/ai-agents-in-depth/chapter4/README.md)
- **验收标准**：跑通 `uv run python -m unittest discover tests` 与 `harness/examples/` 最小内核，能按 `harness/05` 的 27 项走查清单审计自研 Agent 运行时。

### Stage 3 · 上下文工程、检索增强与长期记忆
- **核心问题**：解决长对话上下文腐化、RAG 召回漏检与跨会话记忆冲突/漂移，构建指令数据工程与知识注入流水线。
- **权威深读**：[`docs/data/01-高质量指令数据构造方法.md`](docs/data/01-高质量指令数据构造方法.md) · [`docs/data/02-领域知识注入案例.md`](docs/data/02-领域知识注入案例.md) · [`docs/data/03-长期记忆机制设计.md`](docs/data/03-长期记忆机制设计.md)
- **代码与实验**：[`core/context/`](core/context/) · [`core/memory/`](core/memory/) · [`experiments/ai-agents-in-depth/chapter2/README.md`](experiments/ai-agents-in-depth/chapter2/README.md)（上下文工程）· [`experiments/ai-agents-in-depth/chapter3/README.md`](experiments/ai-agents-in-depth/chapter3/README.md)（BM25 / HNSW / Hybrid+Rerank / Contextual Retrieval / RAPTOR / GraphRAG / User Memory 12 个实验）
- **验收标准**：能区分“事实日志”与“可变记忆索引”，完成混合检索 + 重排管线并压测跨会话记忆更新与隔离行为。

### Stage 4 · 评测基准、双轴锁定与首错归因飞轮
- **核心问题**：避免“凭感觉调 Prompt”和假回归，用 Subject/Scaffold 双轴版本锁定、$Pass^k$ / 尾延迟审计与前缀回归二分法（Prefix Regression）精准定位长轨迹首个偏离步（First Mistake）。
- **权威深读**：[`evals/README.md`](evals/README.md) · [`docs/architecture/EVAL_FRAMEWORKS_COMPARISON.md`](docs/architecture/EVAL_FRAMEWORKS_COMPARISON.md) · [`docs/architecture/GBENCH_EVALUATION_DEEP_DIVE.md`](docs/architecture/GBENCH_EVALUATION_DEEP_DIVE.md) · [`docs/training/04-评测集建设与 badcase 归因.md`](docs/training/04-评测集建设与%20badcase%20归因.md)
- **代码与实验**：[`evals/scaffold.py`](evals/scaffold.py) · [`evals/prefix_regression/`](evals/prefix_regression/) · [`evals/frameworks/`](evals/frameworks/)（Inspect AI / Harbor ATIF）· [`experiments/ai-agents-in-depth/chapter7/README.md`](experiments/ai-agents-in-depth/chapter7/README.md)
- **验收标准**：建立包含 Golden Set + 回归门禁的自动化评测集，能将线上 Badcase 按六维归因回流至提示词、工具契约或训练集。

### Stage 5 · 端云推理优化、Token 路由与结构化输出
- **核心问题**：拆解 TTFT / TPOT / E2E 延迟瓶颈，选型端云推理引擎（vLLM / SGLang / TRT-LLM / llama.cpp / MLX / LiteRT-LM），落地 Prefix-Aware 调度、端云级联路由与 FSM/GBNF 语法约束解码。
- **权威深读**：[`docs/engineering/SERVING_AND_STRUCTURED_OUTPUT.md`](docs/engineering/SERVING_AND_STRUCTURED_OUTPUT.md) · [`docs/inference/01-本地推理优化.md`](docs/inference/01-本地推理优化.md) · [`docs/inference/02-云端推理架构设计.md`](docs/inference/02-云端推理架构设计.md) · [`docs/inference/03-时延优化策略.md`](docs/inference/03-时延优化策略.md) · [`docs/inference/04-Token 路由优化.md`](docs/inference/04-Token%20路由优化.md) · [`docs/inference/05-模型服务化案例.md`](docs/inference/05-模型服务化案例.md)
- **代码与实验**：[`perception/edge_platforms/README.md`](perception/edge_platforms/README.md) · [`evals/metrics/`](evals/metrics/)
- **验收标准**：能针对给定延迟/吞吐 SLO 制定端云路由与量化方案，并用结构化约束解码将工具调用 JSON 合法率稳定压至接近 100%。

### Stage 6 · 模型微调与后训练对齐（MLX / SFT / DPO / GRPO）
- **核心问题**：把握 Prompt → RAG → SFT → DPO → GRPO 的投入产出边界，掌握回复区损失掩码（Completion-Only Loss）、防灾难性遗忘配比、On-Policy 偏好构造与多维可验证奖励（GRPO）。
- **权威深读**：[`docs/training/00-模型训练与微调.md`](docs/training/00-模型训练与微调.md) · [`docs/training/LLM_FINETUNING_BEGINNER_GUIDE.md`](docs/training/LLM_FINETUNING_BEGINNER_GUIDE.md) · [`docs/training/01-SFT 有监督微调实战.md`](docs/training/01-SFT%20有监督微调实战.md) · [`docs/training/02-DPO 直接偏好优化实战.md`](docs/training/02-DPO%20直接偏好优化实战.md) · [`docs/training/03-GRPO Group Relative Policy Optimization.md`](docs/training/03-GRPO%20Group%20Relative%20Policy%20Optimization.md)
- **代码与实验**：[`experiments/mlx-finetune-lab/README.md`](experiments/mlx-finetune-lab/README.md) · [`experiments/ai-agents-in-depth/chapter8/README.md`](experiments/ai-agents-in-depth/chapter8/README.md) · [`experiments/ai-agents-in-depth/chapter9/README.md`](experiments/ai-agents-in-depth/chapter9/README.md)
- **验收标准**：在本地或单卡环境跑通一次含负样本/防泄漏切分的微调验收实验，并在独立评测集上验证领域指标提升且通用能力无显著回退。

### Stage 7 · 生产可观测性、安全威胁模型与企业交付
- **核心问题**：补齐生产上线最后一公里——OTel 四层 Trace、SLO/成本/缓存命中率告警、多租户限流降级与 Shadow 灰度；防御 Prompt/MCP/Memory 投毒、PEDO、凭证外泄等七大攻击面，落地 L0–L3 分级审批与 FDE 试点交付方法论。
- **权威深读**：[`docs/engineering/AGENT_PRODUCTION_OPS.md`](docs/engineering/AGENT_PRODUCTION_OPS.md) · [`docs/engineering/AGENT_SECURITY_THREAT_MODEL.md`](docs/engineering/AGENT_SECURITY_THREAT_MODEL.md) · [`docs/delivery/CLAUDE_FDE_GUIDE.md`](docs/delivery/CLAUDE_FDE_GUIDE.md) · [`AI-Agent-Application-Development-Guide.md`](AI-Agent-Application-Development-Guide.md) · [`AI-Agent-Product-Manager-Guide.md`](AI-Agent-Product-Manager-Guide.md)
- **代码与实验**：[`core/sandbox/`](core/sandbox/) · [`core/loop/`](core/loop/) · [`experiments/ai-agents-in-depth/skills/README.md`](experiments/ai-agents-in-depth/skills/README.md)（22 个生产级 Agent Skills）
- **验收标准**：为高风险写工具建立唯一幂等键 + L3 HITL 审批门禁，并能输出完整的链路追踪、成本账单与红队回归报告。

### Stage 8 · 跨语言端云底座与垂类系统落地
- **核心问题**：突破纯 Python 原型天花板——端侧/车载/机器人用 C++20 零 GC 内核（`libagent_harness` + C ABI），云端高并发网关用 Go（`cloudwego/eino`），并将体系落地到终端 Coding Agent（Claude Code × OMP 阶梯降模）、智能座舱与端侧音视频多模态场景。
- **权威深读**：[`docs/architecture/AGENT_FRAMEWORKS_CPP_GO.md`](docs/architecture/AGENT_FRAMEWORKS_CPP_GO.md) · [`docs/architecture/ON_DEVICE_HARNESS_DESIGN.md`](docs/architecture/ON_DEVICE_HARNESS_DESIGN.md) · [`docs/architecture/02_personal_voice_assistant_harness_architecture.md`](docs/architecture/02_personal_voice_assistant_harness_architecture.md) · [`docs/architecture/OMP_VS_CLAUDE_CODE_COMPARISON.md`](docs/architecture/OMP_VS_CLAUDE_CODE_COMPARISON.md) · [`docs/multimodal/AUDIO_VIDEO_MULTIMODAL_HANDBOOK.md`](docs/multimodal/AUDIO_VIDEO_MULTIMODAL_HANDBOOK.md)
- **代码与实验**：[`core/native_cpp/README.md`](core/native_cpp/README.md) · [`apps/cockpit_agent/ReadMe.md`](apps/cockpit_agent/ReadMe.md) · [`experiments/ai-agents-in-depth/chapter5/README.md`](experiments/ai-agents-in-depth/chapter5/README.md)（Coding Agent）· [`experiments/ai-agents-in-depth/chapter6/README.md`](experiments/ai-agents-in-depth/chapter6/README.md) · [`experiments/ai-agents-in-depth/chapter10/README.md`](experiments/ai-agents-in-depth/chapter10/README.md)（多 Agent 协作）· [`perception/labs/README.md`](perception/labs/README.md) · [`mac_standalone_tts/README.md`](mac_standalone_tts/README.md)
- **验收标准**：能编排端云双环（端侧毫秒级规则/小模型短路 + 云端脱敏升级），并编译运行 C++20 Harness 单测或端到端垂类 Demo。

---

## ⚡ 快速启动与验证（uv 管理）

> **无独立 GPU 也可运行**：核心运行时 `core/` 零第三方依赖，实验套件支持配置云端 API（OpenAI / DeepSeek / Kimi 等）或本地 [Ollama](https://ollama.com/)（如 `qwen2.5:3b`）。

```bash
# 1. 配置环境变量（提供 Ollama / OpenAI 开箱即用模板）
cp .env.example .env

# 2. 安装基础运行时与依赖
uv sync

# 3. 运行核心底座单元测试（验证 Python Harness 基线）
uv run python -m unittest discover tests

# 4. 按需安装扩展模块（设计模式 / 章节实验 / 评测套件）
uv sync --extra patterns               # LangChain + AutoGen 0.4+
uv sync --extra ch1                    # 第 1 章实验依赖（可替换为 ch2 ~ ch10）
uv sync --extra evals                  # 评测套件

# 5. 运行章节实验示例
uv run python experiments/ai-agents-in-depth/chapter1/context/main.py --help

# 6. 构建并验证原生 C++20 Harness 底盘与微秒级基准
cmake -S core/native_cpp -B core/native_cpp/build && cmake --build core/native_cpp/build
ctest --test-dir core/native_cpp/build --output-on-failure
./core/native_cpp/build/harness_benchmark 5000
```

---

## 🗺️ 仓库目录全景导航

```text
agent/
├── docs/                          # 【知识库总控】统一文档中心与理论/架构/训练/推理/交付知识库
│   ├── README.md                  # 知识库总索引与高频架构决策速查表
│   ├── books/                     # 经典理论与电子书：《深入理解 AI Agent》、《智能体设计模式》、《AI Agent 开发实战》
│   ├── design_patterns/           # 8 大设计模式原理与架构文档（对应 xindoo/agentic-design-patterns）
│   ├── architecture/              # Harness 速览与规范（01/02）、协议全景、端侧设计、C++/Go 选型、OMP vs Claude Code、Eval 对比
│   ├── engineering/               # 生产可观测性与运维 (Ops)、安全威胁模型与权限治理、Serving 选型与约束解码
│   ├── training/                  # 模型微调与后训练指南（M4 Max MLX 入门、SFT、DPO、GRPO、评测集与 badcase 归因）
│   ├── data/                      # 指令数据构造、领域知识注入、长期记忆机制设计
│   ├── inference/                 # 推理优化：本地推理、云端推理架构、时延优化、Token 路由、模型服务化
│   ├── multimodal/                # 音视频多模态端侧手册
│   └── delivery/                  # 企业级交付与 FDE 实战方法论 (CLAUDE_FDE_GUIDE.md)
│
├── harness/                       # 【Harness 核心专题库】01~05 深度体系文档与白盒代码示例
│   ├── README.md                  # Harness 全景导读与 6 步学习路线
│   ├── 01_core_concepts_and_components.md           # 7 大核心子系统
│   ├── 02_edge_vs_cloud_harness.md                  # 端云差异与双环协同架构
│   ├── 03_open_source_projects_guide.md             # 8 大开源项目源码精读指南
│   ├── 04_hermes_agent_harness_deep_dive.md         # Hermes Agent 工业级架构深度解析
│   ├── 05_harness_developer_implementation_notes.md # 开发者逐模块实施规格与 27 项走查清单
│   └── examples/                  # 纯 Python 最小 Harness 与端侧规则短路仲裁器示例
│
├── core/                          # 【核心底座】自主研发 Agent 运行时与 Harness 引擎
│   ├── README.md                  # Python 零依赖白盒基线导读
│   ├── context/                   # 上下文工程：Prompt Cache 前缀对齐、Token 预算、状态栏尾置
│   ├── loop/                      # 执行循环：显式状态机、死循环检测、三道熔断器
│   ├── memory/                    # 记忆管理：短期工作区 (WorkingMemory) 抽象
│   ├── planning/                  # 任务规划：DAG 依赖解析
│   ├── reflection/                # 反思机制：ValidationResult 校验契约
│   ├── sandbox/                   # 安全沙箱：工具执行返回契约与写操作幂等键注入
│   └── native_cpp/                # 【C++20 跨端核心】libagent_harness + C ABI + 单测 + 微基准
│
├── tools/                         # 工具注册协议与网关
│   ├── README.md                  # ToolRegistry 实现说明与实战入口
│   ├── __init__.py                # 极简 ToolRegistry 装饰器与 Schema 导出
│   ├── builtin/                   # [规划占位] 内置高频原语
│   └── mcp_servers/               # [规划占位] MCP 服务封装（实战见 experiments/ai-agents-in-depth/chapter4/）
│
├── evals/                         # 【评测与数据飞轮】对标 gbench / Inspect AI / Harbor
│   ├── README.md                  # 评测底座总览与快速验证
│   ├── scaffold.py                # Subject vs Scaffold 双轴版本锁定与可比性仲裁
│   ├── benchmarks/                # 确定性 Golden Set 冒烟集与 Chat Template 成对隔离诊断
│   ├── metrics/                   # Pass^k / Pass@k / tail_validity 尾延迟审计 / infra_required 诚实上报
│   ├── frameworks/                # Inspect AI 与 Harbor (ErrorPolicy / ATIF-v1.8) 契约适配器
│   └── prefix_regression/         # 故障归因：前缀回归二分定位首个偏离错误 (First Mistake)
│
├── patterns/                      # 【模式工程实战】源自 xindoo/agentic-design-patterns 的 8 大模式多框架对照
│   ├── langchain/                 # LangChain 实现
│   └── autogen/                   # AutoGen 0.4+ 实现与 quickstart
│
├── experiments/                   # 【书籍配套实验库】《深入理解 AI Agent》全书 10 章 109 个实验 + 扩展 Lab
│   ├── ai-agents-in-depth/        # 《深入理解 AI Agent》10 章实战（chapter1~10）+ agentbook/ + 22 个 skills/
│   ├── mlx-finetune-lab/          # Mac Studio M4 Max MLX 微调一键验收实验套件
│   ├── cs2680-mads/               # Harvard CS2680 扩展实战套件（mads 仿真 + A1~A5 + 中文笔记）
│   └── README.md                  # 实验库快速导航与总览
│
├── apps/                          # 【垂类工程落地】垂直领域 Agent
│   ├── cockpit_agent/             # 智能座舱 Agent（MasterAgent + 垂类车控/导航/健康 Sub-Agents）
│   ├── coding_agent/              # [规划占位] 独立代码智能体应用（可运行实验见 experiments/ai-agents-in-depth/chapter5/coding-agent/）
│   └── multimodal_edge/           # [规划占位] 边缘巡检应用（可运行实验见 perception/labs/）
│
├── perception/                    # 【多模态与端侧底座】传感器流接入与边缘计算
│   ├── edge_platforms/            # 三大边缘节点架构：Mac Studio / Android Pixel 10 / NVIDIA Jetson
│   └── labs/                      # 音视频多模态实战套件（VLM、Whisper、LoRA 仿真、Pixel 10 导出）
│
├── mac_standalone_tts/            # 【独立扩展子项目】Apple Silicon (MPS) 纯本地脱网高保真语音克隆与 TTS
├── tests/                         # 单元与回归测试套件（unit / experiments / integration）
├── pyproject.toml                 # uv 模块化依赖定义
├── AI-Agent-Application-Development-Guide.md  # 《AI Agent 开发实战》企业应用篇精髓与三框架选型指南
├── AI-Agent-Product-Manager-Guide.md          # AI Agent 产品经理实战指南（Pass^k、权限闸门、评估与运维 SOP）
├── todolist.md                    # 分阶段实战打卡地图与按角色阅读路径
├── AGENT.md                       # AI Agent 开发协作规范与检查清单
└── README.md                      # 本文档
```

---

## 📚 配套书籍与实验速查

> 全量文档清单与高频架构决策速查表详见 [`docs/README.md`](docs/README.md)。

- **经典书籍与双语电子书**：[`docs/books/README.md`](docs/books/README.md) · [`agentic-design-patterns-cn.epub`](docs/books/agentic-design-patterns-cn.epub) · [`agentic-design-patterns-en.epub`](docs/books/agentic-design-patterns-en.epub) · [`AI-Agents-in-Depth-zh-CN.epub`](docs/books/AI-Agents-in-Depth-zh-CN.epub)
- **《深入理解 AI Agent》全套 10 章实战（109 个实验）+ 22 Skills**：详见 [`experiments/README.md`](experiments/README.md)
  - [第 1 章 · AI Agent 入门](experiments/ai-agents-in-depth/chapter1/README.md) · [第 2 章 · 上下文工程](experiments/ai-agents-in-depth/chapter2/README.md) · [第 3 章 · 用户记忆与知识库](experiments/ai-agents-in-depth/chapter3/README.md) · [第 4 章 · 工具工程](experiments/ai-agents-in-depth/chapter4/README.md) · [第 5 章 · Coding Agent 与通用智能体](experiments/ai-agents-in-depth/chapter5/README.md)
  - [第 6 章 · 观察与动作空间扩展](experiments/ai-agents-in-depth/chapter6/README.md) · [第 7 章 · Agent 的评估](experiments/ai-agents-in-depth/chapter7/README.md) · [第 8 章 · 模型后训练](experiments/ai-agents-in-depth/chapter8/README.md) · [第 9 章 · Agent 的持续进化](experiments/ai-agents-in-depth/chapter9/README.md) · [第 10 章 · 多 Agent 协作](experiments/ai-agents-in-depth/chapter10/README.md)
  - [22 个生产级 Agent Skills 库](experiments/ai-agents-in-depth/skills/README.md)：支持 Claude Code 与各类 Coding Agent 的即用技能包
  - [Harvard CS2680 扩展实战套件 (`experiments/cs2680-mads/`)](experiments/cs2680-mads/README.md)（课程中文笔记源仓库：[feixiao/cs2680-harvard](https://github.com/feixiao/cs2680-harvard)）：全栈仿真器 `mads/`（Continuous Batching / Paged KV / 投机解码 / TP Prefill）+ A1–A5（Trace Web UI、手写 Runtime、6 杠杆优化、MLX Serving 补丁、Terminal-Bench 评测）+ 14 周中文笔记
