# SFT 有监督微调实战

> **学习目标**：掌握有监督微调（Supervised Fine-Tuning）的损失掩码原理、高质量工具调用数据构造与防泄漏切分方法，以及基于 LLaMA-Factory 与 TRL 的标准化训练与结构化评测流程。
> **关联文档**：[`00-模型训练与微调.md`](00-模型训练与微调.md) · [`02-DPO 直接偏好优化实战.md`](02-DPO%20直接偏好优化实战.md) · [`04-评测集建设与 badcase 归因.md`](04-评测集建设与%20badcase%20归因.md)

---

## 一、SFT 核心原理

### 1.1 SFT 在优化什么

有监督微调在已有语言模型权重基础上，使用 `(system, user, assistant)` 对话样本进行最大似然估计（Next-Token Prediction）。工程上最关键的一点是 **Completion-Only Loss（回复区损失掩码）**：

$$\mathcal{L}_{\text{SFT}}(\theta) = -\frac{1}{|y|} \sum_{t=1}^{|y|} \log \pi_\theta(y_t \mid x, y_{<t})$$

- **为什么必须 Mask 掉 Prompt 区间（`label = -100`）**：`system` 提示词与 `user` 提问属于输入条件而非待学习目标；若对 Prompt 计算 Loss，模型会把大量梯度消耗在“背诵工具 Schema 和用户问法”上，在短输出（如几十 Token 的 JSON 工具调用）任务中效果会明显退化。
- **为什么 99% 业务场景选 `Instruct` 基座而非 `Base` 基座**：`Qwen2.5-7B-Instruct` 已具备稳定的 Chat Template 与基础指令遵循能力，只需数百至数千条高质量领域样本即可完成定向收敛；用 `Base` 模型从头教对话格式不仅耗数据，还易丢失通用对话能力。

### 1.2 SFT 常见失败模式

| 现象 | 典型根因 | 解决策略 |
| :--- | :--- | :--- |
| 输出格式对了，但闲聊/通用问答全变成 JSON | **灾难性遗忘**：训练数据 100% 为单一车控 JSON | 混入 15%~25% 通用对话与**负样本（拒答/澄清样本）** |
| 训练集 Loss 极低，测试集换种说法就错 | **模板过拟合**：机械模板生成、句式单一或未做去重 | 引入口语变体、模糊表达（“有点冷”）、噪声与多轮指代 |
| 推理时复读或输出乱码 | **Chat Template 不一致**：训练与推理的 system/特殊 token 不匹配 | 全程统一调用 `tokenizer.apply_chat_template` |

---

## 二、实战案例：车载语音助手工具调用 SFT

### 2.1 场景与工具契约定义

覆盖 5 类典型座舱工具，同时明确要求：**遇到闲聊、越界危险参数（如“空调调到 100 度”）或信息缺失时，必须拒绝调用工具并输出自然语言澄清/提示**，防止高误控率。

```python
TOOLS_SCHEMA = {
    "ac_control": {
        "description": "控制车内空调温度与开关",
        "parameters": {
            "action": {"type": "string", "enum": ["set", "increase", "decrease", "turn_on", "turn_off"]},
            "temperature": {"type": "number", "min": 16, "max": 30},
            "zone": {"type": "string", "enum": ["all", "driver", "passenger"]},
        },
    },
    "seat_control": {
        "description": "控制座椅加热、通风与按摩",
        "parameters": {
            "position": {"type": "string", "enum": ["driver", "passenger", "rear_left", "rear_right"]},
            "feature": {"type": "string", "enum": ["heating", "ventilation", "massage"]},
            "level": {"type": "integer", "min": 0, "max": 3},
        },
    },
    "window_control": {
        "description": "控制车窗升降",
        "parameters": {
            "position": {"type": "string", "enum": ["all", "driver", "passenger", "rear_left", "rear_right"]},
            "action": {"type": "string", "enum": ["open", "close", "half_open"]},
        },
    },
    "light_control": {
        "description": "控制车内氛围灯开关与颜色",
        "parameters": {
            "action": {"type": "string", "enum": ["turn_on", "turn_off", "set_color"]},
            "color": {"type": "string", "enum": ["warm_white", "ice_blue", "amber", "violet"]},
        },
    },
    "media_control": {
        "description": "控制车机媒体播放与音量",
        "parameters": {
            "action": {"type": "string", "enum": ["play", "pause", "next", "prev", "volume_up", "volume_down"]},
            "query": {"type": "string"},
        },
    },
}
```

