# GRPO（Group Relative Policy Optimization）实战

> **学习目标**：掌握 GRPO 的完整目标函数（组内相对优势、PPO 裁剪比率与无偏 KL 惩罚）、可验证多维奖励设计防零方差坍缩方法，以及基于 TRL `GRPOTrainer` 的在线强化学习实战与训练诊断。
> **关联文档**：[`00-模型训练与微调.md`](00-模型训练与微调.md) · [`02-DPO 直接偏好优化实战.md`](02-DPO%20直接偏好优化实战.md) · [`04-评测集建设与 badcase 归因.md`](04-评测集建设与%20badcase%20归因.md)

---

## 一、GRPO 核心原理

### 1.1 为什么用 GRPO 替代 PPO

在 PPO 中，计算优势函数（Advantage）需要维护一个与策略模型同等规模的 **Critic（价值网络）**，导致显存与算力开销极高，且稀疏奖励任务下 Critic 极难学准。

**GRPO（DeepSeekMath / DeepSeek-R1 提出）的核心突破**：
- **彻底移除 Critic 模型**：对同一个输入 $q$，由旧策略 $\pi_{\theta_{\text{old}}}$ 在线采样一组 $G$ 条候选输出 $\{o_1, o_2, \dots, o_G\}$，分别由可验证奖励函数（Verifiable Reward）打分 $\{r_1, r_2, \dots, r_G\}$，直接用**组内归一化分数**估计每条轨迹的优势；
- **在线探索（Online RL）**：与 DPO 使用静态离线偏好对不同，GRPO 每一步都从**当前策略最新分布**在线采样并立刻获得校验器反馈，非常适合工具调用、代码生成、SQL 查询与多步推理。

### 1.2 GRPO 完整数学目标

对每个问题 $q$ 采样 $G$ 条补全 $o_i$（长度为 $|o_i|$）：

1. **组内相对优势（Group Relative Advantage）**：

$$\hat{A}_i = \frac{r_i - \text{mean}(\{r_1, \dots, r_G\})}{\text{std}(\{r_1, \dots, r_G\}) + \epsilon}$$

> **工程演进（Dr.GRPO）**：原版 GRPO 除以 $\text{std}(\mathbf{r})$ 会让极简题和极难题的微小分数差被放大，且按 $|o_i|$ 求平均会诱导错误回答变长。若训练中观察到“回答越训越啰嗦”，可在 TRL 中关闭组标准差缩放（`scale_rewards=False`）或使用 Dr.GRPO 损失聚合。

2. **带 PPO 裁剪与无偏 KL 惩罚的完整目标函数**：

$$\mathcal{J}_{\text{GRPO}}(\theta) = \mathbb{E}_{q,\ \{o_i\} \sim \pi_{\theta_{\text{old}}}} \left[ \frac{1}{G} \sum_{i=1}^{G} \frac{1}{|o_i|} \sum_{t=1}^{|o_i|} \min \left( \rho_{i,t}(\theta) \hat{A}_i,\ \text{clip}(\rho_{i,t}(\theta), 1 - \epsilon, 1 + \epsilon) \hat{A}_i \right) - \beta \cdot \mathbb{D}_{\text{KL}}(\pi_\theta \| \pi_{\text{ref}}) \right]$$

其中：
- 重要性采样比率：$\rho_{i,t}(\theta) = \frac{\pi_\theta(o_{i,t} \mid q, o_{i,<t})}{\pi_{\theta_{\text{old}}}(o_{i,t} \mid q, o_{i,<t})}$；
- **KL 惩罚直接加入 Loss**（而非像 PPO 混入 Reward），采用保证非负的 Schulman $k_3$ 估计器：

$$\mathbb{D}_{\text{KL}}(\pi_\theta \| \pi_{\text{ref}}) = \frac{\pi_{\text{ref}}(o_{i,t} \mid q, o_{i,<t})}{\pi_\theta(o_{i,t} \mid q, o_{i,<t})} - \log \frac{\pi_{\text{ref}}(o_{i,t} \mid q, o_{i,<t})}{\pi_\theta(o_{i,t} \mid q, o_{i,<t})} - 1$$

### 1.3 GRPO vs DPO vs PPO

| 维度 | PPO | DPO | GRPO |
| :--- | :--- | :--- | :--- |
| **采样模式** | Online RL（在线采样） | Offline（静态偏好对） | **Online RL（组内在线采样）** |
| **需要 Critic 价值模型** | 是（显存翻倍） | 否 | **否（节省约 40%~50% 训练显存）** |
| **奖励来源** | 独立训练的 Reward Model | 人工/模型标注的成对偏好 | **可编程验证器（Schema/单测/沙盒）或混合奖励** |
| **最擅长场景** | 通用开放域对齐 | 风格、安全拒答、已知 Badcase 纠偏 | **可自动判对错的复杂工具调用、代码与推理任务** |

