# Agent 生态协议全景与边界指南

> **文档定位**：一张图厘清现代 AI Agent 五层协议栈的**职责边界、线协议差异与组合选型**，避免把 MCP、ACP、A2A、Skills 与底层模型 API 混为一谈。  
> **边界与前置阅读**：MCP 本地部署实操见 [`experiments/ai-agents-in-depth/chapter4/DOCKER_DEPLOYMENT.md`](../../experiments/ai-agents-in-depth/chapter4/DOCKER_DEPLOYMENT.md)；MCP vs Skill Hub 选型细则见 [`mcp-skill-hub`](../../experiments/ai-agents-in-depth/skills/mcp-skill-hub/SKILL.md)；ACP 在终端智能体中的实战剖析见 [`OMP_VS_CLAUDE_CODE_COMPARISON.md`](OMP_VS_CLAUDE_CODE_COMPARISON.md)；端侧框架见 [`ON_DEVICE_HARNESS_DESIGN.md`](ON_DEVICE_HARNESS_DESIGN.md)。
> **资料基准时间**：2026-12（MCP、ACP、A2A 与厂商线协议处于快速演进期，落地前请核对对应官方 Spec 最新版本）。

---

## 一、五层协议栈全景

不同协议解决的根本不是同一层的问题。把它们按交互边界分层，冲突立刻消失：

```mermaid
flowchart TB
    Host["宿主应用层<br/>IDE / 终端 / Web / 手机 App"]
    Harness["Agent Harness 运行时底座<br/>状态机 · 上下文 · 权限闸门 · 记忆"]
    Model["大模型推理端点<br/>Cloud API / vLLM / SGLang / llama.cpp"]
    Tools["外部工具、数据源与能力<br/>文件系统 · DB · SaaS · 浏览器"]
    Peers["外部 / 异构 Agent<br/>跨服务 · 跨团队 · 跨组织"]
    Obs["观测与评测系统<br/>APM · Harbor · Inspect AI"]

    Host <-->|"1. 宿主协议: ACP / HTTP SSE / WebSocket"| Harness
    Harness <-->|"2. 模型线协议: Responses / Messages / Chat Completions"| Model
    Harness <-->|"3. 能力接入层: 原语 / MCP / CLI + Skill"| Tools
    Harness <-->|"4. 智能体协作层: 进程内 Subagent / A2A"| Peers
    Harness -->|"5. 轨迹与遥测互换: OTel GenAI / ATIF-v1.8 / EvalLog"| Obs
```

一句话界定各协议角色：
- **Model Wire API**：Harness 和模型说话（发上下文、拿流式 Token 与 Tool Call）。
- **MCP / Skill / 原语**：Harness 和工具/数据说话（扩展手脚与领域 SOP）。
- **ACP**：IDE/编辑器和本地 Agent 说话（让不同编辑器无缝挂接不同 Coding Agent）。
- **A2A**：一个独立 Agent 和另一个跨边界 Agent 说话（发现能力、委托长任务、交换产物）。
- **OTel / ATIF / EvalLog**：Harness 向运维与评测系统汇报发生了什么。

---

## 二、模型线协议对比（Model Wire Formats）

选择或自建 Provider 适配层（如本仓 `experiments/ai-agents-in-depth/agentbook/`）时，必须正视三大主流接口的语义差异，切忌把它们当成完全等价的 JSON 包装：

| 工程维度 | OpenAI Chat Completions (`/v1/chat/completions`) | OpenAI Responses API (`/v1/responses`) | Anthropic Messages API (`/v1/messages`) |
| :--- | :--- | :--- | :--- |
| **状态模型** | 纯无状态，客户端每轮回传完整 `messages[]` | 支持无状态，也支持通过 `previous_response_id` 托管服务端多轮状态 | 纯无状态，客户端掌握全部上下文权威 |
| **推理块（Thinking）** | 早期无统一标准，开源推理引擎多用扩展字段 `reasoning_content` | 原生结构化 `reasoning` Item，支持加密摘要在多轮间回传 | 原生 `thinking` / `redacted_thinking` 内容块，多轮工具调用中需原样带回签名（`signature`） |
| **Prompt Cache 机制** | 大多数端点按前缀自动匹配（对字节完全静止敏感） | 自动前缀匹配 + 可选缓存路由键 | **显式断点控制**（`cache_control: {"type": "ephemeral"}`），可精确控制 System / Tools / 历史消息三段缓存边界 |
| **工具调用表达** | `tool_calls[]` 数组，需自行按 `index` 拼接流式 JSON 片段 | 统一事件流 Item（`function_call` / `function_call_output`），原生内置托管工具类型 | `tool_use` 与 `tool_result` 作为标准内容块（Content Block），天然支持单轮多工具并行与图文混排结果 |
| **兼容性与定位** | 事实上的全行业最小公分母（vLLM / SGLang / Ollama / llama.cpp 全部支持） | OpenAI 新一代 Agent 原生接口，强绑定其托管特性 | 精细缓存与长上下文工程控制力最强 |

