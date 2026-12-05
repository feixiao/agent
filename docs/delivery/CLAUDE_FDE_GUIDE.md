# Claude FDE (Forward Deployed Engineer) 开发者实战入门指南

> **适用人群**：具备一定 Agent 开发经验（熟悉 LLM API、Tool Use、RAG/Workflow 编排）的工程师。  
> **文档目标**：浓缩 Anthropic 官方 *Claude FDE Learning Path*（11 门课）的核心工程实践与交付方法论，帮助你快速从“Agent 开发者”过渡到能独立主导企业级 AI 落地的 **FDE**。

---

## 一、从 Agent 开发者到 FDE 的心智转换

普通 Agent 开发者通常关注“模型效果能不能跑通 Demo”，而 **FDE（前置部署工程师）** 站在技术与业务的交叉点，核心职责是**把 AI 变成客户生产环境里稳定运行、且有人持续使用的系统**。

Anthropic 官方将 FDE 的工作拆解为三个核心维度：
1. **架构与预期管理**：在写代码前，帮客户界定 AI 能力边界，选对入口（Chat / Claude Code / API / 托管 Agent）与模型。
2. **现场快速原型与集成**：在客户现有代码库中安全地使用 Claude Code，通过 MCP 打通内部系统，并用 Skills 沉淀团队规范。
3. **实验驱动的试点交付**：用数据（基线 + Eval）证明 ROI，通过最小可用切片（First Small Slice）推动首批种子用户落地，最终实现组织级规模化采用。

### 开发者协作的 4D 框架（AI Fluency for Builders）
在高频使用 AI 辅助开发与构建 Agent 时，FDE 必须守住 4 条底线：
* **Delegation（委派）**：明确哪些确定性逻辑交给传统代码，哪些模糊推理交给模型。
* **Description（描述）**：用结构化约束（Schema、SOP、测试用例）定义意图，而非模糊的自然语言。
* **Discernment（鉴别）**：默认模型输出存在潜在缺陷，通过自动化校验和人工 Review 兜底。
* **Diligence（尽责）**：AI 生成的代码和决策，最终的安全性、合规性与生产稳定性由工程师全权负责。

---

## 二、架构决策与上下文工程

### 1. Workflow 还是 Agent？
这是 FDE 进场后的首要架构决策。Anthropic 的核心工程原则是：**能用简单、确定性的方案解决，就绝不引入复杂自治。**

| 维度 | Workflow（确定性编排） | Agent（自主循环） |
| :--- | :--- | :--- |
| **执行路径** | 预先由代码定义好步骤（如：路由 → 抽取 → 校验 → 写入） | 模型自主决定调用哪些工具、执行多少步、何时终止 |
| **适用场景** | 80% 的企业业务流（工单分类、合同审核、报表生成） | 步骤无法穷举的开放式任务（复杂 Bug 排查、跨库代码重构） |
| **成本与延迟** | 低且可预测 | 高且波动大（存在死循环风险，必须设置 `max_turns`） |
| **可观测性** | 极易排查和单步评估 | 需要完整的 Trace 日志记录每一步的推理与工具返回 |

### 2. 模型选型与路由策略
不要在所有节点都用旗舰模型，FDE 需要在**能力、延迟、成本**之间做分层路由：
* **轻量模型（Haiku 系列）**：高频分类、意图路由、简单字段抽取、实时护栏检查。
* **主力均衡模型（Sonnet 系列）**：日常代码生成、绝大多数生产级 Agent 与 Workflow 的默认首选。
* **旗舰推理模型（Opus 系列）**：复杂架构设计、长链路深度推理、作为高阶裁判模型（LLM-as-a-Judge）。
* **Extended Thinking（深度思考）**：仅在复杂规划、数学/逻辑推导或疑难排错时按需开启，避免在简单任务上浪费推理 Token。

### 3. 上下文工程（Context Engineering）与成本控制
* **警惕上下文腐烂（Context Rot）**：即使上下文窗口很大，塞入过多无关日志或历史对话也会显著降低模型注意力与遵循指令的能力。应坚持“按需检索（Just-in-Time Retrieval）”和定期摘要压缩。
* **Prompt Caching（提示词缓存）**：企业场景中，System Prompt、工具定义（Tools Schema）和背景文档往往体积庞大且高度重复。**务必开启缓存**，将静态内容放在前缀，动态用户输入放在末尾，可大幅降低首字延迟（TTFT）并最高节省 90% 的输入成本。

---

## 三、Claude Code 生产级工程实战

在客户现场，FDE 经常需要快速接手庞大的遗留代码库。Claude Code 不仅是终端聊天工具，更是一套可编程的工程自动化平台。

### 1. 编写高信噪比的 `CLAUDE.md`
`CLAUDE.md` 是项目级的常驻指令文件，每次启动自动加载。**切忌写成几千行的百科全书**，应只保留高频命令与 AI 容易踩坑的硬性约束：

