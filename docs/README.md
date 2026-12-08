# 文档知识库总索引 (`docs/`)

> 本目录是仓库的**知识库总控入口**。任何专题保持单一权威来源（Single Source of Truth）：核心理论、架构白皮书、生产工程基线（运维/安全/Serving）、训练、多模态与企业交付沉淀在 `docs/`；Harness 深度设计与工程实施规格集中在顶层 [`harness/`](../harness/README.md)。

---

## 一、高频架构决策速查表

遇到常见架构拍板问题时，先按表定位结论与权威深读：

| 决策问题 | 默认工程准则 | 权威深读 |
| :--- | :--- | :--- |
| **Workflow 还是 Agent？** | 路径可穷举的确定性业务流（~80% 场景）优先 Workflow；开放式多步探索才用 Agent 循环并设硬步数上限 | [`delivery/CLAUDE_FDE_GUIDE.md`](delivery/CLAUDE_FDE_GUIDE.md) · [`books/AI-Agents-in-Depth-QuickStart.md`](books/AI-Agents-in-Depth-QuickStart.md) |
| **Prompt vs RAG vs 微调？** | 补新事实用 RAG；改口吻、锁严格格式（JSON/SQL）、蒸馏小模型降本提速才做 SFT/DPO | [`training/LLM_FINETUNING_BEGINNER_GUIDE.md`](training/LLM_FINETUNING_BEGINNER_GUIDE.md) · [`experiments/ai-agents-in-depth/skills/post-training-strategy/`](../experiments/ai-agents-in-depth/skills/post-training-strategy/SKILL.md) |
| **MCP vs Skill vs 内置原语？** | 高频核心动作写内置原语（低线束税）；跨系统标准能力走 MCP；领域 SOP 与按需工作流封装为 Skill；跨组织异步协作才上 A2A | [`architecture/AGENT_PROTOCOLS_LANDSCAPE.md`](architecture/AGENT_PROTOCOLS_LANDSCAPE.md) · [`experiments/ai-agents-in-depth/skills/mcp-skill-hub/`](../experiments/ai-agents-in-depth/skills/mcp-skill-hub/SKILL.md) |
| **端侧系统模型 vs 本地运行时 vs 云端？** | 高频确定性指令本地规则短路（<1ms）；隐私/离线轻量推理走系统模型或 ≤3B 本地运行时（`llama.cpp` / `LiteRT-LM`）；复杂开放推理经脱敏后路由云端 | [`architecture/ON_DEVICE_HARNESS_DESIGN.md`](architecture/ON_DEVICE_HARNESS_DESIGN.md) · [`harness/02_edge_vs_cloud_harness.md`](../harness/02_edge_vs_cloud_harness.md) |
| **端云工程技术栈怎么选？** | 端侧/车载/机器人用 C++20/Rust（零 GC + GBNF）；云端高并发微服务用 Go（`Eino` / `Genkit`）；算法原型与基线用纯 Python | [`architecture/AGENT_FRAMEWORKS_CPP_GO.md`](architecture/AGENT_FRAMEWORKS_CPP_GO.md) · [`core/native_cpp/README.md`](../core/native_cpp/README.md) |
| **评测框架怎么选？** | 端到端 Serving+能力联合验证用 `gbench`；Python 研究与沙盒编排用 `Inspect AI`；容器任务与 ATIF 轨迹评测用 `Harbor` | [`architecture/EVAL_FRAMEWORKS_COMPARISON.md`](architecture/EVAL_FRAMEWORKS_COMPARISON.md) · [`evals/README.md`](../evals/README.md) |
| **终端 Coding Agent 怎么用？** | 复杂架构规划用 Claude Code；批量工程落地可用 OMP Prewalk 阶梯降模（慢模型规划 → 快模型编码）控本 | [`architecture/OMP_VS_CLAUDE_CODE_COMPARISON.md`](architecture/OMP_VS_CLAUDE_CODE_COMPARISON.md) |
| **云端/端侧推理引擎与结构化输出？** | 云端默认 vLLM、多分支/高结构化选 SGLang；端侧通用选 llama.cpp (GBNF)、Mac 选 MLX；强格式优先约束解码且字段序“先思考后结论” | [`engineering/SERVING_AND_STRUCTURED_OUTPUT.md`](engineering/SERVING_AND_STRUCTURED_OUTPUT.md) |
| **生产上线怎么防事故与兜底？** | OTel 四层 Trace + 双轴版本锁灰度 + 四级工具权限（L3 强制 HITL 与幂等键）+ Bad Case 回流 `evals/` | [`engineering/AGENT_PRODUCTION_OPS.md`](engineering/AGENT_PRODUCTION_OPS.md) · [`engineering/AGENT_SECURITY_THREAT_MODEL.md`](engineering/AGENT_SECURITY_THREAT_MODEL.md) |