**选型建议**：
- 跨多厂商或自部署开源模型 → 以 **Chat Completions** 为底层最大公约数，但必须在适配层显式封装 `reasoning_content`、流式中断清理与 Chat Template 校验；
- 深度使用 Claude 长程工程 → 直接对接原生 **Messages API**，才能吃满显式 `cache_control` 断点与 `thinking` 块语义；
- 避免在核心状态机里强依赖厂商私有服务端状态（如 `previous_response_id`），否则跨厂商容灾切换（Failover）会立刻失效。

---

### 2.1 关键线协议报文示例：Anthropic 显式缓存断点

```json
{
  "model": "claude-sonnet-4-6",
  "max_tokens": 2048,
  "system": [
    {
      "type": "text",
      "text": "你是确定性代码审计助手，严格遵循工具契约...",
      "cache_control": { "type": "ephemeral" }
    }
  ],
  "tools": [
    {
      "name": "read_file",
      "description": "按行范围读取工作区文件",
      "input_schema": { "type": "object", "properties": { "path": { "type": "string" } }, "required": ["path"] },
      "cache_control": { "type": "ephemeral" }
    }
  ],
  "messages": [
    { "role": "user", "content": "检查 core/loop/__init__.py 的熔断逻辑" }
  ]
}
```

## 三、能力接入层：内置原语 × MCP × CLI / Skill

工具接入不是“全部改成 MCP 就最先进”，核心权衡指标是 **线束税（Harness Tax：常驻上下文 Token 开销）** 与 **跨系统复用度**：

| 接入形态 | 核心机制 | 上下文 Token 税 | 最适合的场景 | 典型反模式 |
| :--- | :--- | :--- | :--- | :--- |
| **内置原语（Built-in Primitives）** | 编译或内联进 Harness 进程（如 `read`/`write`/`edit`/`bash`） | 极低（4–10 个高频原语） | 90% 高频核心动作、对延迟与沙箱强可控的底层能力 | 把几十个低频 SaaS CRUD 接口全部硬编码进核心 |
| **MCP（Model Context Protocol）** | 标准 JSON-RPC 2.0 协议，暴露 `Tools` / `Resources` / `Prompts`；本地用 `stdio`，远程服务演进为 `Streamable HTTP` | 中—高（直接全量注入几十个 Tool Schema 会迅速污染上下文，必须配合渐进发现） | 跨多客户端复用的外部系统集成（Jira / Linear / Slack / DB / 内部网关），需要统一鉴权与治理 | 把无状态简单本地命令包一层 MCP 进程；或一次性挂 8 个 MCP Server 塞进 100+ 工具不做按需加载 |
| **CLI + `SKILL.md`（渐进披露）** | 系统只常驻极简 Skill 索引（几十 Token），命中触发条件后再按需 `read` 完整 SOP，通过 `bash` 调用现有 CLI | 极低（按需按页加载） | 领域工作流、排障 SOP、团队规范、已有成熟 CLI 的开发生态（`git`/`gh`/`kubectl`/`uv`） | 需要细粒度字段级权限拦截、强类型参数校验或无 Shell 环境（如纯浏览器/移动端） |

