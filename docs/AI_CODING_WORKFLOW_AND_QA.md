# AI 辅助编码工作流与代码质量验收指南

> **核心结论**：AI 写代码在局部语法和 happy path 上极强，但在不变量、失败语义、边界条件和架构演进上极不敏感。用好 Claude 等工具的关键是**把模糊需求收窄为硬约束**；验收质量的关键是**建立分层拦截流水线，把人工注意力只留在契约、边界与架构上**。

---

## 一、核心心智模型：AI 代码的典型失效模式

传统人工写代码容易出低级语法或漏考虑明显分支；AI 写代码恰恰相反——**看起来极其工整、CI 往往全绿，但缺陷藏在语义层和长期演化层**：

- **自证测试（Tautology Tests）**：测试和实现一起生成，核心依赖全被 mock，或直接复制实现公式断言内部调用，测试通过不代表契约正确。
- **静默吞错与防御性垃圾**：没理清数据契约时，习惯性加宽泛 `try/catch` 或 `if (!x) return null/[]`，把上游 bug 掩盖成静默脏数据。
- **过度抽象与重复造轮子**：不了解仓库已有工具，重写一套 helper；为一个调用点抽出多层 Factory / Wrapper / Manager。
- **隐蔽性能退化**：循环内 IO（N+1）、热路径多余深拷贝/序列化、无界缓存或协程泄漏。
- **Diff 污染**：顺手“美化”无关代码、留兼容 shim、`TODO` 占位或死分支。

**原则**：不要指望通过更长的自然语言 prompt 消除这些问题；必须用**静态规则 + 物理 Hook + 独立上下文对抗审查 + 团队 PR 硬门禁**闭环兜底。

---

## 二、编码阶段：输入控制决定输出上限

1. **契约与不变量先于实现**
   - 动笔前给出三项硬输入：**接口签名与数据结构**、**必须成立的不变量**（幂等、顺序、错误语义、并发安全）、**非目标与禁改范围**。
   - 涉及状态机、并发、跨模块协议或 schema 变更时，先输出设计（数据流、失败路径、改动文件清单），人工确认后再写代码，避免在 500 行 diff 上做架构返工。
2. **用仓库规则固化品味**
   - 把项目约定写进版本受控的 `CLAUDE.md` / `AGENTS.md`，不要每次在对话里重复口述。
   - 指定 1–2 个仓库内的**标杆文件**作为风格参照，比写大段抽象规范更有效。
3. **垂直切片 + 可执行闭环**
   - 每次只切一个可独立验证的最小垂直切片，控制单次改动在人工 5–10 分钟可审完的体量。
   - 给模型真实的本地反馈命令（typecheck、定向单测、最小复现脚本），并明令：**测试失败只能修根因，禁止改弱断言或加特判绕过**。
4. **严格上下文隔离**
   - 探索、实现、Review 分离上下文。同一会话内让模型自审刚写的代码存在严重确认偏误，Review 必须切到零历史上下文的独立会话。

---

## 三、个人 / 小团队自动化流水线（Rules + Hooks + 子 Agent Review）

```mermaid
flowchart LR
    Spec[契约与边界] --> Impl[主 Agent 编码]
    Impl --> PostHook[PostToolUse: format 与增量类型检查]
    PostHook -->|报错回流| Impl
    PostHook --> PreHook[Stop/Pre-commit: 定向测试与静态门禁]
    PreHook -->|失败阻断| Impl
    PreHook --> SubReview[独立 Subagent 审 Diff]
    SubReview -->|P0/P1 缺陷| Impl
    SubReview --> Human[人工终审并提 PR]
```

### 1. Rules 层：`CLAUDE.md` / `AGENTS.md`

根目录规则控制在 **80–120 行内**（过长会显著稀释遵循率），模块专属不变量下沉到对应子目录的 `CLAUDE.md`。

**精简模板**：

```markdown
# Project Rules

## Commands (Verification)
- Format & lint single file: `<cmd>`
- Typecheck: `<cmd>`
- Targeted unit test: `<cmd>`

## Architecture Boundaries
- `domain/` MUST NOT import `infra/` or `api/`.
- All external IO goes through `pkg/client/`; never instantiate raw HTTP/DB clients inline.

## Hard Bans
- No silent fallbacks: never swallow errors in `catch` to return `null`/`[]`/defaults unless specified by contract.
- No type escapes (`as any`, `@ts-ignore`, `nolint`, `# type: ignore`) without inline justification.
- No new third-party dependencies without explicit approval.
- No speculative abstractions (factories/wrappers) for a single call site.
- Never weaken, skip, or delete failing assertions to make tests pass.