---

## 二、`docs/` 全量目录导航

### 1. 理论与书籍 ([`books/`](books/README.md))
- [`books/README.md`](books/README.md) — 书籍索引中心与阅读路径
- [`books/AI-Agents-in-Depth-QuickStart.md`](books/AI-Agents-in-Depth-QuickStart.md) — 《深入理解 AI Agent》核心速查、$Pass^k = p^k$ 与 12 大排雷归因地图
- [`AI-Agent-Application-Development-Guide.md`](../AI-Agent-Application-Development-Guide.md) — 《AI Agent 开发实战》企业工程化、三大多 Agent 框架选型与研报系统实战（位于仓库根目录）
- [`AI-Agent-Product-Manager-Guide.md`](../AI-Agent-Product-Manager-Guide.md) — AI Agent 产品经理实战指南（$Pass^k$ 生死线、三态权限闸门、评测与运维 SOP，位于仓库根目录）
- [`todolist.md`](../todolist.md) — 按角色分阶段实战闯关与阅读路径清单（位于仓库根目录）
- 电子书资源：`AI-Agents-in-Depth-zh-CN.epub`、`agentic-design-patterns-cn.epub`、`agentic-design-patterns-en.epub`

### 2. 设计模式 ([`design_patterns/`](design_patterns/README.md))
- [`design_patterns/README.md`](design_patterns/README.md) — 8 大经典 Agentic Design Patterns 导读，对应代码见 [`patterns/`](../patterns/README.md)（LangChain / AutoGen 0.4+）

### 3. 架构白皮书与选型 ([`architecture/`](architecture/))
- [`architecture/ai-agent-harness-architecture.md`](architecture/ai-agent-harness-architecture.md) — AI Agent Harness 一页全景速览（深度专题与实现规格见 [`harness/`](../harness/README.md)）
- [`architecture/01_general_agent_harness_architecture_specification.md`](architecture/01_general_agent_harness_architecture_specification.md) — 通用 Agent Harness 架构设计规范（状态外置、五层标准架构与五大开源项目深度剖析）
- [`architecture/02_personal_voice_assistant_harness_architecture.md`](architecture/02_personal_voice_assistant_harness_architecture.md) — 个人语音助手 Harness 与端云协同工程范式（以 FastAvatar 为例剖析 AEC、首句微切与 Barge-in $\le 50\text{ms}$）
- [`architecture/ON_DEVICE_HARNESS_DESIGN.md`](architecture/ON_DEVICE_HARNESS_DESIGN.md) — Android / iOS / Mac 端侧开放助手 Harness 设计（C++20 核心实现见 [`core/native_cpp/`](../core/native_cpp/README.md)）
- [`architecture/AGENT_FRAMEWORKS_CPP_GO.md`](architecture/AGENT_FRAMEWORKS_CPP_GO.md) — 端侧 C++ (`llama.cpp` / `MNN-LLM`) 与云端 Go (`Eino` / `Genkit`) 工业选型
- [`architecture/OMP_VS_CLAUDE_CODE_COMPARISON.md`](architecture/OMP_VS_CLAUDE_CODE_COMPARISON.md) — OMP (Oh My Pi) 与 Claude Code 终端智能体深度对比
- [`architecture/EVAL_FRAMEWORKS_COMPARISON.md`](architecture/EVAL_FRAMEWORKS_COMPARISON.md) — `gbench` × `Inspect AI` × `Harbor` × `Promptfoo`/`DeepEval` 评估框架选型
- [`architecture/GBENCH_EVALUATION_DEEP_DIVE.md`](architecture/GBENCH_EVALUATION_DEEP_DIVE.md) — Google DeepMind `gbench` 联合评估深度解析
- [`architecture/AGENT_PROTOCOLS_LANDSCAPE.md`](architecture/AGENT_PROTOCOLS_LANDSCAPE.md) — Agent 五层生态协议全景与边界（Model Wire × MCP × ACP × A2A × Skills × 轨迹格式）