```markdown
# 构建与测试命令
- 运行单元测试: `pytest tests/unit -q`
- 类型检查: `mypy src/`
- 代码格式化: `ruff check --fix .`

# 架构与安全红线
- 所有数据库写操作必须通过 `src/repositories/` 封装，严禁在 API 路由层直接拼接 SQL。
- 严禁修改 `legacy_billing/` 目录下的任何文件。
- 新增接口必须同步在 `tests/integration/` 补充鉴权测试用例。
```

### 2. Hooks（钩子）：把“口头嘱咐”变成“确定性门禁”
在 Prompt 里提醒模型“改完代码记得跑测试”不可靠，生产环境必须用 **Hooks** 在特定生命周期事件上挂载确定性脚本：
* **`PreToolUse`**：工具执行前拦截。例如：拦截 `rm -rf`、禁止直接 `git push origin main`、禁止读取 `.env` 密钥文件。
* **`PostToolUse`**：工具执行后自动校验。例如：每次编辑完 `.ts` 或 `.py` 文件，自动运行 Linter/单测，若失败则直接将 `stderr` 喂回给 Claude 强制修复。

示例配置（`.claude/settings.json`）：
```json
{
  "hooks": {
    "PostToolUse": [
      {
        "matcher": "Edit|Write",
        "hooks": [
          {
            "type": "command",
            "command": "ruff check --quiet . || (echo 'Lint failed, please fix before proceeding.' >&2; exit 2)"
          }
        ]
      }
    ]
  }
}
```
*(注：在 Hook 脚本中返回非零退出码如 `exit 2`，会将错误输出反馈给 Claude 并阻止其继续后续操作。)*

### 3. Headless 模式与 CI/CD 集成
FDE 常将 Claude Code 以无头模式（Non-interactive）集成进 GitHub Actions / GitLab CI，实现自动化 PR 审查、安全扫描或日志归因：

```bash
claude -p "审查本次 git diff 中的安全漏洞与性能隐患，仅以 JSON 格式输出问题列表" \
  --allowedTools "Bash(git diff:*),Read,Grep" \
  --output-format json
```

---

## 四、扩展生态架构：MCP、Skills 与 Subagents

在 Anthropic 生态中，很多开发者容易混淆不同扩展组件的边界。记住下面这张**架构分工表**：

| 组件 | 核心定位 | 加载/触发时机 | 典型应用场景 |
| :--- | :--- | :--- | :--- |
| **`CLAUDE.md`** | 全局常驻规矩 | 每次会话必加载 | 项目架构、常用命令、代码规范 |
| **MCP** | 外部系统的标准化连接层 | 按需调用外部能力 | 连接企业 Jira、数据库、内部 API、Slack |
| **Skills (`SKILL.md`)** | 可复用的领域 SOP 技能包 | 渐进式披露（匹配任务时才加载正文） | 线上故障排查流程、标准周报生成、合规审查 |
| **Hooks** | 确定性的安检门/自动化校验 | 工具调用前后的生命周期事件 | 自动跑单测、拦截高危 Shell 命令 |
| **Subagents** | 独立上下文的隔离执行单元 | 主任务派发子任务时启动 | 并行调研 50 个文件并仅返回摘要，防止污染主上下文 |

### 1. MCP（Model Context Protocol）核心设计
MCP 是连接 AI 与企业内部系统的通用协议（Client-Server 架构），包含三大原语：
* **Tools（工具）**：模型控制（Model-controlled），执行动作或查询（如 `query_orders`、`create_jira_ticket`）。
* **Resources（资源）**：应用/用户控制，向模型暴露只读上下文数据（如日志文件、数据库 Schema）。
* **Prompts（提示词模板）**：用户显式触发的标准化交互模板。

使用 Python `FastMCP` 快速构建一个企业内部工单查询 Server：
```python
from mcp.server.fastmcp import FastMCP

mcp = FastMCP("enterprise-ops")

@mcp.tool()
def get_incident_details(incident_id: str) -> str:
    """根据故障单号查询线上报警详情与影响范围。"""
    # 实际生产中此处对接内部 PagerDuty / Jira API
    return f"Incident {incident_id}: Payment API 502 spike in us-east-1."

@mcp.resource("ops://runbooks/payment-502")
def get_payment_runbook() -> str:
    """获取支付网关 502 故障的标准排查手册。"""
    return "1. 检查下游网关超时日志; 2. 核对数据库连接池水位; 3. 必要时触发降级开关。"

if __name__ == "__main__":
    mcp.run()
```

### 2. Agent Skills（`SKILL.md`）与渐进式披露
为了避免把几十个业务 SOP 一次性塞进系统提示词撑爆上下文，Skills 采用**渐进式披露（Progressive Disclosure）**：
1. 启动时，模型只读取每个 `SKILL.md` 顶部的 YAML 元数据（`name` 和 `description`），消耗极少 Token。
2. 当用户意图命中 `description` 时，模型才按需读取该 `SKILL.md` 的完整正文并按 SOP 执行。

