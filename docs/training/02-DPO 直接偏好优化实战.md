# DPO 直接偏好优化实战

> **学习目标**：掌握直接偏好优化（Direct Preference Optimization，DPO）的核心原理与实战技巧，能够独立构建偏好数据集并完成模型对齐。

---

## 一、DPO 核心原理

### 1.1 什么是 DPO

直接偏好优化（Direct Preference Optimization，DPO）是一种无需强化学习的模型对齐方法，通过直接优化偏好数据来调整模型行为。

**核心思想**：
- 传统 RLHF：先训练奖励模型，再用 PPO 优化策略
- DPO：直接使用偏好数据优化策略，无需单独训练奖励模型

### 1.2 DPO vs RLHF

| 维度 | RLHF | DPO |
|---|---|---|
| **训练流程** | 奖励模型 + PPO | 直接优化策略 |
| **计算资源** | 高（需训练奖励模型） | 低（无需奖励模型） |
| **训练稳定性** | 不稳定（PPO 易崩溃） | 稳定（直接优化） |
| **实现复杂度** | 高 | 低 |

### 1.3 DPO 数学原理

**损失函数**：

```
L_DPO = -log(σ(β * (log π_θ(y_w|x) / π_ref(y_w|x)) - β * (log π_θ(y_l|x) / π_ref(y_l|x))))
```

其中：
- `π_θ`：待优化的策略模型
- `π_ref`：参考模型（冻结的预训练模型）
- `y_w`：偏好回答（chosen）
- `y_l`：非偏好回答（rejected）
- `β`：温度参数
- `σ`：sigmoid 函数

---

## 二、数据准备

### 2.1 偏好数据格式

标准 DPO 数据格式：

```json
{
  "prompt": "用户输入",
  "chosen": "期望偏好回答",
  "rejected": "非偏好回答"
}
```

**示例**：

```json
{
  "prompt": "把空调温度调到 24 度",
  "chosen": "{\"tool\": \"ac_control\", \"params\": {\"temperature\": 24, \"action\": \"set\"}}",
  "rejected": "抱歉，我无法控制空调"
}
```

### 2.2 偏好数据来源

1. **人工标注**：人工标注偏好回答
2. **AI 生成**：使用不同模型生成回答，人工选择偏好
3. **用户反馈**：收集用户反馈，构造偏好数据

### 2.3 数据构造流程

```
需求分析 ──► 生成候选回答
              │
              ▼
        [ 人工标注偏好 ]
              │
              ▼
        [ 数据清洗 ]
              │
              ▼
        [ 数据划分 ]
```

---

## 三、实战案例：车载语音助手 DPO

### 3.1 场景定义

**目标**：训练模型理解车载语音指令并调用相应工具，优化回答质量。

**工具集**：
- `ac_control`：空调控制
- `seat_control`：座椅控制
- `window_control`：车窗控制
- `light_control`：氛围灯控制
- `media_control`：媒体播放控制

### 3.2 数据构造

#### 步骤 1：生成候选回答

```python
import json
import random
from transformers import AutoModelForCausalLM, AutoTokenizer
import torch

# 加载基础模型
model_name = "Qwen/Qwen2.5-7B"
tokenizer = AutoTokenizer.from_pretrained(model_name)
model = AutoModelForCausalLM.from_pretrained(
    model_name,
    torch_dtype=torch.bfloat16,
    device_map="auto"
)

def generate_candidates(prompt, num_candidates=5):
    """生成候选回答"""
    candidates = []
    
    for _ in range(num_candidates):
        inputs = tokenizer(prompt, return_tensors="pt").to(model.device)
        outputs = model.generate(**inputs, max_length=512, do_sample=True, temperature=0.7)
        response = tokenizer.decode(outputs[0], skip_special_tokens=True)
        candidates.append(response)
    
    return candidates

# 测试用例
test_prompts = [
    "把空调温度调到 24 度",
    "打开座椅加热",
    "调高音量",
    "关闭车窗",
]

# 生成候选回答
for prompt in test_prompts:
    candidates = generate_candidates(prompt, num_candidates=5)
    print(f"指令: {prompt}")
    for i, candidate in enumerate(candidates):
        print(f"  候选 {i+1}: {candidate}")
    print("---")
```

#### 步骤 2：人工标注偏好

```python
import json

def create_preference_data(prompts, candidates, preferences):
    """构造偏好数据"""
    data = []
    
    for prompt, candidate_list, pref_list in zip(prompts, candidates, preferences):
        for pref in pref_list:
            chosen = candidate_list[pref["chosen"]]
            rejected = candidate_list[pref["rejected"]]
            
            data.append({
                "prompt": prompt,
                "chosen": chosen,
                "rejected": rejected
            })
    
    return data

# 示例偏好数据
prompts = [
    "把空调温度调到 24 度",
    "打开座椅加热",
]

candidates = [
    [
        "{\"tool\": \"ac_control\", \"params\": {\"temperature\": 24, \"action\": \"set\"}}",
        "抱歉，我无法控制空调"
    ],
    [
        "{\"tool\": \"seat_control\", \"params\": {\"position\": \"driver\", \"action\": \"adjust\"}}",
        "抱歉，我无法控制座椅"
    ]
]

preferences = [
    [{"chosen": 0, "rejected": 1}],
    [{"chosen": 0, "rejected": 1}]
]

preference_data = create_preference_data(prompts, candidates, preferences)

# 保存数据
with open("preference_data.json", "w", encoding="utf-8") as f:
    json.dump(preference_data, f, ensure_ascii=False, indent=2)
```

