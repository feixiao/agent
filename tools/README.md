# 工具注册协议与网关 (`tools/`)

> **定位**：与 [`core/`](../core/README.md) 配套的极简纯 Python 工具注册原型，遵循 [`AGENT.md`](../AGENT.md) 的渐进式工具披露（L0 紧凑摘要 → L1 详细参数 → L2 示例与反例）与写操作幂等约束。

---

## 当前实现与目录状态

| 路径 | 状态 | 说明 |
| :--- | :--- | :--- |
| [`__init__.py`](__init__.py) | 已实现 | 提供 `ToolRegistry`：`register(name, description)` 装饰器自动提取函数签名与 Docstring，`get_tool(name)` 获取执行器，`list_schemas()` 导出结构化 Schema 字典 |
| `builtin/` | 规划占位 | 预留给通用内置高频原语（当前为空目录） |
| `mcp_servers/` | 规划占位 | 预留给跨模块复用的 MCP 服务封装（当前为空目录） |

---

## 可运行的工具工程与 MCP 实战入口

如果你在找完整的工具发现、语义路由、MCP Docker 部署或生产级工具运行时实现，请直接查阅仓库中已落地的模块：

- **第 4 章工具工程实验（含 MCP 部署、动态发现、语义路由与协同审批）**：[`experiments/ai-agents-in-depth/chapter4/README.md`](../experiments/ai-agents-in-depth/chapter4/README.md) · [`experiments/ai-agents-in-depth/chapter4/DOCKER_DEPLOYMENT.md`](../experiments/ai-agents-in-depth/chapter4/DOCKER_DEPLOYMENT.md)
- **MCP vs Skill Hub 选型决策 Skill**：[`experiments/ai-agents-in-depth/skills/mcp-skill-hub/SKILL.md`](../experiments/ai-agents-in-depth/skills/mcp-skill-hub/SKILL.md)
- **工具运行时与认知卸载实施规格**：[`harness/05_harness_developer_implementation_notes.md`](../harness/05_harness_developer_implementation_notes.md)（§5）
- **C++20 端侧工具注册表与权限沙箱**：[`core/native_cpp/README.md`](../core/native_cpp/README.md)