## Reference Implementations
- Service & error handling style: `src/orders/service.ts`
- Test style (contract-driven, minimal mocks): `src/orders/service.test.ts`
```

### 2. Hooks 层：把口头约定变成物理阻断

模型会忘 Rule，但绕不过 Hook 的非零退出码。按时机拆三层：

| 阶段 | 触发点 | 执行内容 | 耗时预算 | 目标 |
| :--- | :--- | :--- | :--- | :--- |
| **防破坏** | `PreToolUse` | 拦截禁区文件修改（lockfile、CI、生产 migration、鉴权核心）；检测测试 diff 是否新增 `.skip`/删断言 | < 200ms | 防止静默篡改边界与测试作弊 |
| **即时反馈** | `PostToolUse`（仅写/改工具） | 对变更文件执行 formatter + 单文件 lint + 增量 typecheck，错误通过 stderr 直接回流 | < 3s | 把错误压在当下，避免多文件连锁出错 |
| **收尾门禁** | `Stop` Hook 或 `pre-commit` | 关联 diff 的定向单测 + 全量 typecheck + 未使用导出/循环依赖扫描 | < 30s | 保证交付物静态与局部行为可信 |

> **注意**：绝不把耗时数分钟的全量 E2E 塞进本地 hook，否则工程师很快会习惯性 `--no-verify` 绕过全部检查。

**Hook 检查脚本要点**（示例逻辑）：
- `PostToolUse`：从 stdin/env 取到被修改路径 → 仅对代码文件跑对应 linter/typechecker → 非零退出并把精简报错输出到 stderr。
- `PreToolUse`：匹配受保护路径正则或检测 test 文件新增 `\.skip\(|xit\(|@pytest\.mark\.skip` → 返回非零并提示需人工显式确认。

### 3. 独立 Subagent Review 层：对抗式审 Diff

主 Agent 跑完本地门禁后，拉起一个**只读、无前序对话历史**的 Reviewer Subagent。

- **输入仅给三项**：
  1. `git diff <base>`
  2. 本次任务的契约、不变量与非目标摘要
  3. 改动涉及的上下游接口定义（按需读取）
- **高风险改动并行拆分**：涉及鉴权、资金、外部输入解析时，同时跑一个通用工程 Reviewer + 一个安全专项 Reviewer，合并去重后交主 Agent 修复。

**对抗式 Review Prompt 模板**：

```markdown
You are an adversarial code reviewer. You did NOT write this code.
Review ONLY the provided diff against the stated contract and invariants.

Focus strictly on high-confidence P0/P1 defects:
1. Broken invariants, state corruption, or silent error swallowing / fallback.
2. Edge cases: empty/null inputs, bounds, concurrency races, reentrancy, cancellation, resource leaks.
3. Performance regressions: N+1 IO, unbounded growth, avoidable hot-path allocations.
4. Test fraud: tests mocking the core logic under test, testing implementation details, or skipping failure paths.

Output rules:
- Report ONLY concrete bugs with: `[P0|P1] file:line`, exact trigger scenario / counterexample, and observable impact.
- Do NOT comment on formatting, naming preferences, style nitpicks, or praise.
- If no P0/P1 defects exist, output `LGTM (no blocking issues found)`.
```

---

## 四、代码质量验收四层漏斗

| 层级 | 手段 | 拦截的 AI 典型缺陷 | 负责人 |
| :--- | :--- | :--- | :--- |
| **L1 静态门禁** | strict typecheck、lint、未使用导出、循环依赖、SAST、secret 扫描 | 幻觉 API、类型逃逸、死代码、低级安全漏洞 | 本地 Hook + CI |
| **L2 行为验证** | **先审测试再跑测试**；边界/错误路径用例；真实依赖集成冒烟 | 自证测试、过度 mock、只测 happy path、回归 | 自动化 + 人工审测试 |
| **L3 语义与架构审查** | 按高杠杆清单审 Diff（不逐行审语法） | 吞错、脏状态、N+1、并发竞争、造轮子、过度抽象 | 人工（核心杠杆） |
| **L4 对抗式交叉评审** | 零上下文 Subagent / CI AI 预审（仅 P0/P1） | 人工易遗漏的隐蔽边界与安全漏洞 | 独立 Agent + 人工裁决 |

---

## 五、团队工程规范：PR 门禁与 Review 清单

团队规模化使用 AI 后，首要风险是 **Review 吞吐量崩盘**（生成代码成本趋近于 0，大 PR 泛滥，Reviewer 被迫走过场）。团队治理必须先卡住 PR 准入，再统一审查杠杆。

### 1. PR 准入硬门禁（CI 拦截，不达标不进人工队列）

- **Diff 体积上限**：单 PR 有效代码变更（排除生成文件、锁文件、快照）控制在 **≤ 300–400 行**；重构 PR 与行为变更 PR 严格分离。
- **CI 强制阻断项**：
  - 严格类型检查与 lint 零报错。
  - **抑制注释 Diff 门禁**：本次 diff 新增 `eslint-disable` / `ts-expect-error` / `nolint` / `noqa` 必须标红并要求人工特批。
  - **Diff Coverage**：仅卡新增/修改行的测试覆盖率（不卡历史欠债），同时禁止新增 `.skip` 或空断言。
  - **架构边界检查**：在 CI 中固化模块依赖规则（如 `dependency-cruiser` / `import-linter` / `ArchUnit`）。
  - **依赖变动门禁**：`package.json` / `go.mod` / `pyproject.toml` 等变动自动触发 Owner/安全审批（防幻觉包与供应链风险）。
  - **CI AI 预审（可选）**：仅允许发 P0/P1 阻断评论且必须附触发反例；**严禁 nitpick 刷屏**，避免触发告警疲劳。

### 2. PR 模板（可直接用于 `.github/pull_request_template.md`）

```markdown
## 1. 契约变更与不变量
- 改前行为：
- 改后行为：
- 必须维持的不变量：

## 2. 非目标（Out of Scope）
- 明确本次不改的内容：

## 3. 验证证据
- 执行的检查命令与结果：
- 覆盖的边界/失败路径（勿仅写“测试通过”）：

## 4. 高风险点自注
- [ ] 涉及数据库 Schema / Migration
- [ ] 涉及并发、锁、缓存一致性或幂等
- [ ] 涉及鉴权、权限边界或外部不可信输入
- [ ] 新增第三方依赖
（勾选任意项请补充说明）
```

### 3. 团队 AI 代码 Review 10 分钟速查清单

按优先级从上到下审，不要从第一行往下逐行读语法：

| 审查顺序 | 核查问题 | 命中即打回的红旗 |
| :--- | :--- | :--- |
| **1. 先看 Test Diff** | 断言的是外部可观测契约，还是内部实现复读？错误路径测了吗？ | 核心依赖全被 mock；只测 happy path；测试里复制实现逻辑自证；改弱或删掉原有断言 |
| **2. 契约与错误语义** | 异常显式传播了吗？中途失败后状态一致、资源释放了吗？ | 宽泛 `try/catch` 返回 `null`/`[]`/默认值；无幂等保障的盲目重试；锁/连接/句柄泄漏 |
| **3. 边界与复杂度** | 空集、超大输入、并发重入、超时取消如何表现？ | 循环内查库/RPC（N+1）；热路径多余拷贝/序列化；无界 Map/缓存/队列 |
| **4. 架构与 Diff 卫生** | 复用了项目已有能力吗？改动边界干净吗？ | 仓库已有同类工具却重写；单调用点抽多层抽象；夹带无关重构；遗留 shim / `TODO` |

### 4. 团队三条运行铁律

1. **署名即担责**：PR 作者必须能解释每一处状态转换与失败路径。被问到“这里为什么这样写”而回答“AI 生成的”，直接关闭 PR。
2. **第 2 次出现就转机器规则**：同一类 AI 问题在 Review 中出现第二次，停止口头提醒，立刻固化为 lint 规则、Hook 检查或 `AGENTS.md` 禁令，持续压低人工审查成本。
3. **每周抽样审计“全绿 PR”**：每周抽查 2–3 个已合入的 AI 主导 PR，专门复盘测试真实性与架构侵蚀，防止团队在“CI 全绿”的幻觉下积累隐性技术债。

---

## 六、技术栈落地示例：Go + Modern C/C++（音视频/RTC）+ CGO/SWIG

面向 **Go（高并发微服务/分布式中间件）+ Modern C/C++（FFmpeg/WebRTC/GStreamer/Android NDK）+ CGO/SWIG 桥接**的技术栈，通用 Web/CRUD 规则无法覆盖核心风险（内存与句柄泄漏、数据竞争、实时线程阻塞、PTS/时钟回绕、Goroutine 泄漏、跨 CGO 生命周期错配），必须按语言边界拆分层级并绑定对应的 Sanitizer / Race 检测器。

### 1. 规则目录分层（按路径条件加载，避免上下文污染）

```text
~/.claude/CLAUDE.md              # 个人全局（≤40行）：通用工程铁律
<repo>/CLAUDE.md                 # 仓库根（≤80行）：构建入口、目录依赖、标杆文件
<repo>/.claude/rules/
  ├── cpp-media.md               # paths: **/*.{c,cc,cpp,h,hpp}
  ├── go-backend.md              # paths: **/*.go
  ├── cgo-bridge.md              # paths: **/*cgo*, **/*.i, **/bridge/**
  └── proto-api.md               # paths: **/*.proto, **/*.api
<repo>/.claude/settings.json     # Hooks 路由配置
```

### 2. 分语言核心 Rules（`.claude/rules/`）

#### `cpp-media.md`（Modern C++ / FFmpeg / WebRTC / GStreamer / NDK）
- **资源所有权强制 RAII**：FFmpeg 裸对象（`AVFrame` / `AVPacket` / `AVFormatContext` / `AVCodecContext` / `SwsContext` / `SwrContext`）一律封装进自定义 `std::unique_ptr<T, Deleter>`；循环复用前必须 `av_packet_unref` / `av_frame_unref`；GStreamer 显式标注 `transfer full / floating / none`。
- **实时音视频热路径红线**：采集/渲染回调、RTP 收发、编解码线程内**禁止**阻塞 IO、重锁竞争、逐帧 `malloc`/`new`/`std::vector` 扩容、同步写盘日志；帧缓冲用预分配对象池或 ring buffer，禁止多余整帧 `memcpy`。
- **时间基与协议回绕**：严禁混用 `AVRational` time_base（stream / codec / 90kHz RTP / ms）；所有换算走 `av_rescale_q`；必须处理 `AV_NOPTS_VALUE` 以及 RTP 16-bit seq / 32-bit timestamp 回绕。
- **编解码状态机**：FFmpeg 必须走完整的 `avcodec_send_packet` / `avcodec_receive_frame` 循环，严格区分 `AVERROR(EAGAIN)`、`AVERROR_EOF` 与真错误；EOF 时必须 flush 排空缓冲帧。
- **JNI / Android NDK**：严禁跨线程缓存 `JNIEnv*`；子线程经 `JavaVM::AttachCurrentThread` 获取并在退出前 Detach；循环内 `LocalRef` 必须 `DeleteLocalRef`。
- **安全与步长计算**：禁止裸 `new`/`delete`；步长（`linesize` / stride）与缓冲区偏移计算禁止有符号/无符号隐式窄化，关键返回值标 `[[nodiscard]]`。

#### `go-backend.md`（Go / Kratos / Go-Zero / gRPC / NSQ / 存储）
- **Goroutine 退出保证**：每个 `go func()` 必须绑定 `ctx.Done()` 或由 `errgroup` / `sync.WaitGroup` 回收；禁止无界派生 goroutine（必须配 worker pool 或信号量）。
- **Context 贯通**：请求链路（gRPC / HTTP / DB / Redis / NSQ）透传 `context.Context`，禁止内部擅自用 `context.Background()` 截断超时与 cancel。
- **锁与 Channel 纪律**：明确 channel 关闭权（仅 sender 关闭）；**严禁持锁做网络 IO / RPC / channel 阻塞操作**；多锁场景注释锁序；禁止拷贝 `sync.Mutex`。
- **错误语义**：保留错误链（`fmt.Errorf("...: %w", err)`），用 `errors.Is` / `errors.As` 判定，禁止字符串匹配；禁止 `_ =` 静默忽略写流 `Close()` / `Flush()` 错误。
- **热路径内存防坑**：大 buffer 走 `sync.Pool`（归还前 Reset 并设上限防大块内存钉死）；`for-select` 内禁用 `time.After`（用 `time.NewTimer` + `Reset`）；HTTP `resp.Body` 必须 drain + `Close()` 保连接复用；避免小切片引用超大底层数组。
- **分布式与分层**：NSQ 消费与 RPC 重试必须具备幂等键与有界退避；Kratos / Go-Zero 严格单向分层（`service/handler → biz/logic → data`），禁止把 ORM struct 直接暴露为 API / proto DTO。

#### `cgo-bridge.md`（CGO / SWIG 跨语言边界）
- 严禁将含 Go 指针的结构体交给 C 持久化（违反 cgo pointer passing rules 直接 panic）。
- 跨边界内存谁分配谁释放，Go 侧用显式 `Close()` + `defer C.free`，**禁止依赖 `runtime.SetFinalizer` 回收大帧 C 内存**。
- 禁止在音视频逐帧热路径频繁跨越 CGO 边界（把 media pipeline 留在 C++，Go 只管控制面/信令面，或批量传递）。

### 3. Claude Code Hooks 路由配置（`.claude/settings.json`）

```json
{
  "hooks": {
    "PreToolUse": [
      {
        "matcher": "Edit|Write",
        "hooks": [
          {
            "type": "command",
            "command": "scripts/claude-hooks/guard-protected-and-tests.sh"
          }
        ]
      }
    ],
    "PostToolUse": [
      {
        "matcher": "Edit|Write",
        "hooks": [
          {
            "type": "command",
            "command": "scripts/claude-hooks/fast-check-on-save.sh"
          }
        ]
      }
    ],
    "Stop": [
      {
        "matcher": "",
        "hooks": [
          {
            "type": "command",
            "command": "scripts/claude-hooks/verify-before-stop.sh"
          }
        ]
      }
    ]
  }
}
```

**三个脚本职责**：
1. **`guard-protected-and-tests.sh`（< 200ms）**：拦截未授权修改 `go.sum`、`CMakePresets.json`、`.github/workflows/**`、`migrations/**`；拦截写入新增 `//nolint`、`#pragma clang diagnostic ignored`、`t.Skip(`、`GTEST_SKIP(`。
2. **`fast-check-on-save.sh`（< 3s）**：`.go` 跑 `gofmt -w "$FILE" && go vet "$(dirname "$FILE")"`；`.c/.cc/.cpp/.h/.hpp` 跑 `clang-format -i "$FILE"`，存在 `build/compile_commands.json` 时追加高信号 `clang-tidy -p build --checks='-*,bugprone-*,clang-analyzer-*,cppcoreguidelines-owning-memory' "$FILE"`。
3. **`verify-before-stop.sh`（< 30s）**：有 `.go` 改动仅对受影响包跑 `go test -race -count=1 <pkgs>` + `golangci-lint run --new-from-rev=HEAD`；有 C/C++ 改动用预建 **ASan + UBSan** 构建目录（`build-asan`，CMake + Ninja 增量编译）跑受影响的 GTest。

### 4. Go 与 C/C++ 差异化 CI 门禁及专项 Review

| 门禁维度 | Go 栈（微服务 / 中间件） | C/C++ 栈（FFmpeg / WebRTC / NDK） |
| :--- | :--- | :--- |
| **静态分析** | `golangci-lint` 开启 `errcheck`, `bodyclose`, `govet`, `nilerr`, `staticcheck`, `depguard`（锁分层依赖） | `-Wall -Wextra -Werror` + `clang-tidy`（`bugprone-*`, `clang-analyzer-*`, `performance-*`, `concurrency-*`） |
| **动态检测（核心）** | `go test -race` + `uber-go/goleak` 自动捕获 goroutine 泄漏 | 双构建矩阵：**ASan + UBSan** 跑全量 GTest；RTC / 多线程模块强制加跑 **TSan** |
| **性能回归** | 关键热路径 `go test -bench -benchmem` + `benchstat` 卡 `allocs/op` 与 `B/op` | 编解码/滤波基准测试记录单帧延迟 P99 与堆分配次数，防引入多余 `malloc`/`memcpy` |
| **接口与 ABI 兼容** | `buf breaking` 卡 `.proto` 破坏性变更 | 公开头文件污染检查（禁止公开头透出 FFmpeg / 第三方内部头） |

**独立 Subagent Reviewer 补充核查项**：
- 审 `.c/.cc/.cpp/.h/.hpp`：强制核查 `AVFrame`/`AVPacket` 释放路径、early-return 泄漏、PTS/seq 回绕、实时线程锁与堆分配、`linesize` 越界。
- 审 `.go`：强制核查 `go func()` 退出路径、`ctx` 断链、持锁 IO、channel 死锁与重复关闭、`resp.Body` 泄漏。
- 审 CGO / SWIG：强制核查跨边界指针生命周期、C 侧内存释放、热路径跨界频率。