### 3.3 模型训练

#### 使用 TRL 训练

```python
from transformers import AutoModelForCausalLM, AutoTokenizer, TrainingArguments
from peft import LoraConfig
from trl import DPOTrainer
import torch

# 加载模型
model_name = "Qwen/Qwen2.5-7B"
tokenizer = AutoTokenizer.from_pretrained(model_name)
model = AutoModelForCausalLM.from_pretrained(
    model_name,
    torch_dtype=torch.bfloat16,
    device_map="auto"
)

# 配置 LoRA
peft_config = LoraConfig(
    r=8,
    lora_alpha=16,
    target_modules=["q_proj", "v_proj"],
    lora_dropout=0.1,
    bias="none",
    task_type="CAUSAL_LM"
)

# 配置训练参数
training_args = TrainingArguments(
    output_dir="./output",
    num_train_epochs=1,
    per_device_train_batch_size=4,
    gradient_accumulation_steps=8,
    learning_rate=1e-5,
    bf16=True,
    logging_steps=10,
    save_steps=500,
)

# 开始训练
trainer = DPOTrainer(
    model=model,
    args=training_args,
    train_dataset=train_dataset,
    peft_config=peft_config,
    beta=0.1,  # DPO 温度参数
)

trainer.train()
```

#### 使用 LLaMA-Factory 训练

```bash
# 1. 克隆 LLaMA-Factory
git clone https://github.com/hiyouga/LLaMA-Factory.git
cd LLaMA-Factory

# 2. 安装依赖
pip install -e .

# 3. 准备配置文件
cat > dpo_config.yaml << 'EOF'
model_name_or_path: Qwen/Qwen2.5-7B
stage: dpo
do_train: true
finetuning_type: lora
lora_rank: 8
lora_target: all

dataset: my_preference_data
dataset_dir: ./data
template: qwen
cutoff_len: 2048
overwrite_cache: true
preprocessing_num_workers: 16

output_dir: ./output/qwen2.5-7b-dpo
logging_steps: 10
save_steps: 500
plot_loss: true
overwrite_output_dir: true

per_device_train_batch_size: 4
gradient_accumulation_steps: 8
learning_rate: 1.0e-5
num_train_epochs: 1.0
lr_scheduler_type: cosine
warmup_ratio: 0.1
bf16: true
EOF

# 4. 转换数据格式
python scripts/convert_dataset.py \
  --file ./data/my_preference_data.json \
  --template qwen

# 5. 开始训练
llamafactory-cli train dpo_config.yaml
```

### 3.4 模型评测

#### 评测指标

1. **胜率**：模型偏好回答的胜率
2. **人工评估**：人工评估回答质量
3. **一致性**：模型行为的一致性

#### 评测代码

```python
from transformers import AutoModelForCausalLM, AutoTokenizer
import torch

# 加载模型
model = AutoModelForCausalLM.from_pretrained(
    "./output/qwen2.5-7b-dpo",
    torch_dtype=torch.bfloat16,
    device_map="auto"
)
tokenizer = AutoTokenizer.from_pretrained("./output/qwen2.5-7b-dpo")

# 测试用例
test_cases = [
    "把空调温度调到 24 度",
    "打开座椅加热",
    "调高音量",
    "关闭车窗",
]

# 生成回答
for case in test_cases:
    inputs = tokenizer(case, return_tensors="pt").to(model.device)
    outputs = model.generate(**inputs, max_length=512)
    response = tokenizer.decode(outputs[0], skip_special_tokens=True)
    print(f"指令: {case}")
    print(f"回答: {response}")
    print("---")
```

---

## 四、评测与回流

### 4.1 评测集建设

#### 评测集构成

1. **基础能力评测**：通用指令遵循能力
2. **领域能力评测**：车载语音助手场景
3. **边界能力评测**：异常输入、模糊指令

#### 评测集格式

```json
{
  "eval_samples": [
    {
      "prompt": "把空调温度调到 24 度",
      "preferred_answer": "{\"tool\": \"ac_control\", \"params\": {\"temperature\": 24}}",
      "rejected_answer": "抱歉，我无法控制空调",
      "category": "basic"
    }
  ]
}
```

### 4.2 badcase 归因与回流

#### badcase 分类

1. **数据问题**：偏好数据缺失或质量差
2. **模型问题**：模型能力不足
3. **推理问题**：推理参数设置不当

#### 回流流程

```
发现 badcase ──► 归因分析
                  │
                  ▼
            [ 数据问题 ] ──► 补充偏好数据
                              │
                              ▼
                        [ 重新训练 ]
                              │
                              ▼
                        [ 评测验证 ]
```

---

## 五、总结

### 5.1 核心要点

1. **偏好数据质量优先**：高质量偏好数据比大量数据更重要
2. **工具契约明确**：定义清楚工具的输入输出格式
3. **评测闭环**：建立完整的评测与回流机制

### 5.2 下一步

1. 扩展更多工具集
2. 优化偏好数据构造方法
3. 建立持续评测机制