### 4. 生产工程、安全与推理基线 ([`engineering/`](engineering/))
- [`engineering/AGENT_PRODUCTION_OPS.md`](engineering/AGENT_PRODUCTION_OPS.md) — 生产可观测性（OTel GenAI）、SLO/成本/缓存告警、多租户限流降级、Shadow 灰度与线上 Bad Case 飞轮
- [`engineering/AGENT_SECURITY_THREAT_MODEL.md`](engineering/AGENT_SECURITY_THREAT_MODEL.md) — 信任边界、七大攻击面（Prompt/MCP/Memory 投毒、PEDO、沙箱、凭证外泄）、L0–L3 审批反疲劳与红队 CI 门禁
- [`engineering/SERVING_AND_STRUCTURED_OUTPUT.md`](engineering/SERVING_AND_STRUCTURED_OUTPUT.md) — vLLM / SGLang / TRT-LLM / llama.cpp / MLX / LiteRT-LM 选型、Agent Serving 调优与 FSM/GBNF 约束解码实战

### 5. 模型微调与后训练 ([`training/`](training/))
- [`training/LLM_FINETUNING_BEGINNER_GUIDE.md`](training/LLM_FINETUNING_BEGINNER_GUIDE.md) — Mac Studio M4 Max (128GB) MLX 微调入门实战手册（配套可执行实验见 [`experiments/mlx-finetune-lab/`](../experiments/mlx-finetune-lab/README.md)）
- [`training/00-模型训练与微调.md`](training/00-模型训练与微调.md) — 后训练决策路线图（Prompt / RAG / SFT / DPO / GRPO 边界与超参基线）
- [`training/01-SFT 有监督微调实战.md`](training/01-SFT%20有监督微调实战.md) — SFT 损失掩码、车控工具调用数据构造、TRL/LLaMA-Factory 与结构化评测
- [`training/02-DPO 直接偏好优化实战.md`](training/02-DPO%20直接偏好优化实战.md) — DPO 原理、On-Policy 偏好对构造、TRL `DPOConfig` 与似然坍缩排障
- [`training/03-GRPO Group Relative Policy Optimization.md`](training/03-GRPO%20Group%20Relative%20Policy%20Optimization.md) — GRPO 完整目标、多维可验证奖励防零方差坍缩与 TRL 在线 RL
- [`training/04-评测集建设与 badcase 归因.md`](training/04-评测集建设与%20badcase%20归因.md) — 四层评测集、`Pass@k` / `Pass^k`、六维归因决策树与回归门禁

### 6. 指令数据与长期记忆 ([`data/`](data/))
- [`data/01-高质量指令数据构造方法.md`](data/01-高质量指令数据构造方法.md) — 指令数据收集、清洗、合成与校验流程
- [`data/02-领域知识注入案例.md`](data/02-领域知识注入案例.md) — 领域知识库构建与 RAG 注入实践
- [`data/03-长期记忆机制设计.md`](data/03-长期记忆机制设计.md) — 长期记忆分层、检索与更新策略