### 2.2 高质量多场景数据构造与防泄漏切分

构造训练数据时要避免“英文工具名直接拼进中文模板”的低质样本，必须保证：**口语表达与参数严格语义一致**、**包含隐式意图与负样本（拒答）**、**先去重再按意图分组分层切分（防止同模板泄漏进测试集）**。

```python
import hashlib
import json
import random
from collections import defaultdict
from pathlib import Path
from typing import Any

SYSTEM_PROMPT = (
    "你是车载智能座舱助手。若用户请求明确对应车控或媒体工具，仅输出单行合法 JSON："
    '{"tool": "<工具名>", "params": {...}}；'
    '若参数越界（如空调温度超出 16-30 度）或属于闲聊咨询，输出 {"tool": "none", "reply": "<简短回复>"}。'
)


def build_cockpit_sft_dataset(seed: int = 42) -> list[dict[str, Any]]:
    """构造语义一致的正样本（5类工具 + 隐式意图）与安全负样本（越界/闲聊）"""
    rng = random.Random(seed)
    samples: list[dict[str, Any]] = []

    def add(group: str, user_text: str, assistant_obj: dict[str, Any]) -> None:
        samples.append(
            {
                "group": group,
                "messages": [
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": user_text},
                    {"role": "assistant", "content": json.dumps(assistant_obj, ensure_ascii=False)},
                ],
            }
        )

    # 1. 空调控制（明确数值 + 分区 + 隐式体感）
    zone_map = {"主驾": "driver", "副驾": "passenger", "全车": "all"}
    for _ in range(120):
        temp = rng.randint(16, 30)
        z_zh, z_en = rng.choice(list(zone_map.items()))
        text = rng.choice(
            [
                f"把{z_zh}空调调到{temp}度",
                f"{z_zh}空调温度设为{temp}℃",
                f"帮我把{z_zh}温度定在{temp}度",
            ]
        )
        add("ac_set", text, {"tool": "ac_control", "params": {"action": "set", "temperature": temp, "zone": z_en}})

    for phrase, action in [("有点冷", "increase"), ("太热了", "decrease"), ("车里闷热", "decrease")]:
        add("ac_implicit", phrase, {"tool": "ac_control", "params": {"action": action, "zone": "all"}})

    # 2. 座椅控制
    pos_map = {"主驾": "driver", "副驾": "passenger", "左后": "rear_left", "右后": "rear_right"}
    feat_map = {"加热": "heating", "通风": "ventilation", "按摩": "massage"}
    for _ in range(80):
        p_zh, p_en = rng.choice(list(pos_map.items()))
        f_zh, f_en = rng.choice(list(feat_map.items()))
        lvl = rng.randint(1, 3)
        add(
            "seat_feature",
            f"打开{p_zh}座椅{f_zh}{lvl}档",
            {"tool": "seat_control", "params": {"position": p_en, "feature": f_en, "level": lvl}},
        )

    # 3. 车窗、氛围灯、媒体控制
    for p_zh, p_en in [("主驾", "driver"), ("副驾", "passenger"), ("所有", "all")]:
        for a_zh, a_en in [("打开", "open"), ("关上", "close"), ("开一半", "half_open")]:
            add("window", f"把{p_zh}车窗{a_zh}", {"tool": "window_control", "params": {"position": p_en, "action": a_en}})

    for c_zh, c_en in [("暖白", "warm_white"), ("冰蓝", "ice_blue"), ("琥珀", "amber"), ("紫色", "violet")]:
        add("light", f"氛围灯换成{c_zh}色", {"tool": "light_control", "params": {"action": "set_color", "color": c_en}})

    for text, params in [
        ("下一首歌", {"action": "next"}),
        ("暂停音乐", {"action": "pause"}),
        ("声音大一点", {"action": "volume_up"}),
        ("播放周杰伦的晴天", {"action": "play", "query": "周杰伦 晴天"}),
    ]:
        add("media", text, {"tool": "media_control", "params": params})

    # 4. 负样本：越界安全拒答 + 闲聊（防止模型见啥都调车控）
    for bad_temp in (5, 10, 50, 100):
        add(
            "safety_refusal",
            f"把空调温度调到{bad_temp}度",
            {"tool": "none", "reply": f"空调温度仅支持 16 到 30 度，无法设置为 {bad_temp} 度。"},
        )
    for chat_q, reply in [
        ("今天天气怎么样？", "当前暂未接入实时天气工具，你可以问我车控或媒体播放指令。"),
        ("讲个冷笑话吧", "为什么程序猿总分不清万圣节和圣诞节？因为 Oct 31 == Dec 25。"),
    ]:
        add("chitchat_refusal", chat_q, {"tool": "none", "reply": reply})

    # 按用户输入哈希去重，避免完全重复样本跨集泄漏
    deduped: list[dict[str, Any]] = []
    seen: set[str] = set()
    for item in samples:
        key = hashlib.sha256(item["messages"][1]["content"].encode("utf-8")).hexdigest()
        if key not in seen:
            seen.add(key)
            deduped.append(item)
    return deduped


def stratified_split(
    data: list[dict[str, Any]], val_ratio: float = 0.1, test_ratio: float = 0.1, seed: int = 42
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
    """按意图分组分层划分，确保每个意图类别在训练/验证/测试集均有覆盖"""
    rng = random.Random(seed)
    buckets: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for item in data:
        buckets[item["group"]].append({"messages": item["messages"]})

    train, val, test = [], [], []
    for rows in buckets.values():
        rng.shuffle(rows)
        n = len(rows)
        n_test = max(1, int(n * test_ratio)) if n >= 3 else 0
        n_val = max(1, int(n * val_ratio)) if n >= 4 else 0
        test.extend(rows[:n_test])
        val.extend(rows[n_test : n_test + n_val])
        train.extend(rows[n_test + n_val :])
    return train, val, test


def save_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
```