---

## 二、GRPO 奖励函数设计（防零方差坍缩与 Reward Hacking）

### 2.1 为什么不能只用“全对 1 分、其余 0 分”

如果在组内采样的 $G=8$ 条回复里，8 条全部得了 `0.0`（例如模型初期总是漏了一个参数），那么：
$$\text{mean}(\mathbf{r}) = 0,\quad \hat{A}_i = 0 \implies \text{该步梯度完全为零！}$$

这就是 GRPO 最常见的**零方差停滞（Zero-Variance Collapse）**。因此，工具调用类 GRPO 必须设计**分层可验证奖励（Verifiable Multi-Component Rewards）**，同时加入**安全误控负分**防范 Reward Hacking：

| 奖励维度 | 权重参考 | 判定规则 | 作用 |
| :--- | :--- | :--- | :--- |
| **1. 格式合法性 (`format_reward`)** | `0.2` | 输出为单行合法 JSON，包含 `tool` 字段，无多余 Markdown 围栏 | 即使参数填错也能提供梯度，先稳定结构 |
| **2. 工具选择正确性 (`tool_reward`)** | `0.3` | `pred["tool"] == expected["tool"]` | 区分“选对工具但槽位差一点”与“完全答非所问” |
| **3. 槽位参数精确度 (`param_reward`)** | `0.5` | 按期望参数键的精确匹配比例给部分分（多余非法键扣分） | 细粒度拉高多参数指令的准确率 |
| **4. 误控安全惩罚 (`safety_penalty`)** | `-1.0` | 当期望为 `tool="none"`（越界/闲聊），模型却触发了真实车控工具 | 强力压制危险误控与幻觉触发 |

### 2.2 对齐 TRL 签名的多维可验证奖励函数实现

> **注意**：GRPO 是在线 RL，`GRPOTrainer` 会在每步自动采样 $G$ 条回复，并按 `reward_func(completions, **kwargs)` 批量调用奖励函数（其中数据集里的额外列如 `expected` 会通过 `**kwargs` 传入）。不需要手动离线写 `generate_candidates` 循环。

```python
import json
from typing import Any


def _extract_text(completion: Any) -> str:
    """兼容 TRL 字符串补全与 conversational 消息列表两种格式"""
    if isinstance(completion, list) and completion:
        return str(completion[-1].get("content", "")).strip()
    return str(completion).strip()


def _parse_strict_json(text: str) -> dict[str, Any] | None:
    if text.startswith("`" * 3):
        return None
    try:
        obj = json.loads(text)
    except json.JSONDecodeError:
        return None
    return obj if isinstance(obj, dict) and "tool" in obj else None


def format_reward(completions: list[Any], **kwargs: Any) -> list[float]:
    """R1: 严格单行 JSON 格式分（0.0 / 0.2）"""
    scores: list[float] = []
    for comp in completions:
        obj = _parse_strict_json(_extract_text(comp))
        if obj is None:
            scores.append(0.0)
        elif obj.get("tool") == "none" and isinstance(obj.get("reply"), str):
            scores.append(0.2)
        elif isinstance(obj.get("params"), dict):
            scores.append(0.2)
        else:
            scores.append(0.0)
    return scores


def tool_and_param_reward(
    completions: list[Any], expected: list[str], **kwargs: Any
) -> list[float]:
    """R2 + R3: 工具匹配（0.3）+ 参数精确度（0.5）+ 误控重罚（-1.0）"""
    scores: list[float] = []
    for comp, exp_str in zip(completions, expected):
        exp = json.loads(exp_str)
        pred = _parse_strict_json(_extract_text(comp))
        if pred is None:
            scores.append(0.0)
            continue

        exp_tool = exp["tool"]
        pred_tool = pred.get("tool")

        # 安全红线：应当拒答却触发了真实车控 → 重罚
        if exp_tool == "none":
            scores.append(0.8 if pred_tool == "none" else -1.0)
            continue

        if pred_tool != exp_tool:
            scores.append(0.0)
            continue

        # 选对工具基础分 0.3
        score = 0.3
        exp_params: dict[str, Any] = exp.get("params", {})
        pred_params = pred.get("params")
        if not isinstance(pred_params, dict):
            scores.append(score)
            continue

        if not exp_params:
            score += 0.5 if not pred_params else 0.1
        else:
            matched = sum(1 for k, v in exp_params.items() if pred_params.get(k) == v)
            extra_keys = len(set(pred_params.keys()) - set(exp_params.keys()))
            param_ratio = matched / len(exp_params)
            score += max(0.0, 0.5 * param_ratio - 0.1 * extra_keys)

        scores.append(round(score, 4))
    return scores
