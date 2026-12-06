# 深入 AI Agent 开发体系 (Agent in Depth)

> 核心公式：$$\text{Agent} = \text{Model（概率模型引擎）} + \text{Harness（确定性工程底盘）}$$
> 
> 商业级 Agent 的本质，是用确定性的 Harness 工程对抗模型单步不确定性的复合放大（$Pass^k = p^k$）。本项目聚焦从理论原理、外围底盘设计、经典协同模式，到多模态端侧感知与垂直行业（智能座舱、代码生成）的完整深入落地。

---

## 🧭 按角色快速入口

> 全仓知识库总索引与高频架构决策速查表见 [`docs/README.md`](docs/README.md)；AI 协作与工程规范见 [`AGENT.md`](AGENT.md)。

| 你的角色 / 目标 | 推荐直达路径 |
| :--- | :--- |
| **Agent 新手** | [`docs/books/AI-Agents-in-Depth-QuickStart.md`](docs/books/AI-Agents-in-Depth-QuickStart.md) → [`patterns/README.md`](patterns/README.md) → [`core/README.md`](core/README.md) |
| **Harness 内核与架构师** | [`harness/README.md`](harness/README.md)（`01`–`05` 全套）→ [`docs/architecture/AGENT_PROTOCOLS_LANDSCAPE.md`](docs/architecture/AGENT_PROTOCOLS_LANDSCAPE.md) → [`docs/architecture/OMP_VS_CLAUDE_CODE_COMPARISON.md`](docs/architecture/OMP_VS_CLAUDE_CODE_COMPARISON.md) |
| **端侧 / C++20 / 多模态工程师** | [`docs/architecture/ON_DEVICE_HARNESS_DESIGN.md`](docs/architecture/ON_DEVICE_HARNESS_DESIGN.md) → [`core/native_cpp/README.md`](core/native_cpp/README.md) → [`perception/edge_platforms/README.md`](perception/edge_platforms/README.md) → [`mac_standalone_tts/README.md`](mac_standalone_tts/README.md) |
| **评测、推理与微调工程师** | [`evals/README.md`](evals/README.md) → [`docs/engineering/SERVING_AND_STRUCTURED_OUTPUT.md`](docs/engineering/SERVING_AND_STRUCTURED_OUTPUT.md) → [`docs/training/LLM_FINETUNING_BEGINNER_GUIDE.md`](docs/training/LLM_FINETUNING_BEGINNER_GUIDE.md) |
| **生产运维 / 安全 / FDE 工程师** | [`docs/engineering/AGENT_PRODUCTION_OPS.md`](docs/engineering/AGENT_PRODUCTION_OPS.md) → [`docs/engineering/AGENT_SECURITY_THREAT_MODEL.md`](docs/engineering/AGENT_SECURITY_THREAT_MODEL.md) → [`docs/delivery/CLAUDE_FDE_GUIDE.md`](docs/delivery/CLAUDE_FDE_GUIDE.md) |

---

## 🎯 小白入门指南：如何靠本项目吃透 AI Agent？

> 如果你是刚接触 Agent 的新手，请把本仓库当作一份**从“会调包”到“懂底盘”的通关路线图**。不需要你懂复杂的深度学习数学，只要有基础 Python 读写能力，就能彻底搞懂真实工业级 Agent 的设计精髓。

### 1. 概念破迷：30 秒搞懂什么是 Agent？
* **普通聊天（ChatGPT）**：你问一句、它回一句，属于**单次开环嘴炮**，没有手脚，无法真正替你办事。
* **AI 智能体（Agent）**：你给它一个目标（例如“帮我订去杭州最便宜的高铁并把行程写入日历”），它能**自我规划任务、主动调用外部工具（查票/写日历）、检查执行结果、报错自动纠错，直到达成目标**。
* **极简本质公式**：
  $$\text{Agent} = \text{大模型（负责概率思考的“脑”）} + \text{Harness（负责确定性控制的“手脚、仪表盘与刹车”）}$$

---

