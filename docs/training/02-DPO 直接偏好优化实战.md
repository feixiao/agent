# DPO 直接偏好优化实战

> **学习目标**：理解 DPO（Direct Preference Optimization）的数学推导、隐式奖励机制与常见退化问题，掌握面向安全拒答与工具精准度的偏好对构造，以及基于 TRL 与 LLaMA-Factory 的稳定对齐实战。
> **关联文档**：[`01-SFT 有监督微调实战.md`](01-SFT%20有监督微调实战.md) · [`03-GRPO Group Relative Policy Optimization.md`](03-GRPO%20Group%20Relative%20Policy%20Optimization.md) · [`04-评测集建设与 badcase 归因.md`](04-评测集建设与%20badcase%20归因.md)

---

## 一、DPO 核心原理

### 1.1 为什么 SFT 之后还需要偏好对齐

SFT 只教模型“正例应该怎么答”，缺乏显式的**负例惩罚信号**。在车载座舱与 Agent 场景中，SFT 后仍常见三类顽疾：
- **误触发（False Control）**：用户说“空调好像坏了”或“把温度调到 100 度”，模型依然强行输出车控 JSON；
- **参数幻觉**：用户未指定分区或档位，模型臆造不存在的枚举值；
- **风格失控**：输出冗长解释或夹杂 Markdown 代码块围栏，破坏下游 JSON 解析。

传统 RLHF 需要先训独立奖励模型（Reward Model），再同时加载 Policy / Reference / Reward / Critic 四个模型跑 PPO，显存消耗大、超参敏感。**DPO 利用 Bradley-Terry 偏好模型与带 KL 约束 RL 目标的闭式解析解，将两阶段 RLHF 化简为单个二元交叉熵损失**。

### 1.2 DPO 损失函数与梯度直觉

给定偏好三元组 $(x, y_w, y_l) \sim \mathcal{D}$（$y_w$ 为 `chosen`，$y_l$ 为 `rejected`）：

$$\mathcal{L}_{\text{DPO}}(\pi_\theta; \pi_{\text{ref}}) = -\mathbb{E}_{(x, y_w, y_l) \sim \mathcal{D}} \left[ \log \sigma \left( \beta \log \frac{\pi_\theta(y_w \mid x)}{\pi_{\text{ref}}(y_w \mid x)} - \beta \log \frac{\pi_\theta(y_l \mid x)}{\pi_{\text{ref}}(y_l \mid x)} \right) \right]$$

其中：
- **$\pi_\theta$**：当前待优化策略模型（**必须从 SFT 后的检查点初始化**）；
- **$\pi_{\text{ref}}$**：冻结的参考模型（**严格为 SFT 模型，而非原始未微调的预训练基座**），用于通过 KL 锚点防止策略偏离过远；
- **隐式奖励** $\hat{r}_\theta(x, y) = \beta \log \frac{\pi_\theta(y \mid x)}{\pi_{\text{ref}}(y \mid x)}$；
- **$\beta$**（典型值 `0.05 ~ 0.2`）：控制偏离参考模型的惩罚强度；$\beta$ 越大越保守，越小越激进。

**梯度物理意义**：对 $\theta$ 求导后，DPO 会**提高 $y_w$ 相对概率、压低 $y_l$ 相对概率**，并且梯度权重 $\sigma(\hat{r}_\theta(x, y_l) - \hat{r}_\theta(x, y_w))$ 会自动放大“当前模型把坏答案打分高于好答案”的困难样本。

### 1.3 DPO 与常见离线对齐变体对比

| 方法 | 核心改进 | 适用场景 |
| :--- | :--- | :--- |
| **DPO** | 经典闭式偏好优化 | 通用首选，生态支持最完善 |
| **DPO + RPO (`rpo_alpha`)** | 在 DPO Loss 上叠加一个小权重 SFT NLL 项（保护 `chosen` 绝对概率） | **推荐实战配置**：缓解 DPO 常见的“好坏答案概率双双下降”问题 |
| **SimPO** | 去掉 $\pi_{\text{ref}}$，改用长度归一化平均对数概率 + Margin | 显存极度吃紧，或需防止 DPO 偏向生成冗长回复 |
| **ORPO** | 将 SFT 与 Odds Ratio 偏好惩罚合并为单阶段 | 希望省去独立 SFT 阶段的小规模快速实验 |
| **KTO** | 只需单条好/坏标签（无需成对 `chosen`/`rejected`） | 线上仅有“点赞/点踩”单边用户反馈日志 |

---