```markdown
---
name: incident-triage
description: 当用户要求排查线上报警、分析 5xx 错误日志或定位生产故障时使用。
allowed-tools: Bash(kubectl logs:*), Read, Grep, mcp__enterprise-ops__get_incident_details
---

# 线上故障排查标准流程 (SOP)

1. 调用 `get_incident_details` 获取报警上下文与受影响服务。
2. 使用 `kubectl logs` 拉取最近 10 分钟的错误堆栈。
3. 对照 `docs/error-codes.md` 定位根因，严禁在未获人工确认前执行任何重启或写操作。
4. 按以下格式输出排查报告：根因假设、关键日志证据、建议修复方案。
```

---

## 五、FDE 交付方法论（Delivery Methodology）

技术落地只占 FDE 成功的一半，另一半在于**用工程化和科学实验的方式推动项目交付**。

### 1. 建立最小 Eval（评估集）
永远不要凭“肉眼试了几个 Case 觉得不错”就推向生产。在写第一版完整逻辑前，先和业务方收集 **20–50 条真实历史样本**构建 Eval：
* **Code-based Grader（代码校验）**：优先用确定性代码检查格式（JSON Schema）、代码编译/单测通过率、工具调用参数准确性。
* **LLM-as-a-Judge（模型裁判）**：针对摘要质量、语气合规性等主观维度，制定明确的 1–5 分打分表（Rubric），用高阶模型批量打分。
* **回归测试铁律**：每次调整 Prompt、升级模型或修改 MCP 工具描述，都必须重跑 Eval，确保没有引入回归退化。

### 2. 《试点计划书（Pilot Plan）》标准模板
Anthropic 官方 FDE 路径的最终考核产出就是一份完整的《试点计划书》。在任何企业项目启动前，必须与客户对齐以下 4 个刚性模块：

```markdown
# [项目名称] AI 试点计划书 (Pilot Plan)

## 1. 业务痛点与当前基线 (Baseline)
- **目标场景**：（例如：客服团队处理“退换货政策咨询”类工单）
- **当前基线数据**：人工平均处理耗时 8 分钟/单，首次解决率 78%，日均工单量 400 单。

## 2. 成功指标 (Success Criteria - 动手前对齐)
- **效率指标**：AI 辅助生成草稿后，人工平均处理耗时降至 <= 3 分钟/单。
- **质量指标**：在 50 条历史 Eval 集上，政策引用准确率 >= 95%，幻觉率 <= 1%。
- **采纳指标**：试点期第 2 周结束时，种子用户日均主动使用率 >= 70%。

## 3. 第一阶段最小可用切片 (First Small Slice)
- **范围边界**：仅接入“退换货政策”知识库，输出为“人工审核后发送的回复草稿”（Human-in-the-loop）。
- **明确不做**：本期不自动直接回复客户、不处理涉及退款打款的写操作。

## 4. 风险控制与回退机制 (Risk & Fallback)
- **数据安全**：PII（手机号、银行卡号）在进入模型前通过正则脱敏。
- **兜底策略**：当模型置信度低或涉及投诉升级时，自动标记 `[需人工介入]` 并按原流程流转。
```

---

## 六、推动企业级采用（Driving Adoption）与避坑指南

很多技术优秀的 AI 系统最终沦为“一次性 Demo”，通常是因为忽略了上线后的推广与迭代：

1. **种子用户策略（First Wave）**：不要一开始就全员推广。挑选 5–10 名业务骨干作为首批用户，手把手带他们跑通真实工作流。
2. **高频复盘 Failure Modes**：上线第一周，每天导出真实 Bad Cases（失败日志），区分是**工具数据缺失**、**SOP 描述不清**还是**模型能力边界**，以“天”为单位快速迭代。
3. **从个人技巧到组织资产**：把种子用户摸索出的高效用法，固化为团队共享的 `SKILL.md`、MCP 工具和 `CLAUDE.md`，降低后续新用户的学习门槛。

---

## 七、开发者进阶行动清单

如果你想立刻将这套方法论内化为实战能力（或用于求职 FDE 岗位），建议按以下顺序完成一个端到端作品集项目：

1. **选定一个具体企业痛点**（如：研发团队的自动化 PR 安全审查，或运维团队的报警自动归因）。
2. **搭建核心工程**：用 Python 写一个对接真实数据源（如 GitHub API / 本地 SQLite）的 **MCP Server**，并配套编写 1 个 **`SKILL.md`** 和 1 套 **Hooks 校验脚本**。
3. **补齐 Eval 与基线**：构造至少 20 条测试用例，量化展示“引入 Skill + Hooks 前后”的准确率与稳定性差异。
4. **输出一页纸《试点计划书》**：附上 Token 成本估算与安全脱敏方案，这将直接拉开你与普通 Agent 开发者的差距。