### 2. 六步通关实战路线图 (从极简微内核到工业级落地)

```text
┌────────────────────────────────────────────────────────────────────────┐
│  第 1 关：建立防坑直觉 (30分钟)                                            │
│  阅读 docs/books/AI-Agents-in-Depth-QuickStart.md 中的 12 大排雷地图     │
│  目标：明白为什么大模型做多步任务会死循环、乱扣费、胡言乱语 (Pass^k = p^k)  │
└───────────────────────────────────┬────────────────────────────────────┘
                                    │
                                    ▼
┌────────────────────────────────────────────────────────────────────────┐
│  第 2 关：上手经典 8 大模式 (1 ~ 2 天)                                   │
│  阅读 docs/books/ 中的中英双语电子书，运行 patterns/ 示例                 │
│  目标：掌握提示链、路由、反思、工具调用、规划与多智能体 8 种上层编排模式   │
└───────────────────────────────────┬────────────────────────────────────┘
                                    │
                                    ▼
┌────────────────────────────────────────────────────────────────────────┐
│  第 3 关：拆解极简微内核与确定性 Harness (2 ~ 3 天)                       │
│  对照原版 pi (pi.dev) 极简 4 原语，精读 harness/ 专题与 core/ 白盒源码     │
│  目标：搞懂“低线束税 (Low Harness Tax)”、防死循环熔断、KV-Cache 前缀静止 │
└───────────────────────────────────┬────────────────────────────────────┘
                                    │
                                    ▼
┌────────────────────────────────────────────────────────────────────────┐
│  第 4 关：解构工业级全能终端智能体 (进阶实操)                            │
│  精读 docs/architecture/OMP_VS_CLAUDE_CODE_COMPARISON.md               │
│  目标：拆解 Claude Code (垂直一体化) 与 OMP (Prewalk 阶梯调度 / LSP / ACP)│
│       掌握兼顾顶级确定性与降本 80% 的“双剑合璧”5 步标准化作战 SOP         │
└───────────────────────────────────┬────────────────────────────────────┘
                                    │
                                    ▼
┌────────────────────────────────────────────────────────────────────────┐
│  第 5 关：观摩企业级垂直场景落地 (3 ~ 5 天)                              │
│  研究 apps/cockpit_agent (车载座舱) 与 experiments/chapter5/coding-agent │
│  目标：看懂真实的 Master-SubAgent 硬件控制与防行号漂移的原位精准替换机制 │
└───────────────────────────────────┬────────────────────────────────────┘
                                    │
                                    ▼
┌────────────────────────────────────────────────────────────────────────┐
│  第 6 关：工业级跨语言与端云基础设施 (架构师视野)                         │
│  阅读 docs/architecture/AGENT_FRAMEWORKS_CPP_GO.md                     │
│  目标：掌握端侧嵌入式 C++ (llama.cpp 零 GC) 与云端高并发 Go (Eino) 调度底座│
└────────────────────────────────────────────────────────────────────────┘
```

#### 详细通关指引：

1. **第一关 · 建立防坑直觉（打破“大模型万能”盲目崇拜）**：
   - **必读文件**：[`docs/books/AI-Agents-in-Depth-QuickStart.md`](docs/books/AI-Agents-in-Depth-QuickStart.md)
   - **核心收获**：掌握复合概率法则 $Pass^k = p^k$（如果单步成功率是 95%，连续做 10 步端到端成功率仅剩 59.8%）。彻底搞懂为什么 Agent 上线不能靠碰运气，必须依靠工程底盘兜底。

2. **第二关 · 动手跑通经典 8 大模式（体验 Agent 的手和脚）**：
   - **参考书籍**：中英双语 EPUB（[`agentic-design-patterns-cn.epub`](docs/books/agentic-design-patterns-cn.epub)）
   - **动手代码**：进入 [`patterns/`](patterns/README.md)，推荐先看 [`patterns/langchain/`](patterns/langchain/ReadMe.md)：
     - **提示链 (Chaining)**：任务流水线串联；
     - **路由 (Routing)**：按意图分配不同模型或分支；
     - **反思 (Reflection)**：AI 生成内容后自己挑刺检查；
     - **工具使用 (Tool Use)**：让 AI 学会查天气、搜计算器；
     - **多智能体 (Multi-Agent)**：多个 Agent 角色对话协同。