### 7. 推理优化与模型服务化 ([`inference/`](inference/))
- [`inference/01-本地推理优化.md`](inference/01-本地推理优化.md) — 本地运行时选型（llama.cpp / MLX / LiteRT-LM）、量化、Prefix Cache 与 GBNF
- [`inference/02-云端推理架构设计.md`](inference/02-云端推理架构设计.md) — AI Gateway、Prefix-Aware 调度、PD 分离演进与高可用治理
- [`inference/03-时延优化策略.md`](inference/03-时延优化策略.md) — TTFT / TPOT / E2E 拆解、Continuous Batching、Chunked Prefill、投机采样与压测脚本
- [`inference/04-Token 路由优化.md`](inference/04-Token%20路由优化.md) — 规则快路径、端云约束、语义分类路由与工具调用级联升级
- [`inference/05-模型服务化案例.md`](inference/05-模型服务化案例.md) — vLLM / SGLang / Triton 生产配置、智能座舱端云服务化案例与 SLO 监控
- **配套系统仿真与本地 Serving 实操**：[`experiments/cs2680-mads/`](../experiments/cs2680-mads/README.md)（确定性 `mads/` 全栈仿真器、A4 `mlx-lm` `/metrics` 与 `PagedKVCache` 压测补丁、14 周 CS2680 中文笔记）

### 8. 多模态与媒体工程 ([`multimodal/`](multimodal/))
- [`multimodal/AUDIO_VIDEO_MULTIMODAL_HANDBOOK.md`](multimodal/AUDIO_VIDEO_MULTIMODAL_HANDBOOK.md) — 音视频多模态大模型调用、微调决策与端侧部署手册

### 9. 企业落地与交付方法论 ([`delivery/`](delivery/))
- [`delivery/CLAUDE_FDE_GUIDE.md`](delivery/CLAUDE_FDE_GUIDE.md) — Claude FDE (Forward Deployed Engineer) 企业级 AI 落地与试点交付实战指南
---

## 三、仓库内关联专题库（顶层目录）

| 专题目录 | 定位 | 入口 |
| :--- | :--- | :--- |
| **Harness 深度知识库** | 通用 7 大组件、端云双环对比、开源项目源码导读、Hermes 深度解析、开发者实施手册与白盒示例 | [`harness/README.md`](../harness/README.md) |
| **核心白盒运行时** | 零第三方依赖 Python Harness 基线与 C++20 跨端引擎 | [`core/README.md`](../core/README.md) · [`core/native_cpp/README.md`](../core/native_cpp/README.md) |
| **工具注册网关** | 极简 `ToolRegistry` 原型与工具暴露约定 | [`tools/README.md`](../tools/README.md) |
| **评测与数据飞轮** | Subject/Scaffold 双轴锁、Golden Set、Pass^k 统计、Prefix Regression、Inspect AI/Harbor 适配器 | [`evals/README.md`](../evals/README.md) |
| **10 章实战实验 + 扩展 Lab + 22 Skills** | 《深入理解 AI Agent》109 个可运行实验、MLX 微调 Lab、Harvard CS2680 系统优化套件与 22 个开发技能包 | [`experiments/README.md`](../experiments/README.md) · [`experiments/cs2680-mads/README.md`](../experiments/cs2680-mads/README.md) · [`experiments/ai-agents-in-depth/skills/README.md`](../experiments/ai-agents-in-depth/skills/README.md) |
| **端侧硬件与多模态套件** | Mac Studio / Android Pixel 10 / Jetson 硬件部署规范与本地音视频实操 Lab | [`perception/edge_platforms/README.md`](../perception/edge_platforms/README.md) · [`perception/labs/README.md`](../perception/labs/README.md) |
| **垂直应用与独立子项目** | 车载智能座舱架构、Mac Apple Silicon 单机脱网高保真 TTS | [`apps/cockpit_agent/ReadMe.md`](../apps/cockpit_agent/ReadMe.md) · [`mac_standalone_tts/README.md`](../mac_standalone_tts/README.md) |