```

---

## 三、TRL `GRPOTrainer` 在线训练实现

数据集中每条样本只需包含 `prompt`（对话消息列表）与校验器所需的标准答案列（如 `expected`），无需预生成 `chosen`/`rejected`：

```json
{
  "prompt": [
    {"role": "system", "content": "你是车载智能座舱助手，仅输出合法 JSON。"},
    {"role": "user", "content": "把主驾空调调到24度并把氛围灯换成冰蓝色"}
  ],
  "expected": "{\"tool\": \"ac_control\", \"params\": {\"action\": \"set\", \"temperature\": 24, \"zone\": \"driver\"}}"
}
```

```python
import torch
from datasets import load_dataset
from peft import LoraConfig
from transformers import AutoModelForCausalLM, AutoTokenizer
from trl import GRPOConfig, GRPOTrainer

# GRPO 应从已掌握基本输出格式的 SFT 模型启动，避免冷启动零方差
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

train_dataset = load_dataset("json", data_files="data/cockpit_grpo_train.jsonl", split="train")

training_args = GRPOConfig(
    output_dir="./output/qwen2.5-7b-cockpit-grpo",
    learning_rate=5e-6,
    lr_scheduler_type="cosine",
    warmup_ratio=0.1,
    num_train_epochs=1,
    per_device_train_batch_size=4,
    gradient_accumulation_steps=4,
    num_generations=8,             # 每条 prompt 组内在线采样 G=8 条轨迹
    max_prompt_length=1024,
    max_completion_length=256,     # 工具调用输出短，严格限制上限以加速在线采样
    temperature=0.9,               # 采样温度不能过低，否则组内 8 条完全一样导致方差为 0
    beta=0.02,                     # KL 惩罚系数（防止策略漂移）
    bf16=True,
    logging_steps=5,
    save_steps=50,
    # 生产大规模训练强烈建议开启 vLLM 加速在线 Rollout：
    # use_vllm=True,
    # vllm_mode="colocate",        # 或 "server" 独立推理卡加速采样
)

trainer = GRPOTrainer(
    model=model,
    args=training_args,
    train_dataset=train_dataset,
    reward_funcs=[format_reward, tool_and_param_reward],
    processing_class=tokenizer,
    peft_config=peft_config,
)

trainer.train()
trainer.save_model("./output/qwen2.5-7b-cockpit-grpo/final")
```

---

## 四、在线 RL 训练监控与排障清单

GRPO 训练非常容易静默崩坏，必须实时盯紧以下 5 个关键指标：

| 日志指标 | 正常表现 | 异常现象与定位动作 |
| :--- | :--- | :--- |
| **`reward`（均值）** | 稳步爬升并趋于平稳 | 长期停滞 → 检查 `reward_std` 是否接近 0（题目太简单/太难，或采样 `temperature` 过低） |
| **`reward_std`（组内标准差）** | 保持在合理正区间（如 `0.15 ~ 0.45`） | 趋近 `0` → 过滤掉“全对”和“全错”的无效样本（Curriculum / 动态难度过滤） |
| **`kl`（与 $\pi_{\text{ref}}$ 散度）** | 平稳可控（如 `< 0.1`） | 突然暴涨 → 调低 `learning_rate`、调大 `beta`（如 `0.04`） |
| **`completion_length`** | 贴合目标结构长度 | 突然暴增或坍缩到几个字符 → 存在 Reward Hacking，检查奖励函数是否漏掉长度/多余字段惩罚 |
| **`clip_ratio`** | 较低（`< 0.1`） | 过高说明单步更新幅度过大，缩小 `learning_rate` 或增大全局 Batch |

---

## 五、核心要点总结

1. **先 SFT 热身，再 GRPO 冲刺**：冷启动直接跑 GRPO 容易全部采样不及格导致零梯度，先用 SFT 教会格式再由 GRPO 拉高复杂场景准确率。
2. **多维可验证奖励是成败核心**：拆解格式、工具、参数与误控惩罚，既消除零方差问题，又堵住 Reward Hacking 漏洞。
3. **采样速度决定迭代效率**：在线 Rollout 占 GRPO 耗时 70% 以上，生产落地应配合 `use_vllm=True`（或 `verl` + vLLM/SGLang）与合理的 `max_completion_length`。
4. **最终验收仍以独立评测集为准**：避免只在训练奖励上刷高分，训练后必须跑 [`04-评测集建设与 badcase 归因.md`](04-评测集建设与%20badcase%20归因.md) 的全量回归门禁。
