# 大模型微调小白入门实战手册（Mac Studio M4 Max 128GB 专版）

> **阅读对象**：已经理解大模型基本概念（知道什么是 Token、Prompt、推理、RAG），但**从没亲手微调过模型**的开发者。
> **硬件环境**：Mac Studio M4 Max（128GB 统一内存），全程基于 Apple 官方 **MLX（`mlx-lm`）**，不折腾 CUDA，也不推复杂数学公式。
> **目标**：看完这篇文档并跟着敲完两个案例，你会真正掌握**微调的原理直觉、数据构造、超参数怎么调、训练曲线怎么看、效果怎么量化验收，以及怎么合并部署**。
> **配套代码与一键验收**：本文所有脚本、YAML 配置、自动评测与一键验收脚本已准备好，直接位于 [`experiments/mlx-finetune-lab/`](../../experiments/mlx-finetune-lab/README.md)（单元测试见 [`tests/unit/test_mlx_finetune_lab.py`](../../tests/unit/test_mlx_finetune_lab.py)）。

---

## 目录

1. [一、先搞清边界：微调到底在干嘛？什么时候该用？](#一先搞清边界微调到底在干嘛什么时候该用)
2. [二、你的机器能跑多大：M4 Max 128GB 能力边界](#二你的机器能跑多大m4-max-128gb-能力边界)
3. [三、零公式看懂微调 6 个核心概念](#三零公式看懂微调-6-个核心概念)
4. [四、5 分钟配好 M4 Max 本地环境](#四5-分钟配好-m4-max-本地环境)
5. [五、实战案例 1（15 分钟热身）：给 3B 模型换一套“说话风格”](#五实战案例-115-分钟热身给-3b-模型换一套说话风格)
6. [六、实战案例 2（真实业务级）：中文工单转严格 JSON + 自动评测闭环](#六实战案例-2真实业务级中文工单转严格-json--自动评测闭环)
7. [七、进阶一步：SFT 之后，DPO 和 GRPO 是干嘛的？](#七进阶一步sft-之后dpo-和-grpo-是干嘛的)
8. [八、小白踩坑速查表（报错/没效果先查这里）](#八小白踩坑速查表报错没效果先查这里)
9. [九、跑完之后想深入看什么？](#九跑完之后想深入看什么)

---

## 一、先搞清边界：微调到底在干嘛？什么时候该用？

新手最常犯的错误，就是把微调当成“给模型灌新知识”。先记住一句最核心的口诀：

> **补新知识找 RAG，改习惯 / 控格式 / 降成本才用微调。**

### Prompt vs RAG vs 微调怎么选？

| 手段 | 类比 | 最擅长解决什么 | 不擅长什么 |
| :--- | :--- | :--- | :--- |
| **Prompt 工程** | 每次干活前口头嘱咐一遍 | 快速验证想法、临时改要求 | 提示词太长费 Token；小模型经常“左耳进右耳出” |
| **RAG（检索增强）** | 考试允许带参考书（开卷考） | 查公司文档、实时价格、频繁更新的事实知识 | 无法改变模型本身的语言风格、推理习惯和格式遵守度 |
| **微调（Fine-tuning）** | 上岗前集中岗前培训（闭卷考） | **固定输出格式（JSON/SQL）、统一口吻风格、特定领域分类/路由、把大模型能力“蒸馏”给小模型降本提速** | 塞大量新事实容易产生幻觉，且知识一变就得重训 |

### 微调家族里常见名词一句话白话

你平时看到的 **SFT、LoRA、QLoRA、DPO、GRPO**，其实分属两个维度：**“怎么训（方法）”** 和 **“训哪块参数（省显存技巧）”**。

```mermaid
flowchart LR
    Base["基座/指令模型\n(如 Qwen2.5-3B-Instruct)"] --> SFT["第一阶段：SFT（监督微调）\n喂「问题 → 标准答案」\n学会该怎么答"]
    SFT --> DPO["第二阶段（可选）：DPO\n喂「问题 → 好答案 vs 坏答案」\n改掉坏毛病/对齐偏好"]
    SFT --> GRPO["第二阶段（可选）：GRPO / RL\n给自动打分器（如单测/校验器）\n让模型自己试错刷题变强"]
```

* **SFT（Supervised Fine-Tuning，监督微调）**：入门 90% 的工作都是它。你准备一堆「用户怎么问 → 模型应该怎么答」的样本，让模型照着学。
* **LoRA / QLoRA**：不是新阶段，而是**省显存、防训傻的训练技巧**（后面第三章细讲）。SFT、DPO、GRPO 都可以套上 LoRA 来跑。
* **DPO / GRPO**：属于 SFT 之后的进阶“精修”手段，入门阶段**先把 SFT + LoRA 吃透就够解决绝大部分业务问题**。

---

## 二、你的机器能跑多大：M4 Max 128GB 能力边界

Mac Studio M4 Max 128GB 是个人玩微调的“甜点机”：

* **强项**：128GB **统一内存**（CPU 和 GPU 共用，不用来回拷贝），很多单卡 24GB/48GB NVIDIA 显卡装不下的模型，你都能直接装下。
* **短板**：GPU 绝对算力不如专业训练卡（A100/H100），所以**单步训练速度偏慢**，尤其是样本很长（比如每条 4000+ 字）时会明显变慢。
* **策略**：本地用 **3B–8B 小模型** 快速跑通流程、磨数据和验证想法；确认套路完全有效后，需要大规模训练再按小时租云端 GPU。

### 各尺寸模型在 M4 Max 128GB 上的实操定位

| 模型规模 | 推荐训练方式 | 内存占用估算 | 实操建议 |
| :--- | :--- | :--- | :--- |
| **0.5B – 3B**（如 Qwen2.5-3B） | QLoRA / LoRA / 甚至全参 | 6 – 35 GB | **小白入门首选**：下载快（~2GB）、几分钟跑完一轮，随便试错 |
| **7B – 14B**（如 Qwen2.5-7B / 14B） | 4-bit QLoRA / LoRA | 10 – 30 GB | **实用甜点区**：效果已经很能打，本地训练速度也能接受 |
| **30B – 32B** | 4-bit QLoRA + 梯度检查点 | 25 – 55 GB | 跑通 3B/7B 后再试，迭代一轮要等较久 |
| **70B** | 仅建议做推理 | 45 GB+ | 能塞进内存，但训练太慢，不划算 |

### 为什么 Mac 首选 `mlx-lm`，而不是 PyTorch？

* 网上大部分微调教程基于 `PyTorch + bitsandbytes + Unsloth`，但这些工具几乎都是为 **NVIDIA CUDA** 写的，在 Mac 上要么装不上，要么走 MPS 回退到 CPU，慢且容易内存爆炸。
* **`mlx-lm`** 是 Apple 官方专为 Apple Silicon 打造的框架，原生走 Metal GPU + 统一内存零拷贝，装包简单、命令极短、速度是 PyTorch MPS 的数倍。

> **小技巧（解锁更多 GPU 内存）**：macOS 默认限制 GPU 最多只用约 75% 内存（128GB 约 96GB）。跑 3B/7B 完全不用动它；以后如果要跑 32B 模型遇到内存上限，可以在终端临时调高到 112GB（重启失效，安全无害）：
> ```bash
> sudo sysctl iogpu.wired_limit_mb=114688
> ```

---

## 三、零公式看懂微调 6 个核心概念

真正动手前，把下面 6 个概念看懂，你就能避开 90% 的新手坑。

### 1. 全参微调 vs LoRA vs QLoRA

把大模型想象成一本 **1000 页的精装百科全书**：

* **全参微调（Full Fine-tuning）**：把整本书 1000 页全部撕掉重印一遍。
  * 缺点：内存占用巨大（权重 + 梯度 + 优化器状态通常要 4–8 倍显存）；数据量少的时候，很容易把原来的通用知识冲毁（**灾难性遗忘**，学完只会干这一件事，连“你好”都不会回了）。
* **LoRA（低秩适配）**：原书一字不动（**冻结原始权重**），只在书页旁边贴几十张**可撕的透明便利贴（Adapter）**，只训练这几张便利贴上的内容。
  * 推理时，把原书内容和便利贴内容叠加起来看（公式直觉就是 $W_{\text{新}} = W_{\text{原}} + \Delta W$，其中 $\Delta W$ 拆成两个很瘦小的矩阵相乘，参数量只有原模型的 0.1%–2%）。
  * 优点：**省内存、训练快、不容易把原模型训傻**；而且同一个基座模型可以挂不同的便利贴（一个做客服、一个写 SQL），用完还能把便利贴“融进原书”（`fuse`），推理时零额外延迟。
* **QLoRA**：就是 **“把原书压缩成 4-bit 精简版 + 外挂高精度便利贴（LoRA）”**。在 `mlx-lm` 里，只要你加载的模型是 `-4bit` 量化版，自动就是 QLoRA，不需要改任何代码！

### 2. Base 模型 vs Instruct 模型怎么选？

* **Base（基座）模型**：只学过“文字接龙”，你问它“今天天气怎么样”，它可能会接着补全“明天天气怎么样？后天天气怎么样？”。
* **Instruct（指令/对话）模型**：官方已经用海量对话数据做过一轮 SFT，已经懂聊天、懂指令、懂 JSON。
* **小白铁律**：**99% 的业务场景直接选 `Instruct` 模型来微调**（比如 `Qwen2.5-3B-Instruct-4bit`），站在官方肩膀上只需几百条数据就能出效果；只有做极特殊领域（如古文续写、完全自定义词表/格式）才动 Base 模型。

### 3. 数据格式与 Chat Template（最容易翻车的地方）

对话微调最标准的格式是 **`messages` 结构的 JSONL**（每行是一条完整 JSON，**绝对不能换行拆开**）：

```json
{"messages": [{"role": "system", "content": "你是一个严格的技术助手。"}, {"role": "user", "content": "帮我提取订单号：我的单号是 ORD-9921"}, {"role": "assistant", "content": "{\"order_id\": \"ORD-9921\"}"}]}
```

训练时，`mlx-lm` 会自动读取模型自带的 **Chat Template**，把上面的 JSON 转成模型认识的特殊标签格式（例如 Qwen 的 `<|im_start|>user\n...<|im_end|>`）。

> **核心原则**：训练时用什么 `system` 提示词、什么输入格式，**推理时就必须一模一样地传给模型**，否则效果直接腰斩。

### 4. `mask_prompt`（提示词遮罩）：必须打开的开关

如果不开启 `mask_prompt`，模型训练时会同时计算「用户提问 + 助手回答」的误差——等于强迫模型去背“用户会怎么提问”，白白浪费容量！

开启 `mask_prompt: true` 后：

```text
[System 提示词]  ← 不算 Loss（忽略）
[User 提问]      ← 不算 Loss（忽略）
[Assistant 回答] ← 只对这里算 Loss（真正要学的部分！）
```

**结论**：做对话 / 问答 / 格式提取类微调，**一律打开 `mask_prompt: true`**。

### 5. 必须认识的 6 个超参数（附小白安全默认值）

不要被配置文件里几十个参数吓到，真正决定成败的就这 6 个：

| 参数名（`mlx-lm` YAML） | 白话含义 | 新手安全默认值 | 调大 / 调小的后果 |
| :--- | :--- | :--- | :--- |
| `learning_rate` | **学习率**：每次改参数的步子迈多大 | `1e-5` ~ `1e-4`（LoRA 常用 `5e-5`） | **太大**：Loss 乱跳甚至变 NaN，模型胡言乱语；**太小**：跑半天 Loss 纹丝不动 |
| `lora_parameters.rank` | **秩 $r$**：便利贴有多大（表达容量） | `8` 或 `16` | 任务简单（改风格/短 JSON）用 `8`；复杂推理/多任务用 `16` 或 `32`。太大容易死记硬背 |
| `lora_parameters.scale` | **缩放系数**：便利贴说话的分量有多重 | `20.0`（`mlx-lm` 默认值） | 一般保持默认 `16.0`–`20.0` 即可，不用乱改（注：`mlx-lm` 的 `scale` 直接作为乘数，等价于其他框架的 `alpha / r`） |
| `num_layers` | **挂载层数**：给模型最后几层贴便利贴 | `-1`（**全部层**） | `mlx-lm` 默认只挂最后 `16` 层；改成 `-1` 全层挂载效果通常明显更好，显存只多一点点 |
| `batch_size` | **批大小**：一次同时看几条样本 | `2` 或 `4` | 显存够就用 `4`；如果报 OOM（内存不足），改成 `1` 或 `2`，配合 `grad_accumulation_steps: 2` 补回来 |
| `iters` | **迭代步数**：总共更新多少次参数 | 约 `2~3 个 Epoch` | 换算公式：`1 Epoch ≈ 训练集条数 / batch_size`。例如 200 条数据、`batch_size=4`，1 Epoch = 50 步，训 `100~150` 步即可！**步数太多必过拟合** |

> **如何估算 `iters`（防过拟合黄金公式）**：
> $$\text{推荐 iters} \approx \frac{\text{训练样本数}}{\text{batch\_size} \times \text{grad\_accumulation\_steps}} \times (2 \sim 3)$$
> 小数据微调（几百条）千万别傻傻用默认的 `iters: 1000`，那是给上万条数据准备的！

### 6. 怎么看训练有没有跑好：Train Loss vs Val Loss

训练过程中终端会不断打印两个数字：
* **`Train loss`**：模型在**训练集（做过的练习题）**上的错误率。
* **`Val loss`**：模型在**验证集（没见过的模拟考）**上的错误率。

记住下面这张“看病表”：

| 现象 | 诊断结果 | 怎么处理 |
| :--- | :--- | :--- |
| Train loss 稳步下降，Val loss 也跟着稳步下降 | **健康收敛**（理想状态） | 继续训练，保存 Val loss 最低那版权重 |
| Train loss 掉得很低（如 0.1），但 Val loss **先降后升** | **过拟合了**（开始死记硬背训练集，考新题反而变差） | 立即停在拐点前（减小 `iters`）、增加数据多样性、或调小 `rank` / 加一点 `dropout: 0.05` |
| Train loss 居高不下，或者来回剧烈震荡甚至 `NaN` | **学习率太大**或数据里有脏格式 | 把 `learning_rate` 砍半再试（如 `1e-4` → `2e-5`）；检查 JSONL 是否有空回复 |
| Train loss 几乎不动（比如从 2.1 只降到 2.05） | **学习率太小**，或者步数太少 | 适当调大学习率（如 `1e-5` → `5e-5`），确认 `num_layers: -1` |

---

## 四、5 分钟配好 M4 Max 本地环境

打开终端，建一个干净的工作目录和虚拟环境（推荐使用 `uv` 或系统 `python3`）：

```bash
# 1. 创建实验目录
mkdir -p ~/mlx-finetune-lab && cd ~/mlx-finetune-lab

# 2. 创建并激活虚拟环境（Python 3.10+）
python3 -m venv .venv
source .venv/bin/activate

# 3. 安装 mlx-lm（注意带 [train] 才会装齐训练依赖）
pip install -U "mlx-lm[train]"
```

如果你在国内网络环境，下载 Hugging Face 模型慢，**强烈建议设置镜像环境变量**（可写进 `~/.zshrc`）：

```bash
export HF_ENDPOINT=https://hf-mirror.com
```

### 验证环境是否 OK（顺便把实战模型下好）

跑下面这条命令，会自动下载约 1.8GB 的 `Qwen2.5-3B-Instruct-4bit` 并做一次本地推理：

```bash
mlx_lm.generate \
  --model mlx-community/Qwen2.5-3B-Instruct-4bit \
  --prompt "用一句话介绍一下你自己。"
```

如果几秒钟内能流畅吐出中文回复，说明你的 M4 Max 环境 100% 就绪！

---

## 五、实战案例 1（15 分钟热身）：给 3B 模型换一套“说话风格”

### 案例目标
让原本客客气气、爱写长篇大论的 `Qwen2.5-3B-Instruct-4bit`，变成一个**固定三段式、毒舌但一针见血的“极简代码评审员”**：
* 固定输出结构：**【槽点】→【风险】→【改法】**
* 每条不超过 30 字，绝不说“您好”“这是一个很好的问题”之类的废话。

这个案例能让你在 **15 分钟内** 亲眼看到“微调前后判若两模”的强烈反差。

### 第 1 步：先测 Baseline（微调前长什么样）

```bash
mlx_lm.generate \
  --model mlx-community/Qwen2.5-3B-Instruct-4bit \
  --system-prompt "你是极简代码评审员，请评审用户的代码片段。" \
  --prompt "except Exception: pass"
```

你会发现原模型虽然能指出问题，但输出通常是长长一段 Markdown 解释，且每次格式都不一样。

### 第 2 步：一键生成训练/验证/测试数据集

在 `~/mlx-finetune-lab` 下新建 `case1_make_data.py`（这里准备了 30 条高质量风格样本并自动扩充划分，实际生产建议准备 200+ 条，热身阶段足够看到极明显效果）：

```python
import json
import os
import random

os.makedirs("case1_data", exist_ok=True)

SYSTEM_PROMPT = "你是极简代码评审员，请评审用户的代码片段。"

samples = [
    ("except Exception: pass",
     "【槽点】裸吞所有异常，等于蒙眼开车。\n【风险】线上报错直接失踪，排障靠猜。\n【改法】捕获具体异常并打日志，或直接上抛。"),
    ("SELECT * FROM orders;",
     "【槽点】全表 SELECT *，嫌数据库太闲？\n【风险】拖慢 IO，表加字段还会炸反序列化。\n【改法】明确列出需要的列名并加 WHERE/LIMIT。"),
    ("if flag == True:",
     "【槽点】布尔值还跟 True 比，脱裤子放屁。\n【风险】代码啰嗦，暴露初级习惯。\n【改法】直接写成 if flag:。"),
    ("password = \"admin123456\"",
     "【槽点】明文密码直接硬编码进源码。\n【风险】代码一提交，全公司和黑客共享权限。\n【改法】移到环境变量或密钥管理服务。"),
    ("for i in range(len(items)): print(items[i])",
     "【槽点】用 C 语言思维硬写 Python。\n【风险】索引越界隐患大，可读性差。\n【改法】改成 for item in items: print(item)。"),
    ("def add_item(x, arr=[]): arr.append(x); return arr",
     "【槽点】默认参数用可变列表，经典巨坑。\n【风险】多次调用共享同一列表，数据串味。\n【改法】默认用 None，函数内再初始化 arr = []。"),
    ("time.sleep(5) # 等待接口返回",
     "【槽点】靠死等 5 秒赌接口成功，玄学编程。\n【风险】慢时必崩，快时白等，拖垮吞吐。\n【改法】改为带超时的异步等待或状态轮询。"),
    ("query = f\"SELECT * FROM users WHERE name = '{user_input}'\"",
     "【槽点】字符串硬拼 SQL，邀请别人来注入。\n【风险】一条输入就能删库或拖全表数据。\n【改法】改用参数化查询（占位符传参）。"),
    ("try:\n    do_a()\n    do_b()\n    do_c()\nexcept Exception as e:\n    return None",
     "【槽点】超大 try 块全包，出事不知道哪行炸的。\n【风险】静默返回 None，上游直接空指针连环崩。\n【改法】缩小 try 范围，按错误类型分别处理。"),
    ("if status == 1 or status == 2 or status == 3 or status == 4:",
     "【槽点】一连串 or 堆成火车，眼睛受罪。\n【风险】改状态码容易漏改，维护成本高。\n【改法】写成 if status in {1, 2, 3, 4}: 并用枚举。"),
    ("os.system(f'rm -rf {path}')",
     "【槽点】直接拼 Shell 删目录，胆子真肥。\n【风险】path 为空或含特殊字符直接清盘。\n【改法】校验白名单路径后用 shutil.rmtree。"),
    ("data = json.loads(resp.text)",
     "【槽点】不查 HTTP 状态码就硬解 JSON。\n【风险】接口返回 502 HTML 时直接抛解码崩溃。\n【改法】先调 resp.raise_for_status() 再 resp.json()。"),
    ("global counter\ncounter += 1",
     "【槽点】到处写全局变量，状态乱成一锅粥。\n【风险】多线程并发写会丢计数，单测难隔离。\n【改法】封装进类属性并加锁，或通过参数传递。"),
    ("while True:\n    check_queue()",
     "【槽点】死循环空转不歇气，CPU 直接拉满。\n【风险】单核飙到 100%，拖慢同机其他服务。\n【改法】改用阻塞队列 get() 或加短间隔退避。"),
    ("a = 10; b = 20; c = a * b + 7",
     "【槽点】单字母变量配魔术数字，三天后你都不认识。\n【风险】改业务规则时没人敢动这行代码。\n【改法】换成有意义的变量名并把 7 抽成命名常量。"),
    ("list_str = ''\nfor s in huge_list:\n    list_str += s",
     "【槽点】循环里用 += 拼字符串，内存拷贝地狱。\n【风险】大数据量下时间复杂度退化成 O(n²)。\n【改法】改成 ''.join(huge_list)。"),
    ("requests.get(url)",
     "【槽点】发网络请求不设 timeout，准备等到天荒地老？\n【风险】对端卡死会永久占满工作线程导致雪崩。\n【改法】务必显式传 timeout=(3, 10)。"),
    ("if len(users) > 0:",
     "【槽点】判断非空还要数长度，多此一举。\n【风险】无致命 bug，但违背 Pythonic 规范。\n【改法】直接写成 if users:。"),
    ("eval(user_expr)",
     "【槽点】直接对用户输入调 eval，等于把服务器送人。\n【风险】任意代码执行高危漏洞（RCE）。\n【改法】用 ast.literal_eval 或白名单解析器。"),
    ("f = open('a.txt', 'r'); text = f.read()",
     "【槽点】只开文件不关，等句柄漏光吗？\n【风险】高并发下触发 Too many open files 崩溃。\n【改法】改用 with open('a.txt', 'r') as f:。"),
    ("print('debug:', user_token)",
     "【槽点】拿 print 调试还把敏感 Token 打出来了。\n【风险】日志泄露凭证，且无法按级别开关。\n【改法】删掉或换 logging.debug 并脱敏字段。"),
    ("if x != None:",
     "【槽点】判断 None 用 !=，遇到重载对象会翻车。\n【风险】自定义 __eq__ 可能导致判断结果出错。\n【改法】统一用 if x is not None:。"),
    ("assert user.is_admin, '无权限'",
     "【槽点】拿 assert 做线上权限校验，太危险。\n【风险】Python 加 -O 优化启动时 assert 会被全部删掉。\n【改法】用 if not user.is_admin: raise PermissionError。"),
    ("import *",
     "【槽点】通配符全量导入，命名空间污染大户。\n【风险】同名函数悄悄覆盖，IDE 和人都找不到来源。\n【改法】明确导入需要的符号或模块名。"),
    ("return True if score >= 60 else False",
     "【槽点】把布尔表达式再套一层三元返回，画蛇添足。\n【风险】阅读噪音大，显冗余。\n【改法】直接写成 return score >= 60。"),
    ("df.iterrows()",
     "【槽点】对 Pandas DataFrame 逐行遍历，慢出天际。\n【风险】百万行数据跑几分钟，完全丧失向量化优势。\n【改法】改用向量化列运算或 numpy 批量计算。"),
    ("cache = {}",
     "【槽点】无上限字典当缓存，纯纯内存泄漏制造机。\n【风险】服务跑几天直接 OOM 被系统杀掉。\n【改法】换 functools.lru_cache 或带 TTL 的缓存库。"),
    ("subprocess.run(cmd, shell=True)",
     "【槽点】开 shell=True 跑外部命令，注入风险极高。\n【风险】命令参数含分号/反引号会执行恶意指令。\n【改法】传参数列表并设 shell=False。"),
    ("float_sum = 0.1 + 0.2 # 金额计算",
     "【槽点】用浮点数算钱，财务要找你拼命了。\n【风险】精度丢失导致对账永远差一分钱。\n【改法】金额一律用 Decimal 或以“分”为单位的整数。"),
    ("class Utils:\n    # 3000行什么都往里塞",
     "【槽点】万能垃圾桶类，职责边界彻底失控。\n【风险】改一个小工具牵动全项目，无法复用与测试。\n【改法】按业务领域拆分成高内聚的小模块。"),
]

# 简单打乱后划分：22 条训练、4 条验证、4 条测试
# （注：真实项目建议 200+ 条且不做重复拷贝；热身演示直接用这 22 条跑多几个 epoch 即可）
random.seed(42)
random.shuffle(samples)

def to_record(user_text, assistant_text):
    return {
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_text},
            {"role": "assistant", "content": assistant_text},
        ]
    }

splits = {
    "train.jsonl": samples[:22],
    "valid.jsonl": samples[22:26],
    "test.jsonl": samples[26:],
}

for fname, items in splits.items():
    path = os.path.join("case1_data", fname)
    with open(path, "w", encoding="utf-8") as f:
        for u, a in items:
            f.write(json.dumps(to_record(u, a), ensure_ascii=False) + "\n")
    print(f"已生成 {path} ({len(items)} 条)")
```

运行它生成数据：

```bash
python case1_make_data.py
```

### 第 3 步：写配置文件并开始训练

新建 `case1_config.yaml`：

```yaml
model: "mlx-community/Qwen2.5-3B-Instruct-4bit"
train: true
fine_tune_type: lora
data: "./case1_data"

# 关键开关：只学助手回复，不学用户提问
mask_prompt: true

# -1 表示给所有层都挂 LoRA（比默认 16 层效果稳得多）
num_layers: -1

# 22 条数据 / batch_size 2 = 11 步/轮，训 30 步约 2.7 轮（降低 lr/scale 并增大 dropout 防止小样本过拟合与复读）
batch_size: 2
iters: 30
learning_rate: 5e-5

steps_per_report: 5
steps_per_eval: 10
val_batches: -1
save_every: 30

adapter_path: "./case1_adapters"
max_seq_length: 512

lora_parameters:
  rank: 4
  scale: 10.0
  dropout: 0.1
```

开始训练（在 M4 Max 上全程大概只需要 **30 秒～1 分钟**）：

```bash
mlx_lm.lora -c case1_config.yaml
```

观察终端输出：你会看到 `Train loss` 从约 `3.8` 一路降到 `0.45` 左右，`Val loss` 从 `5.6` 降至 `2.1`–`3.0` 左右。

### 第 4 步：挂载 Adapter 验收对比（用一条模型**从未见过**的新代码！）

```bash
mlx_lm.generate \
  --model mlx-community/Qwen2.5-3B-Instruct-4bit \
  --adapter-path ./case1_adapters \
  --system-prompt "你是极简代码评审员，请评审用户的代码片段。" \
  --prompt "def get_user(id): return db.execute('SELECT * FROM user WHERE id=' + str(id))"
```

现在再看输出——它应该会立刻乖乖按照 `【槽点】→【风险】→【改法】` 的短平快风格回复，没有任何多余客套！

### 第 5 步：把“便利贴”融进模型并启动本地 API（可选）

如果效果满意，你可以把 LoRA 权重永久合并成一个独立模型，直接当普通模型用：

```bash
# 1. 合并基座模型 + Adapter 到新目录
mlx_lm.fuse \
  --model mlx-community/Qwen2.5-3B-Instruct-4bit \
  --adapter-path ./case1_adapters \
  --save-path ./case1_fused_model

# 2. 直接启动 OpenAI 兼容 API 服务（默认端口 8080）
mlx_lm.server --model ./case1_fused_model --port 8080
```

恭喜！你已经走完了微调的完整第一圈：**造数据 → 训练 → 推理对比 → 合并部署**。

---

## 六、实战案例 2（真实业务级）：中文工单转严格 JSON + 自动评测闭环

案例 1 是靠“肉眼看感觉”；真正做工程微调，必须有**量化指标和自动评测脚本**。

### 业务场景
假设你是电商/SaaS 团队，每天有大量用户的中文口语化反馈（抱怨、催单、退款、报 Bug），你要把每条反馈实时解析成**严格符合 Schema 的纯 JSON** 写进数据库，要求：
1. **不能有任何前后废话**（不要输出 `好的，以下是提取结果：```json ...` 这种导致 `json.loads()` 报错的东西）。
2. 字段必须齐全，枚举值不能乱编。
3. 本地用 **3B/7B 小模型**跑出接近大模型的准确率，毫秒级响应、零 API 费用。

### 目标 JSON Schema

```json
{
  "category": "物流 | 退款 | 质量 | 账号 | 咨询",
  "urgency": "低 | 中 | 高",
  "order_id": "提取到的订单号，没有则为 null",
  "need_human": true
}
```

### 第 1 步：生成 240 条带噪声的中文工单数据集（train 180 / valid 30 / test 30）

新建 `case2_make_data.py`（用组合模板模拟真实口语变体，保证 `test.jsonl` 和 `train.jsonl` 句子不重合）：

```python
import json
import os
import random

os.makedirs("case2_data", exist_ok=True)
random.seed(2026)

SYSTEM_PROMPT = (
    "你是工单结构化解析器。将用户输入解析为严格 JSON，禁止输出 Markdown 代码块或任何解释文字。"
    "字段：category(物流/退款/质量/账号/咨询), urgency(低/中/高), order_id(字符串或null), need_human(布尔值)。"
)

# 构造各维度表达池，生成丰富组合
templates = [
    # (分类, 紧急度, 是否需要人工, 句子模板列表)
    ("物流", "高", True, [
        "急死我了！{ord_txt}显示已经签收但我根本没收到货，今天就要用，马上帮我查！",
        "{ord_txt}物流卡在广州转运中心整整5天不动了，再不到货我要投诉了。",
        "快递员没打电话直接把{ord_txt}扔门口丢了，快找人处理！",
    ]),
    ("物流", "中", False, [
        "麻烦帮忙看下{ord_txt}大概什么时候能送到？",
        "{ord_txt}昨天发货的，现在怎么查不到物流单号啊。",
        "想改一下{ord_txt}的收货地址，还没派送可以改吗？",
    ]),
    ("退款", "高", True, [
        "{ord_txt}重复扣了我两次钱！立刻给我把多扣的退回来！",
        "已经退货一周了{ord_txt}退款还没到账，赶紧转人工处理。",
        "买错了刚取消{ord_txt}，钱怎么没原路退回？急用钱！",
    ]),
    ("退款", "中", False, [
        "不想要了，{ord_txt}怎么申请仅退款？",
        "请问{ord_txt}七天无理由退货运费谁出呀？",
        "刚提交了{ord_txt}的退货申请，多久审核通过？",
    ]),
    ("质量", "高", True, [
        "{ord_txt}收到的机器一插电就冒烟，太危险了，必须给个说法！",
        "刚拆开{ord_txt}屏幕就是碎的，包装都烂了，立刻安排赔付。",
        "{ord_txt}买的食物已经发霉变质，吃坏肚子你们负责吗？",
    ]),
    ("质量", "中", True, [
        "{ord_txt}衣服拉链有点卡顿，能帮我换一件新的吗？",
        "收到的{ord_txt}少发了一个配件，麻烦补发一下。",
        "{ord_txt}耳机左耳声音明显比右耳小，是不是次品？",
    ]),
    ("账号", "高", True, [
        "我账号好像被盗了！{ord_txt}不是我本人下的单，快帮我冻结！",
        "登录一直提示密码错误，绑定的手机号也收不到验证码，急死人了。",
        "账号突然被无缘无故封禁，里面还有余额，马上解封！",
    ]),
    ("账号", "低", False, [
        "请问怎么修改账号绑定的邮箱地址？",
        "我想把实名认证信息更新一下，入口在哪里？",
        "怎么注销旧账号重新注册一个？",
    ]),
    ("咨询", "低", False, [
        "这款商品支持开发票吗？能开增值税专票不？",
        "请问你们平时几点发货，周末发不发顺丰？",
        "买两件有满减优惠吗，保修期是几年？",
        "这个型号兼容 Mac Studio M4 吗？",
    ]),
]

prefixes = ["", "你好，", "客服在吗？", "请问一下，", "喂，", "麻烦看下："]
suffixes = ["", " 谢谢", "！", "，在线等", "，麻烦尽快回复", "。"]

records = []
seen_texts = set()

while len(records) < 240:
    cat, urg, human, tmpls = random.choice(templates)
    tmpl = random.choice(tmpls)
    has_order = "{ord_txt}" in tmpl and random.random() < 0.78
    if has_order:
        oid = f"ORD-{random.randint(100000, 999999)}"
        ord_txt = random.choice([f"订单 {oid}", f"单号{oid}", f"订单号是{oid}的那个"])
    else:
        oid = None
        ord_txt = random.choice(["这单", "我刚买的这个", "我的订单"])

    user_msg = random.choice(prefixes) + tmpl.format(ord_txt=ord_txt) + random.choice(suffixes)
    if user_msg in seen_texts:
        continue
    seen_texts.add(user_msg)

    target = {
        "category": cat,
        "urgency": urg,
        "order_id": oid,
        "need_human": human,
    }
    records.append({
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_msg},
            {"role": "assistant", "content": json.dumps(target, ensure_ascii=False)},
        ]
    })

random.shuffle(records)
splits = {
    "train.jsonl": records[:180],
    "valid.jsonl": records[180:210],
    "test.jsonl": records[210:],
}

for fname, items in splits.items():
    path = os.path.join("case2_data", fname)
    with open(path, "w", encoding="utf-8") as f:
        for r in items:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    print(f"已生成 {path} ({len(items)} 条)")
```

> **真实工作中的造数据秘诀（蒸馏套路）**：
> 真实业务里不需要纯靠规则拼模板——最常用的做法是把**真实的历史用户工单**喂给强模型（如前沿大模型 API），让强模型帮你标出 JSON，再用 Python 脚本过滤掉不合法的 JSON，人工抽检 50 条确认无误，直接拿这批数据去微调你的本地 3B/7B 小模型。

运行生成数据：

```bash
python case2_make_data.py
```

### 第 2 步：先写自动评测脚本 `case2_eval.py`（先有尺子，再训练！）

新建 `case2_eval.py`，它会直接调用 `mlx_lm` 对 30 条 `test.jsonl` 逐条推理，并打出 4 个硬指标：**纯 JSON 合法率、分类准确率、紧急度准确率、全字段完全一致率**。

```python
import argparse
import json
from mlx_lm import load, generate
from mlx_lm.sample_utils import make_sampler

parser = argparse.ArgumentParser()
parser.add_argument("--model", default="mlx-community/Qwen2.5-3B-Instruct-4bit")
parser.add_argument("--adapter-path", default=None)
parser.add_argument("--test-file", default="./case2_data/test.jsonl")
args = parser.parse_args()

model, tokenizer = load(args.model, adapter_path=args.adapter_path)
# temperature=0 保证评测确定性、可复现
sampler = make_sampler(temp=0.0)

with open(args.test_file, "r", encoding="utf-8") as f:
    rows = [json.loads(line) for line in f]

total = len(rows)
valid_json = 0
exact_match = 0
cat_ok = 0
urg_ok = 0
oid_ok = 0
bad_cases = []

for idx, row in enumerate(rows):
    msgs = row["messages"][:2]  # system + user
    gold = json.loads(row["messages"][2]["content"])

    prompt = tokenizer.apply_chat_template(
        msgs, tokenize=False, add_generation_prompt=True
    )
    out = generate(model, tokenizer, prompt=prompt, max_tokens=128, sampler=sampler, verbose=False).strip()

    try:
        pred = json.loads(out)
        valid_json += 1
    except Exception:
        bad_cases.append((idx, msgs[1]["content"], gold, out))
        continue

    c = pred.get("category") == gold["category"]
    u = pred.get("urgency") == gold["urgency"]
    o = pred.get("order_id") == gold["order_id"]
    h = pred.get("need_human") == gold["need_human"]

    cat_ok += int(c)
    urg_ok += int(u)
    oid_ok += int(o)
    if c and u and o and h:
        exact_match += 1
    else:
        bad_cases.append((idx, msgs[1]["content"], gold, pred))

print(f"\n===== 评测结果 ({args.adapter_path or '未微调 Baseline'}) =====")
print(f"样本总数      : {total}")
print(f"纯 JSON 合法率 : {valid_json}/{total} ({valid_json/total:.1%})")
print(f"分类准确率    : {cat_ok}/{total} ({cat_ok/total:.1%})")
print(f"紧急度准确率  : {urg_ok}/{total} ({urg_ok/total:.1%})")
print(f"订单号准确率  : {oid_ok}/{total} ({oid_ok/total:.1%})")
print(f"全字段完全一致 : {exact_match}/{total} ({exact_match/total:.1%})")

if bad_cases:
    print("\n--- 前 3 条错题示例 ---")
    for idx, q, g, p in bad_cases[:3]:
        print(f"[{idx}] 输入: {q}")
        print(f"    标准: {g}")
        print(f"    预测: {p}")
```

先跑一遍 **Baseline（未微调原模型）**，记下你的起始分数：

```bash
python case2_eval.py
```

你通常会看到原模型要么在 `urgency`/`need_human` 判定标准上和业务不一致，要么偶尔吐出 ```` ```json ```` 包裹导致直接解析失败，全字段完全一致率通常只有 30%–65%。

### 第 3 步：配置并开始微调

新建 `case2_config.yaml`：

```yaml
model: "mlx-community/Qwen2.5-3B-Instruct-4bit"
train: true
fine_tune_type: lora
data: "./case2_data"

mask_prompt: true
num_layers: -1

# 180 条 / batch_size 4 = 45 步/轮，训 45 步 = 1 轮（配合温和 lr/scale 学会工单 JSON 同时保留通用对话能力）
batch_size: 4
iters: 45
learning_rate: 2e-5

steps_per_report: 15
steps_per_eval: 15
val_batches: -1
save_every: 45

adapter_path: "./case2_adapters"
max_seq_length: 512

lora_parameters:
  rank: 8
  scale: 10.0
  dropout: 0.1
```

开始训练（M4 Max 上大约 1–2 分钟）：

```bash
mlx_lm.lora -c case2_config.yaml
```

### 第 4 步：复测涨点 + 防退化检查

用同一把尺子测微调后的模型：

```bash
python case2_eval.py --adapter-path ./case2_adapters
```

对比 Baseline，你应该能看到纯 JSON 合法率飙到接近 **100%**，全字段完全一致率大幅跃升（通常 **90%–100%**）。

**千万别忘了做“防退化体检”**——问微调后的模型一个完全无关的日常问题，确认它没有变傻：

```bash
mlx_lm.generate \
  --model mlx-community/Qwen2.5-3B-Instruct-4bit \
  --adapter-path ./case2_adapters \
  --prompt "番茄炒蛋先炒蛋还是先炒番茄？用两句话回答。"
```

如果它还能正常流利回答做菜问题（没有硬给你吐一个工单 JSON），说明这次 LoRA 微调**既学会了新技能，又保留了通用智商**！

### 第 5 步（强烈建议做一次）：亲手做两个对比实验

当你跑通上面流程后，改两个配置再跑一遍，你对微调的理解会直接上一个台阶：

1. **实验 A（感受过拟合）**：把 `iters` 从 `45` 改成 `300`（或 `600`），观察终端里 `Val loss` 是怎么先降后升的，以及防退化体检时模型是否开始说胡话。
2. **实验 B（感受模型尺寸差异）**：把 `model` 换成 `mlx-community/Qwen2.5-7B-Instruct-4bit`，看看 7B 模型在你的 M4 Max 上的内存占用、训练速度和评测分数提升。

---

## 七、进阶一步：SFT 之后，DPO 和 GRPO 是干嘛的？

当你把 SFT 玩顺了，可能会遇到两个 SFT 搞不定的痛点——这时才需要升级：

### 1. DPO（直接偏好优化）：专门“治坏毛病”
* **适用痛点**：SFT 之后模型 85% 时候都对，但偶尔还是喜欢废话、拒答、或者偏向某种你不喜欢的写法。
* **怎么做**：数据不再是单条标准答案，而是成对的 **`(问题, 好回答 chosen, 坏回答 rejected)`**。
* **最省事的造数据法**：拿你 SFT 后的模型对同一个问题采样 4 次，挑出对的那条当 `chosen`，错的那条当 `rejected`——等于拿着模型自己犯的错给它“订正错题本”。

### 2. GRPO / RLVR（强化学习微调）：专门“练复杂推理”
* **适用痛点**：写代码、做数学题、复杂 SQL 等任务，**很难提前写死唯一标准解题过程**，但很容易写程序判断最终答案对不对（比如跑一下单元测试、执行一下 SQL、校验一下 JSON Schema）。
* **怎么做**：不用人工标标准答案，让模型对同一道题生成一组答案（比如 8 个），用代码给这 8 个答案打分（对 = 1 分，错 = 0 分），然后奖励比组内平均分高的思路、惩罚低的思路。

### 决策口诀（什么时候该用哪个？）

```mermaid
flowchart TD
    Q1["模型能不能稳定按要求完成任务？"] -->|不能，基础格式/领域没学会| A1["留在 SFT\n优先补高质量数据 + 清洗脏数据"]
    Q1 -->|基本会了，但老犯特定坏毛病| A2["上 DPO\n构造 好答案 vs 坏答案 纠偏"]
    Q1 -->|"任务很难且有自动校验器（单测/数学/SQL）"| A3["上 GRPO / RLVR\n用确定性 Reward 刷题提升推理"]
```

---

## 八、小白踩坑速查表（报错/没效果先查这里）

| 症状 / 报错 | 常见原因 | 一招解决 |
| :--- | :--- | :--- |
| 下载模型卡住或超时 | 直连 Hugging Face 慢 | 终端先执行 `export HF_ENDPOINT=https://hf-mirror.com` |
| 训练效果极差，输出完全不对劲 | 1) 推理时的 `system_prompt` 和训练时不一致；2) 没开 `mask_prompt: true` | 核对训练/推理的 system prompt 一字不差；YAML 加上 `mask_prompt: true` |
| 模型开始疯狂复读同一句话 | **过拟合**或 `learning_rate` 太大 | 把 `iters` 减半，或把 `learning_rate` 降到 `2e-5` |
| 问日常问题也硬吐 JSON（训傻了） | 训练步数太多，且 100% 都是单一格式数据 | 减小 `iters`，或在训练集里混入 **10% 的普通高质量中文问答数据**保底 |
| `ValueError: Must provide at least one of --train or --test` | YAML 里漏写了 `train: true` | 在 YAML 加上 `train: true`，或命令行补 `--train` |
| 内存爆了（OOM / 系统卡顿） | 样本太长或 `batch_size` 太大 | 调小 `batch_size: 1`、调小 `max_seq_length`、打开 `grad_checkpoint: true` |
| Train loss 掉到 0.05，测试集一塌糊涂 | 样本太少/太单一，模型纯背题 | 检查是否数据重复，扩充多样化表达（至少 200+ 条），盯紧 `Val loss` 早停 |
| 训练中途报错 `json.decoder.JSONDecodeError` | JSONL 文件里某一行多打了换行符，或末尾有空行 | 用 Python 脚本逐行 `json.loads()` 预检一遍数据文件 |

---

## 九、跑完之后想深入看什么？

等你把上面两个实战案例亲手跑通之后，再看下面 4 份精选材料，每一句都会有“原来如此”的感觉：

1. **调参速查（最直白）**：Unsloth [LoRA Hyperparameters Guide](https://docs.unsloth.ai/get-started/fine-tuning-guide/lora-hyperparameters-guide)（英文，配合浏览器翻译半小时看完）。
2. **LoRA 避坑经验**：Sebastian Raschka — [Practical Tips for Finetuning LLMs Using LoRA](https://magazine.sebastianraschka.com/p/practical-tips-for-finetuning-llms)（实测总结哪些超参真管用）。
3. **1 小时串通 SFT → DPO → RL**：DeepLearning.AI 免费短课 [Post-training of LLMs](https://www.deeplearning.ai/short-courses/post-training-of-llms)（网页直接跑 Notebook）。
4. **Apple Silicon 官方手册**：[mlx-lm LORA.md](https://github.com/ml-explore/mlx-lm/blob/main/mlx_lm/LORA.md)（查最新命令行参数与高级配置）。