> 实战黄金组合（见 [`harness/05 §5`](../../harness/05_harness_developer_implementation_notes.md#L130)）：**少量高确定性内置原语 + 按需披露的 `SKILL.md` + 经渐进式发现（L0→L1→L2）与哈希锁定的受控 MCP 网关**。

---

### 3.1 MCP JSON-RPC 2.0 典型工具调用报文

```json
// Harness -> MCP Server (tools/call)
{
  "jsonrpc": "2.0",
  "id": 42,
  "method": "tools/call",
  "params": {
    "name": "jira_get_issue",
    "arguments": { "issue_key": "ENG-1024" }
  }
}

// MCP Server -> Harness (返回 isError 区分业务异常与协议异常)
{
  "jsonrpc": "2.0",
  "id": 42,
  "result": {
    "content": [{ "type": "text", "text": "{\"key\":\"ENG-1024\",\"status\":\"In Progress\"}" }],
    "isError": false
  }
}
```

## 四、宿主与跨智能体协议：ACP × A2A × 内部 Subagent

### 4.1 宿主解耦：ACP（Agent Client Protocol）
- **解决什么问题**：过去每个编辑器（VS Code / Neovim / JetBrains / Zed）都要为每个 Coding Agent 单独写一套私有插件。ACP 借鉴 LSP 思路，在编辑器宿主与 Agent 进程间定义标准 JSON-RPC 通信（会话生命周期、上下文/文件引用传递、流式输出、权限确认弹窗、终端与文件读写代理）。
- **收益**：同一套终端 Agent Harness（如 OMP）可以一次实现、接入多个 IDE 宿主；宿主保留 UI 与用户授权最终控制权。

### 4.2 跨边界协作：A2A（Agent2Agent）vs 进程内 Subagent 派生

| 维度 | 进程内 Subagent 派生（推荐默认） | A2A（Agent2Agent 协议） |
| :--- | :--- | :--- |
| **信任域** | 同一应用、同一代码库、同一安全沙箱 | 跨微服务、跨团队、甚至跨公司的异构 Agent |
| **发现方式** | 静态注册或 Harness 内部清单 | 标准化 **Agent Card**（`/.well-known/agent.json`）声明能力、输入输出模态与鉴权方式 |
| **上下文传递** | 零对话历史隔离（父 Agent 只传压缩后的明确 Task 契约，避免历史污染） | 基于 `Task` 状态机（`submitted` / `working` / `input-required` / `completed`）交换结构化 Message 与 `Artifact` |
| **延迟与运维** | 毫秒级内存调度、零网络序列化开销 | HTTP/SSE/Webhook 异步长任务，需要独立服务发现、鉴权与分布式追踪 |
| **一句话选型** | **凡是同一个团队维护的内部多角色编排，一律先用 Subagent 派生** | **只有确实需要对接外部黑盒 Agent 或跨独立业务域异步交付时，才引入 A2A** |

---

### 4.3 A2A Agent Card 最小发现描述（`/.well-known/agent.json`）

```json
{
  "name": "SecurityAuditAgent",
  "description": "对指定 Git Commit 执行只读依赖与权限审计",
  "url": "https://sec-agent.internal.example.com/a2a",
  "version": "1.2.0",
  "capabilities": { "streaming": true, "pushNotifications": false },
  "authentication": { "schemes": ["Bearer"] },
  "skills": [
    {
      "id": "audit_pr_diff",
      "name": "Audit PR Diff",
      "inputModes": ["text/plain", "application/json"],
      "outputModes": ["application/json"]
    }
  ]
}
```

## 五、轨迹与观测数据互换格式

线上监控、离线评测与训练数据闭环往往分属不同工具链，统一中间格式可避免写 $N \times M$ 个解析器：

| 格式 | 主战场 | 核心数据结构 | 本仓库映射 |
| :--- | :--- | :--- | :--- |
| **OTel GenAI Trace** | 线上生产可观测性与告警 | 树状 Span（`session` / `turn` / `llm` / `tool`）+ 标准化属性 | 见 [`AGENT_PRODUCTION_OPS.md`](../engineering/AGENT_PRODUCTION_OPS.md) |
| **ATIF-v1.8**（Harbor） | 容器化长程任务评测与轨迹归档 | `trajectory.json`（规范化步骤、动作、观察、奖励有效性 `reward_valid` 与错误策略） | [`evals/frameworks/harbor.py`](../../evals/frameworks/harbor.py) |
| **Inspect EvalLog** | Python 研究级沙盒评测 | `Sample` + `Event` 流 + `Score` + Expected/Unexpected 异常分类 | [`evals/frameworks/inspect_ai.py`](../../evals/frameworks/inspect_ai.py) |

**推荐数据管道**：线上统一发 **OTel GenAI** → 抽样失败轨迹转为 **ATIF-v1.8** 归档 → 复用同一套 `PrefixRegression` 与 Golden Set 校验器回放。

---

## 六、3 套可直接照抄的协议组合范式

| 目标系统 | 宿主层 | 模型线协议 | 能力接入层 | 协作层 | 观测/评测层 |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **1. 本地 Coding Agent** | 终端 TUI + **ACP**（接入 IDE） | Messages API / Chat Completions（多厂商路由） | 4–8 个内置原语 + **`SKILL.md`** + 少量本地 `stdio` MCP | 进程内零历史 **Subagent** 派生 | 本地 JSONL 日志 + `ATIF-v1.8` 评测回放 |
| **2. 云端企业多工具 Agent** | Web / IM Webhook（SSE 流式） | 统一网关抽象（兼容 Chat Completions + 原生缓存断点） | 内置检索原语 + 统一鉴权的远程 **Streamable HTTP MCP** 网关 | 同域 Subagent；跨部门系统按需接 **A2A** | **OTel GenAI** → APM + `evals/` 回归集 |
| **3. 端云协同个人助手** | Swift / Kotlin 原生 UI → C ABI ([`core/native_cpp/`](../../core/native_cpp/README.md)) | 端侧本地 C++ 引擎（GBNF）；云端 OpenAI 兼容 SSE | 原生系统回调（EventKit / AppFunctions）+ 云端受控 MCP | 本地规则短路 → 本地 SLM → 云端单主循环 | 脱敏摘要回传 + 端云双轴 `ScaffoldSpec` |
