# Agent 核心运行时底座 (`core/`)

> **定位**：自主可控、**零第三方重依赖**的纯 Python 白盒 Harness 参考实现，与 [`AGENT.md`](../AGENT.md) 的六大工程准则 1:1 对应，同时作为跨端 C++20 核心（[`core/native_cpp/`](native_cpp/README.md)）的语义基线。

---

## 目录与模块职责

| 子模块 | 源码入口 | 核心导出符号 | 解决的核心工程问题 |
| :--- | :--- | :--- | :--- |
| **`context`** | [`context/__init__.py`](context/__init__.py) | `TokenBudget`、`ContextEngine` | 静态 System Prompt 前缀保护（最大化 KV-Cache 命中）、`<status_bar>` 动态状态尾置注入与 Token 预算定义 |
| **`loop`** | [`loop/__init__.py`](loop/__init__.py) | `AgentState`、`LoopConfig`、`CircuitBreaker` | 8 态显式状态机、最大步数硬上限（默认 30）、连续报错熔断（默认 3）、相同动作死循环熔断（默认 2） |
| **`memory`** | [`memory/__init__.py`](memory/__init__.py) | `BaseMemory`、`WorkingMemory` | 短期工作记忆与 Scratchpad 临时状态池抽象，隔离在线会话与长期记忆写入 |
| **`planning`** | [`planning/__init__.py`](planning/__init__.py) | `PlanStep`、`Plan` | DAG 任务依赖建模与 `get_executable_steps()` 就绪节点解析 |
| **`reflection`** | [`reflection/__init__.py`](reflection/__init__.py) | `ValidationResult` | 反思/校验结果契约（`passed` / `feedback` / `suggested_revision`） |
| **`sandbox`** | [`sandbox/__init__.py`](sandbox/__init__.py) | `ToolExecutionResult`、`generate_idempotency_key` | 工具执行返回契约与外部写操作唯一幂等键注入 |
| **`native_cpp`** | [`native_cpp/README.md`](native_cpp/README.md) | `libagent_harness` (C++20 + C ABI) | Android / iOS / macOS 共享的零 GC 端侧 Harness 实现（含 4096 上下文预算、规则短路、PII 脱敏、C API、单测与基准） |

---

## 快速验证

```bash
# 运行核心仓库单元测试（含依赖 core/ 的用例）
uv run python -m unittest discover tests

# 编译并运行 C++20 端侧 Harness 单测（需 cmake + C++20 编译器）
cmake -S core/native_cpp -B core/native_cpp/build
cmake --build core/native_cpp/build
ctest --test-dir core/native_cpp/build --output-on-failure
```

---

## 关联文档

- 仓库工程准则：[`AGENT.md`](../AGENT.md)
- Harness 深度架构与实施规格：[`harness/README.md`](../harness/README.md) · [`harness/05_harness_developer_implementation_notes.md`](../harness/05_harness_developer_implementation_notes.md)
- 端侧 C++20 设计与实现：[`docs/architecture/ON_DEVICE_HARNESS_DESIGN.md`](../docs/architecture/ON_DEVICE_HARNESS_DESIGN.md) · [`core/native_cpp/README.md`](native_cpp/README.md)
- 工具注册与评测闭环：[`tools/README.md`](../tools/README.md) · [`evals/README.md`](../evals/README.md)