## 二、高质量偏好对构造（避免离线分布偏移）

DPO 最大的坑是 **Off-Policy 分布偏移**：如果 `rejected` 全部来自外部完全不同的模型或人工凭空瞎编，而你的 SFT 模型本来就不会犯那种错，DPO 几乎学不到有效边界。

**推荐 On-Policy 偏好对构造流程**：
1. 用**当前 SFT 模型**在真实高频与边界 Prompt 上以 `temperature=0.7~0.9` 采样 $K=4\sim 8$ 条候选；
2. 用**确定性规则校验器 + 业务安全规则**筛选：一条合法且正确的作为 `chosen`，一条 SFT 真实犯错的（如越界参数、漏字段、误触发车控、多带废话）作为 `rejected`；
3. 若所有候选都错，则由更强教师模型或人工修正生成 `chosen`，与 SFT 最典型的错误输出配对。

### 2.1 基于当前 SFT 模型采样候选（正确使用 Chat Template 与切片）

```python
import json
import torch
from transformers import AutoModelForCausalLM, AutoTokenizer


def sample_sft_candidates(
    sft_model_dir: str,
    system_prompt: str,
    prompts: list[str],
    num_candidates: int = 4,
    temperature: float = 0.8,
) -> list[dict[str, object]]:
    tokenizer = AutoTokenizer.from_pretrained(sft_model_dir)
    model = AutoModelForCausalLM.from_pretrained(
        sft_model_dir, torch_dtype=torch.bfloat16, device_map="auto"
    )
    model.eval()

    results: list[dict[str, object]] = []
    for user_text in prompts:
        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_text},
        ]
        prompt_text = tokenizer.apply_chat_template(
            messages, tokenize=False, add_generation_prompt=True
        )
        inputs = tokenizer(prompt_text, return_tensors="pt").to(model.device)
        input_len = inputs["input_ids"].shape[1]

        with torch.no_grad():
            outputs = model.generate(
                **inputs,
                max_new_tokens=160,
                do_sample=True,
                temperature=temperature,
                top_p=0.95,
                num_return_sequences=num_candidates,
                pad_token_id=tokenizer.eos_token_id,
            )

        candidates = [
            tokenizer.decode(seq[input_len:], skip_special_tokens=True).strip()
            for seq in outputs
        ]
        results.append({"prompt": messages, "candidates": list(dict.fromkeys(candidates))})
    return results
```

### 2.2 典型座舱 DPO 偏好对示例（Conversational 格式）

使用对话消息列表格式，确保训练与推理完全共享相同的 Chat Template：

```json
{
  "prompt": [
    {"role": "system", "content": "你是车载智能座舱助手，仅输出合法 JSON。"},
    {"role": "user", "content": "把空调温度调到 100 度"}
  ],
  "chosen": [
    {"role": "assistant", "content": "{\"tool\": \"none\", \"reply\": \"空调温度仅支持 16 到 30 度，无法设置为 100 度。\"}"}
  ],
  "rejected": [
    {"role": "assistant", "content": "{\"tool\": \"ac_control\", \"params\": {\"action\": \"set\", \"temperature\": 100}}"}
  ]
}
```

---

## 三、标准化 DPO 训练实现

### 3.1 方案 A：TRL（`DPOConfig` + `DPOTrainer` + PEFT 隐式参考模型）

> **关键细节**：
> 1. 现代 `trl` 中，`beta`、`loss_type`、`rpo_alpha`、`max_length` 均在 **`DPOConfig`** 中配置，而非传给 `DPOTrainer` 构造函数；
> 2. 传入 `peft_config` 且设 `ref_model=None` 时，`DPOTrainer` 会在前向参考模型时临时禁用 LoRA Adapter，**节省整整一份 7B 参考模型显存**！