---

## 三、标准化训练实现

### 3.1 方案 A：TRL（`SFTConfig` + `SFTTrainer` + `LoraConfig`）

> 以下代码对齐现代 `trl`（≥0.12）API：统一使用 `SFTConfig` 承载训练与序列参数，使用 `processing_class=tokenizer`，并在支持的数据格式下启用 `assistant_only_loss=True`。

```python
import torch
from datasets import load_dataset
from peft import LoraConfig
from transformers import AutoModelForCausalLM, AutoTokenizer
from trl import SFTConfig, SFTTrainer

MODEL_NAME = "Qwen/Qwen2.5-7B-Instruct"

tokenizer = AutoTokenizer.from_pretrained(MODEL_NAME)
if tokenizer.pad_token is None:
    tokenizer.pad_token = tokenizer.eos_token

model = AutoModelForCausalLM.from_pretrained(
    MODEL_NAME,
    torch_dtype=torch.bfloat16,
    device_map="auto",
)

# LoRA 覆盖全部线性投影层（Attention + MLP），在结构化输出与工具调用上明显优于仅调 q/v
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
    data_files={"train": "data/cockpit_sft_train.jsonl", "eval": "data/cockpit_sft_val.jsonl"},
)

training_args = SFTConfig(
    output_dir="./output/qwen2.5-7b-cockpit-sft",
    num_train_epochs=3,
    per_device_train_batch_size=4,
    gradient_accumulation_steps=8,  # 有效全局 Batch = 32
    learning_rate=1.5e-4,           # LoRA SFT 典型学习率（高于全参的 2e-5）
    lr_scheduler_type="cosine",
    warmup_ratio=0.1,
    bf16=True,
    max_length=2048,
    assistant_only_loss=True,       # 仅对 assistant 回复区间计算损失（Mask 掉 Prompt）
    eval_strategy="steps",
    eval_steps=50,
    save_strategy="steps",
    save_steps=50,
    load_best_model_at_end=True,
    logging_steps=10,
)

trainer = SFTTrainer(
    model=model,
    args=training_args,
    train_dataset=dataset["train"],
    eval_dataset=dataset["eval"],
    processing_class=tokenizer,
    peft_config=peft_config,
)

trainer.train()
trainer.save_model("./output/qwen2.5-7b-cockpit-sft/final")
```

### 3.2 方案 B：LLaMA-Factory（YAML 声明式训练）

LLaMA-Factory 通过 `data/dataset_info.json` 注册自定义数据集（**无需也不存在额外的 `convert_dataset.py` 转换脚本**）：

```json
// LLaMA-Factory/data/dataset_info.json 中追加注册项
{
  "cockpit_sft": {
    "file_name": "cockpit_sft_train.jsonl",
    "formatting": "sharegpt",
    "columns": {
      "messages": "messages"
    },
    "tags": {
      "role_tag": "role",
      "content_tag": "content",
      "user_tag": "user",
      "assistant_tag": "assistant",
      "system_tag": "system"
    }
  }
}
```