3. **第三关 · 拆开黑盒看底盘：从原版 `pi` 与自主研发的 `core/` 学习极简 Harness**：
   - 现成大框架（如 LangChain/AutoGen）封装过深，注入数千 Token 冗余规则导致“高线束税 (High Harness Tax)”。
   - **最佳学习标杆**：对照开源极简神作原版 `pi`（[pi.dev](https://pi.dev) / `earendil-works/pi`）仅用 4 个原语工具 (`read`, `write`, `edit`, `bash`) 构建出极高成功率的极简心智，并在本项目 [`core/`](core/) 中用纯 Python 深入学习白盒实现：
     - **防死循环熔断 (`core/loop/`)**：看如何用 30 行代码实现熔断器，连续 2 次参数相同或遇到报错立即熔断，防止烧光 Token；
     - **省钱与提速缓存 (`core/context/`)**：看为什么 Prompt 开头绝对不能加动态时间戳，如何保持前缀静止最大化命中 GPU KV Cache；
     - **防重复扣款与操作幂等 (`core/sandbox/`)**：看如何在工具调用中注入唯一幂等键 (`idempotency_key`)，彻底解决弱网重试导致重复扣款。

4. **第四关 · 解构现代工业级终端 Agent 双雄：Claude Code 与 OMP**：
   - **必读白皮书**：[`docs/architecture/OMP_VS_CLAUDE_CODE_COMPARISON.md`](docs/architecture/OMP_VS_CLAUDE_CODE_COMPARISON.md)
   - **核心收获**：
     - 理解 **Claude Code** 的垂直一体化共生（Co-Design）与 5 分钟 TTL 缓存工程；
     - 理解 **OMP (Oh My Pi)** 的 Prewalk 阶梯降模（慢模型规划 $\to$ 快模型编码）、LSP 零编译语法即时诊断与 ACP 跨进程协议；
     - 掌握 **“双剑合璧”** 实操 SOP：用 Claude Code 规划复杂架构，用 `omp --from-claude --prewalk` 接管批量落地，实现质量不降、Token 成本暴降 80%。

5. **第五关 · 观摩真实产业垂直落地**：
   - 学习 [`apps/cockpit_agent/`](apps/cockpit_agent/ReadMe.md)：车载座舱中，主中枢 Agent 如何解析用户一句话，将车控指令下发给空调、座椅等硬件子 Agent。
   - 学习 [`experiments/chapter5/coding-agent/`](experiments/chapter5/coding-agent)：看代码助手为什么不能盲目依赖行号（防止行号漂移），而是采用 AST 语法分析与特征原位替换（`apps/coding_agent/` 与 `apps/multimodal_edge/` 当前为独立应用规划占位）。

6. **第六关 · 拓展工业级跨语言与端云基础设施**：
   - 学习 [`docs/architecture/AGENT_FRAMEWORKS_CPP_GO.md`](docs/architecture/AGENT_FRAMEWORKS_CPP_GO.md) 与 [`core/native_cpp/README.md`](core/native_cpp/README.md)：理解真实业务中端侧嵌入式/车载设备对零 GC 和低延迟的要求（C++20 / `llama.cpp`），以及云端高并发微服务网关的要求（Go `cloudwego/eino`）。

---

### 3. 小白常见问题答疑 (FAQ)

* **Q: 我没有昂贵的独立显卡（GPU），能跑这个项目吗？**
  * **A: 完全可以！** Agent 的开发重心在**逻辑编排、工具调用与工程状态控制**，不在模型训练。你可以直接配置云端 API（如 DeepSeek、OpenAI、Kimi），或在本地电脑用 CPU 安装 [Ollama](https://ollama.com/)（运行轻量模型如 `qwen2.5:3b` 或 `deepseek-r1:1.5b`），零显卡成本即可跑通全部案例。

* **Q: 我刚学完 Python 基础，能看懂本项目代码吗？**
  * **A: 毫无压力。** 本项目 `core/` 遵循极简微内核哲学，没有任何花哨的黑魔法和臃肿依赖，主要使用标准数据结构、枚举与简单的状态流转，代码注释详尽，非常适合作为入门的第一个工程级开源项目阅读。

* **Q: 我应该先看书还是先动手写代码？**
  * **A: 推荐“两头并进”**：先花 20 分钟翻翻 [`docs/books/AI-Agents-in-Depth-QuickStart.md`](docs/books/AI-Agents-in-Depth-QuickStart.md) 建立大局观，然后直接进入 `patterns/` 跑一个工具调用的 Demo；当产生疑问（“它怎么会死循环？”）时，再来看 `core/` 的实现原理。

---

## ⚡ 快速上手

### 1. 环境准备 (使用 uv 管理)
工程使用 `uv` 进行高效环境隔离与依赖管理，统一使用 `.env` 声明 LLM 配置：
```bash
# 1. 配置环境变量 (提供 Ollama / OpenAI 开箱即用配置)
cp .env.example .env

# 2. 使用 uv 安装基础运行时与依赖
uv sync

# 3. 按需安装特定扩展模块（例如设计模式、章节实验、评测套件）
uv sync --extra patterns               # 安装设计模式全部依赖 (LangChain + AutoGen)
uv sync --extra ch1                    # 仅安装第 1 章实验依赖 (可替换为 ch2 ~ ch10)
uv sync --extra evals                  # 评测套件

# 4. 运行章节配套实验示例
uv run python experiments/chapter1/context/main.py --help
```
---

## 🗺️ 仓库目录全景导航

```text
agent/
├── docs/                          # 【知识库总控】统一文档中心与理论/架构/训练/交付知识库
│   ├── README.md                  # 知识库总索引、高频架构决策速查表与演进路线图
│   ├── books/                     # 经典理论与电子书：《深入理解 AI Agent》、《智能体设计模式》、《AI Agent 开发实战》
│   ├── design_patterns/           # 8 大设计模式原理与架构文档（对应 xindoo/agentic-design-patterns）
│   ├── architecture/              # Harness 速览、协议全景、端侧设计、C++/Go 选型、OMP vs Claude Code、Eval 对比
│   ├── engineering/               # 生产可观测性与运维 (Ops)、安全威胁模型与权限治理、Serving 选型与约束解码
│   ├── training/                  # 模型微调与后训练指南（M4 Max MLX 入门、SFT、DPO、GRPO、评测集与 badcase 归因）
│   ├── data/                      # 指令数据构造、领域知识注入、长期记忆机制设计
│   ├── inference/                 # 推理优化：本地推理、云端推理架构、时延优化、Token 路由、模型服务化
│   ├── multimodal/                # 音视频多模态端侧手册、OpenMotion (Video as Code) 本地部署指南
│   └── delivery/                  # 企业级交付与 FDE 实战方法论 (CLAUDE_FDE_GUIDE.md)
│
├── harness/                       # 【Harness 核心专题库】01~05 深度体系文档与白盒代码示例
│   ├── README.md                  # Harness 全景导读与 6 步学习路线
│   ├── 01_core_concepts_and_components.md        # 7 大核心子系统
│   ├── 02_edge_vs_cloud_harness.md               # 端云差异与双环协同架构
│   ├── 03_open_source_projects_guide.md          # 8 大开源项目源码精读指南
│   ├── 04_hermes_agent_harness_deep_dive.md      # Hermes Agent 工业级架构深度解析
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
│   └── mcp_servers/               # [规划占位] MCP 服务封装（实战见 experiments/chapter4/）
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
│   ├── agentbook/                 # 共享 Provider 基础设施与多厂商路由
│   ├── chapter1/ ~ chapter10/     # 第 1~10 章配套实战实验
│   ├── mlx-finetune-lab/          # Mac Studio M4 Max MLX 微调一键验收实验套件
│   ├── skills/                    # 22 个生产级 Agent 技能包 (SKILL.md)
│   └── README.md                  # 实验库快速导航与总览
│
├── apps/                          # 【垂类工程落地】垂直领域 Agent
│   ├── cockpit_agent/             # 智能座舱 Agent（MasterAgent + 垂类车控/导航/健康 Sub-Agents）
│   ├── coding_agent/              # [规划占位] 独立代码智能体应用（可运行实验见 experiments/chapter5/coding-agent/）
│   └── multimodal_edge/           # [规划占位] 边缘巡检应用（可运行实验见 perception/labs/）
│
├── perception/                    # 【多模态与端侧底座】传感器流接入与边缘计算
│   ├── edge_platforms/            # 三大边缘节点架构：Mac Studio / Android Pixel 10 / NVIDIA Jetson
│   └── labs/                      # 音视频多模态实战套件（VLM、Whisper、LoRA 仿真、Pixel 10 导出）
│
├── mac_standalone_tts/            # 【独立扩展子项目】Apple Silicon (MPS) 纯本地脱网高保真语音克隆与 TTS
├── tests/                         # 单元与回归测试套件（unit / experiments / integration）
├── pyproject.toml                 # uv 模块化依赖定义
├── AGENT.md                       # AI Agent 开发协作规范与检查清单
└── README.md                      # 本文档
```
---

## 📚 探索路径索引与参考

> 全量索引与高频架构决策速查表详见 [`docs/README.md`](docs/README.md)。

1. **理论与心智模型**：
   - 书籍索引中心：[`docs/books/README.md`](docs/books/README.md)（收录三部经典著作导读及电子书）
   - 核心理论速查：[`docs/books/AI-Agents-in-Depth-QuickStart.md`](docs/books/AI-Agents-in-Depth-QuickStart.md)（12 大排雷归因地图与 $Pass^k$ 法则）
   - 模式电子书：中英双语 EPUB（[`agentic-design-patterns-cn.epub`](docs/books/agentic-design-patterns-cn.epub) / [`agentic-design-patterns-en.epub`](docs/books/agentic-design-patterns-en.epub)）
   - 企业落地实战指南：[`docs/books/AI-Agent-Application-Development-Guide.md`](docs/books/AI-Agent-Application-Development-Guide.md)（工程化底座、多 Agent 框架选型与研报系统实战）
2. **Harness 核心专题、协议与白盒内核**：
   - Harness 专题知识库：[`harness/README.md`](harness/README.md)（`01` 核心组件 / `02` 端云双环 / `03` 开源精读 / `04` Hermes 深度解析 / `05` 开发者实施手册）
   - Agent 五层生态协议全景：[`docs/architecture/AGENT_PROTOCOLS_LANDSCAPE.md`](docs/architecture/AGENT_PROTOCOLS_LANDSCAPE.md)（Model Wire × MCP × ACP × A2A × Skills × OTel/ATIF）
   - Python 零依赖白盒内核与工具网关：[`core/README.md`](core/README.md) · [`tools/README.md`](tools/README.md)
   - C++20 跨端 Harness 核心实现：[`core/native_cpp/README.md`](core/native_cpp/README.md) · 端侧设计 [`docs/architecture/ON_DEVICE_HARNESS_DESIGN.md`](docs/architecture/ON_DEVICE_HARNESS_DESIGN.md)
3. **生产工程、安全、推理与交付基线**：
   - 生产可观测性、运维与灰度治理：[`docs/engineering/AGENT_PRODUCTION_OPS.md`](docs/engineering/AGENT_PRODUCTION_OPS.md)
   - 安全威胁模型与权限治理基线：[`docs/engineering/AGENT_SECURITY_THREAT_MODEL.md`](docs/engineering/AGENT_SECURITY_THREAT_MODEL.md)
   - 推理引擎、Serving 选型与约束解码：[`docs/engineering/SERVING_AND_STRUCTURED_OUTPUT.md`](docs/engineering/SERVING_AND_STRUCTURED_OUTPUT.md)
   - 企业级 AI 落地与 FDE 方法论：[`docs/delivery/CLAUDE_FDE_GUIDE.md`](docs/delivery/CLAUDE_FDE_GUIDE.md)
4. **经典模式工程**：
   - 模式总览：[`patterns/README.md`](patterns/README.md)（对应 [xindoo/agentic-design-patterns](https://github.com/xindoo/agentic-design-patterns)）
   - LangChain 8 大模式：[`patterns/langchain/ReadMe.md`](patterns/langchain/ReadMe.md) · AutoGen 0.4+ 实现：[`patterns/autogen/ReadMe.md`](patterns/autogen/ReadMe.md)
5. **《深入理解 AI Agent》全套 10 章实战 (109 个实验) + 22 Skills**：详见 [`experiments/README.md`](experiments/README.md)
   - [第 1 章 · AI Agent 入门](experiments/chapter1/README.md) · [第 2 章 · 上下文工程](experiments/chapter2/README.md) · [第 3 章 · 用户记忆与知识库](experiments/chapter3/README.md) · [第 4 章 · 工具工程](experiments/chapter4/README.md) · [第 5 章 · Coding Agent 与通用智能体](experiments/chapter5/README.md)
   - [第 6 章 · 观察与动作空间扩展](experiments/chapter6/README.md) · [第 7 章 · Agent 的评估](experiments/chapter7/README.md) · [第 8 章 · 模型后训练](experiments/chapter8/README.md) · [第 9 章 · Agent 的持续进化](experiments/chapter9/README.md) · [第 10 章 · 多 Agent 协作](experiments/chapter10/README.md)
   - [22 个生产级 Agent Skills 库](experiments/skills/README.md)：支持 Claude Code 与各类 Coding Agent 的即用技能包
6. **评测与本地模型微调**：
   - 评测底座与框架选型：[`evals/README.md`](evals/README.md) · [`docs/architecture/EVAL_FRAMEWORKS_COMPARISON.md`](docs/architecture/EVAL_FRAMEWORKS_COMPARISON.md) · [`docs/architecture/GBENCH_EVALUATION_DEEP_DIVE.md`](docs/architecture/GBENCH_EVALUATION_DEEP_DIVE.md)
   - 本地微调实战（Mac Studio M4 Max MLX）：[`docs/training/LLM_FINETUNING_BEGINNER_GUIDE.md`](docs/training/LLM_FINETUNING_BEGINNER_GUIDE.md) · 配套实验 [`experiments/mlx-finetune-lab/README.md`](experiments/mlx-finetune-lab/README.md)
7. **架构对比、垂类与多模态端侧扩展**：
   - 端云生产框架（C++ / Go）：[`docs/architecture/AGENT_FRAMEWORKS_CPP_GO.md`](docs/architecture/AGENT_FRAMEWORKS_CPP_GO.md) · 终端智能体对比：[`docs/architecture/OMP_VS_CLAUDE_CODE_COMPARISON.md`](docs/architecture/OMP_VS_CLAUDE_CODE_COMPARISON.md)
   - 车载智能座舱 Agent：[`apps/cockpit_agent/ReadMe.md`](apps/cockpit_agent/ReadMe.md)
   - 音视频多模态与边缘硬件：[`docs/multimodal/AUDIO_VIDEO_MULTIMODAL_HANDBOOK.md`](docs/multimodal/AUDIO_VIDEO_MULTIMODAL_HANDBOOK.md) · [`perception/edge_platforms/README.md`](perception/edge_platforms/README.md) · [`perception/labs/README.md`](perception/labs/README.md)
   - OpenMotion 本地视频编排部署：[`docs/multimodal/OPENMOTION_LOCAL_DEPLOYMENT.md`](docs/multimodal/OPENMOTION_LOCAL_DEPLOYMENT.md)
   - Mac Apple Silicon 离线语音克隆与 TTS：[`mac_standalone_tts/README.md`](mac_standalone_tts/README.md)