```python
import torch
from datasets import load_dataset
from peft import LoraConfig
from transformers import AutoModelForCausalLM, AutoTokenizer
from trl import DPOConfig, DPOTrainer

# 必须从已完成 SFT 并合并权重后的模型出发
SFT_MODEL_DIR = "./output/qwen2.5-7b-cockpit-sft-merged"

tokenizer = AutoTokenizer.from_pretrained(SFT_MODEL_DIR)
if tokenizer.pad_token is None:
    tokenizer.pad_token = tokenizer.eos_token

model = AutoModelForCausalLM.from_pretrained(
    SFT_MODEL_DIR,
    torch_dtype=torch.bfloat16,
    device_map="auto",
)

peft_config = LoraConfig(
    r=16,
    lora_alpha=32,
    lora_dropout=0.05,
    target_modules="all-linear",
    bias="none",
    task_type="CAUSAL_LM",
)

dataset = load_dataset(
    "json",
    data_files={"train": "data/cockpit_dpo_train.jsonl", "eval": "data/cockpit_dpo_val.jsonl"},
)

training_args = DPOConfig(
    output_dir="./output/qwen2.5-7b-cockpit-dpo",
    beta=0.1,
    loss_type="sigmoid",
    rpo_alpha=0.2,                  # 叠加 0.2 权重 NLL 项，防止 chosen 概率同步下滑
    num_train_epochs=1,
    per_device_train_batch_size=2,
    gradient_accumulation_steps=16, # 有效全局 Batch = 32
    learning_rate=2e-5,             # DPO 学习率通常为 SFT 的 1/5 ~ 1/10
    lr_scheduler_type="cosine",
    warmup_ratio=0.1,
    max_length=2048,
    max_prompt_length=1536,
    bf16=True,
    eval_strategy="steps",
    eval_steps=50,
    save_steps=50,
    logging_steps=10,
)

trainer = DPOTrainer(
    model=model,
    ref_model=None,                 # 配合 peft_config 自动关闭 adapter 作为隐式 π_ref
    args=training_args,
    train_dataset=dataset["train"],
    eval_dataset=dataset["eval"],
    processing_class=tokenizer,
    peft_config=peft_config,
)

trainer.train()
trainer.save_model("./output/qwen2.5-7b-cockpit-dpo/final")
```

### 3.2 方案 B：LLaMA-Factory 配置

```yaml
# configs/qwen25_7b_cockpit_dpo.yaml
model_name_or_path: ./output/qwen2.5-7b-cockpit-sft-merged
stage: dpo
do_train: true
finetuning_type: lora
lora_rank: 16
lora_alpha: 32
lora_target: all
pref_beta: 0.1
pref_loss: sigmoid
pref_ftx: 0.2        # 等价于 RPO 的 SFT 正则权重

dataset: cockpit_dpo # 需先在 data/dataset_info.json 中声明 ranking: true
dataset_dir: ./data
template: qwen
cutoff_len: 2048

output_dir: ./output/qwen2.5-7b-cockpit-dpo
per_device_train_batch_size: 2
gradient_accumulation_steps: 16
learning_rate: 2.0e-5
num_train_epochs: 1.0
lr_scheduler_type: cosine
warmup_ratio: 0.1
bf16: true
logging_steps: 10
save_steps: 50
```

---

## 四、训练过程诊断与避坑指南

DPO 训练不能只看 `loss` 下降，必须同时盯着以下 4 条日志曲线：

| 监控指标 | 健康趋势 | 异常信号与处理方式 |
| :--- | :--- | :--- |
| **`rewards/accuracies`** | 稳步升至 `0.75 ~ 0.90` | 迅速飙到 `1.0` 说明过拟合或数据区分太浅（应早停或降 LR） |
| **`rewards/margins`** | 持续为正且平滑扩大 | 剧烈震荡或负值 → 检查 `chosen`/`rejected` 是否标反或学习率过高 |
| **`rewards/chosen` 与 `logps/chosen`** | 保持平稳或微升 | **似然坍缩（Likelihood Displacement）**：`chosen` 和 `rejected` 概率一起下跌，只是 `rejected` 跌更快，导致生成乱码 → 调大 `rpo_alpha`（`0.2~0.5`）或提高 `beta` |
| **验证集业务指标（误控率 / JSON 合法率）** | 误控率下降、任务成功率持平或提升 | 出现“过度拒答”（正常车控也回 `none`）→ 降低安全负例占比，补充正常车控 `chosen` 样本 |

---

## 五、核心要点总结

1. **DPO 必须接在 SFT 之后**，且 $\pi_{\text{ref}}$ 是冻结的 SFT 模型；用 LoRA 时设 `ref_model=None` 可免去双份模型显存。
2. **优先构造 On-Policy 偏好对**：用当前 SFT 模型采样出真实错误与正确样本配对，对齐效率远高于拿外部模型凑数据。
3. **默认开启 SFT 正则（`rpo_alpha` / `pref_ftx`）并盯住 `logps/chosen`**，严防好坏样本概率双双坍缩。
4. **DPO 适合成对静态偏好，不擅长多步探索**：若任务存在可编程自动打分器（如工具执行结果验证、单测通过率），进阶选择 [`03-GRPO Group Relative Policy Optimization.md`](03-GRPO%20Group%20Relative%20Policy%20Optimization.md)。
