# 跨端 C++20 Agent Harness 核心 (`core/native_cpp/`)

> **定位**：[`docs/architecture/ON_DEVICE_HARNESS_DESIGN.md`](../../docs/architecture/ON_DEVICE_HARNESS_DESIGN.md) 的跨平台 C++20 参考实现（`libagent_harness`），与 [`core/`](../README.md) Python 白盒基线保持语义对齐，通过稳定 C ABI（[`include/harness.h`](include/harness.h)）向 Swift（iOS / macOS）与 Kotlin JNI（Android）暴露零 GC 确定性底座。

---

## 目录结构与模块映射

```text
core/native_cpp/
├── CMakeLists.txt                   # C++20 构建配置：静态库、动态库、单测、性能基准
├── include/
│   ├── harness.h                    # 跨语言 C ABI（供 Swift / Kotlin JNI 绑定）
│   └── harness/
│       ├── agent_state.hpp          # 显式状态机枚举与状态流转
│       ├── circuit_breaker.hpp      # 步数/连续错误/重复调用三道硬熔断
│       ├── context_engine.hpp       # 静态前缀保护、4096 窗口装配与尾置状态栏
│       ├── token_budget.hpp         # 端侧 TokenBudget::create_on_device_4096() 预算模型
│       ├── router.hpp               # 规则短路 (<1ms) / 本地模型 / 云端路由仲裁
│       ├── tool_registry.hpp        # 工具注册表与渐进式 Schema 暴露
│       ├── sandbox.hpp              # 权限闸门、不可逆操作二次确认与幂等键执行沙箱
│       ├── pii_sanitizer.hpp        # 出端隐私脱敏与回填
│       ├── memory.hpp               # 端侧分层工作记忆管理
│       ├── model_backend.hpp        # IModelBackend 抽象接口（可挂接系统模型 / llama.cpp / 云端）
│       ├── harness_engine.hpp       # HarnessEngine 主控制回路（process_turn）
│       └── json.hpp                 # 零外部依赖轻量 JSON 工具
├── src/
│   └── harness_c_api.cpp            # C ABI 桥接实现
├── tests/
│   └── test_main.cpp                # C++ 核心单元测试（harness_test）
└── benchmark/
    └── benchmark_main.cpp           # 微秒级延迟与吞吐基准（harness_benchmark）
```

---

## C ABI 集成契约（[`include/harness.h`](include/harness.h)）

原生宿主（Swift / Kotlin）只需挂载三类回调并驱动 `process_turn`：

1. **生命周期**：`agent_harness_create(config_json)` / `agent_harness_destroy(handle)`
2. **宿主回调注册**（`agent_harness_set_callbacks`）：
   - `agent_native_model_callback_t`：桥接 Apple Foundation Models / Android Gemini Nano / 本地引擎
   - `agent_native_tool_callback_t`：执行系统原生工具（EventKit / Contacts / AppFunctions），接收由 Harness 注入的 `idempotency_key`
   - `agent_user_confirmation_callback_t`：不可逆写操作前弹窗请求用户确认
3. **单轮执行**：`agent_harness_process_turn(handle, user_input_utf8, out_response_buf, ..., out_metadata_buf, ...)`

---

## 构建、测试与基准

```bash
# 1. 配置与编译（需要 CMake >= 3.20 与支持 C++20 的编译器）
cmake -S core/native_cpp -B core/native_cpp/build
cmake --build core/native_cpp/build

# 2. 运行单元测试
ctest --test-dir core/native_cpp/build --output-on-failure

# 3. 运行微基准测试
./core/native_cpp/build/harness_benchmark
```

构建产物包括 `libagent_harness_static`、`libagent_harness` 动态库、`harness_test` 与 `harness_benchmark`。

---

## 关联文档

- 架构设计原稿：[`docs/architecture/ON_DEVICE_HARNESS_DESIGN.md`](../../docs/architecture/ON_DEVICE_HARNESS_DESIGN.md)
- 端云 Harness 差异对比：[`harness/02_edge_vs_cloud_harness.md`](../../harness/02_edge_vs_cloud_harness.md)
- C++/Go 工业级框架选型：[`docs/architecture/AGENT_FRAMEWORKS_CPP_GO.md`](../../docs/architecture/AGENT_FRAMEWORKS_CPP_GO.md)
- Python 白盒参考基线：[`core/README.md`](../README.md)