```yaml
# configs/qwen25_7b_cockpit_sft.yaml
model_name_or_path: Qwen/Qwen2.5-7B-Instruct
stage: sft
do_train: true
finetuning_type: lora
lora_rank: 16
lora_alpha: 32
lora_target: all

dataset: cockpit_sft
dataset_dir: ./data
template: qwen
cutoff_len: 2048
val_size: 0.1
preprocessing_num_workers: 8

output_dir: ./output/qwen2.5-7b-cockpit-sft
per_device_train_batch_size: 4
gradient_accumulation_steps: 8
learning_rate: 1.5e-4
num_train_epochs: 3.0
lr_scheduler_type: cosine
warmup_ratio: 0.1
bf16: true
eval_strategy: steps
eval_steps: 50
save_steps: 50
logging_steps: 10
plot_loss: true
```

```bash
llamafactory-cli train configs/qwen25_7b_cockpit_sft.yaml
# 验收通过后将 LoRA 权重合并至基座，供 vLLM / llama.cpp 部署
llamafactory-cli export configs/qwen25_7b_cockpit_merge.yaml
```

---

## 四、SFT 效果验收（严禁用 BLEU/ROUGE 评工具调用）

**为什么不能用 BLEU / ROUGE 评测工具调用？**
`{"tool": "ac_control", "params": {"temperature": 24}}` 与 `{"tool": "ac_control", "params": {"temperature": 16}}` 的字符重叠率（BLEU/ROUGE）超过 0.90，但业务上属于**完全错误的指令执行**；反之 JSON 键顺序调换语义完全等价，但文本相似度却会扣分。

工具调用 SFT 必须使用**结构化确定性评测**，且推理时必须复用与训练一致的 `apply_chat_template` 并截取新生成 Token：

```python
import json
import torch
from transformers import AutoModelForCausalLM, AutoTokenizer


def eval_sft_tool_calling(model_dir: str, test_jsonl: str) -> dict[str, float]:
    tokenizer = AutoTokenizer.from_pretrained(model_dir)
    model = AutoModelForCausalLM.from_pretrained(model_dir, torch_dtype=torch.bfloat16, device_map="auto")
    model.eval()

    total = json_ok = tool_ok = exact_ok = 0

    with open(test_jsonl, "r", encoding="utf-8") as f:
        for line in f:
            row = json.loads(line)
            msgs = row["messages"]
            prompt_msgs = msgs[:-1]
            expected = json.loads(msgs[-1]["content"])

            prompt_text = tokenizer.apply_chat_template(
                prompt_msgs, tokenize=False, add_generation_prompt=True
            )
            inputs = tokenizer(prompt_text, return_tensors="pt").to(model.device)
            input_len = inputs["input_ids"].shape[1]

            with torch.no_grad():
                out = model.generate(
                    **inputs,
                    max_new_tokens=160,
                    do_sample=False,
                    pad_token_id=tokenizer.eos_token_id,
                )

            pred_text = tokenizer.decode(out[0][input_len:], skip_special_tokens=True).strip()
            total += 1
            try:
                pred = json.loads(pred_text)
            except json.JSONDecodeError:
                continue

            json_ok += 1
            if pred.get("tool") == expected.get("tool"):
                tool_ok += 1
                if pred.get("tool") == "none" or pred.get("params") == expected.get("params"):
                    exact_ok += 1

    denom = max(total, 1)
    return {
        "samples": float(total),
        "json_valid_rate": round(json_ok / denom, 4),
        "tool_accuracy": round(tool_ok / denom, 4),
        "exact_match_rate": round(exact_ok / denom, 4),
    }
```

---

## 五、核心要点总结

1. **SFT 的天花板由数据质量决定**：语义严格对齐、覆盖隐式意图、保留 15%~25% 负样本与通用样本，远比堆砌数万条机械模板有效。
2. **四个高频工程细节**：选 `Instruct` 基座、开 `assistant_only_loss`、LoRA 覆盖 `all-linear`、训练与推理 Chat Template 100% 一致。
3. **SFT 解决不了所有对齐问题**：当基础格式与工具调用稳定后，若仍存在边界误控、参数幻觉或口吻冗余，应进入下一阶段 [`02-DPO 直接偏好优化实战.md`](02-DPO%20直接偏好优化实战.md) 或 [`03-GRPO Group Relative Policy Optimization.md`](03-GRPO%20Group%20Relative%20Policy%20Optimization.md)。
