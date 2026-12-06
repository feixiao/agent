# GRPO Group Relative Policy Optimization 实战

> **学习目标**：掌握 Group Relative Policy Optimization（GRPO）的核心原理与实战技巧，能够独立构建强化学习训练流程并完成模型对齐。

---

## 一、GRPO 核心原理

### 1.1 什么是 GRPO

Group Relative Policy Optimization（GRPO）是一种强化学习算法，通过组内相对奖励优化策略。

**核心思想**：
- 生成多个候选回答
- 计算组内相对奖励
- 优化策略以增加高奖励回答的概率

### 1.2 GRPO vs DPO vs RLHF

| 维度 | RLHF | DPO | GRPO |
|---|---|---|---|
| **训练流程** | 奖励模型 + PPO | 直接优化策略 | 组内相对奖励 |
| **计算资源** | 高 | 低 | 中 |
| **训练稳定性** | 不稳定 | 稳定 | 较稳定 |
| **实现复杂度** | 高 | 低 | 中 |

### 1.3 GRPO 数学原理

**损失函数**：

```
L_GRPO = -E[log(π_θ(y|x)) * (R(y) - mean(R))]
```

其中：
- `π_θ`：待优化的策略模型
- `y`：生成的回答
- `R(y)`：回答的奖励
- `mean(R)`：组内平均奖励

---

## 二、数据准备

### 2.1 奖励函数设计

#### 基于规则的奖励

```python
def rule_based_reward(response, expected_output):
    """基于规则的奖励函数"""
    if response == expected_output:
        return 1.0
    else:
        return 0.0
```

#### 基于模型的奖励

```python
def model_based_reward(response, prompt):
    """基于模型的奖励函数"""
    # 使用另一个模型评估回答质量
    reward_model = load_reward_model()
    score = reward_model.score(prompt, response)
    return score
```

#### 混合奖励

```python
def hybrid_reward(response, prompt, expected_output):
    """混合奖励函数"""
    # 规则奖励
    rule_score = rule_based_reward(response, expected_output)
    
    # 模型奖励
    model_score = model_based_reward(response, prompt)
    
    # 加权组合
    final_score = 0.6 * rule_score + 0.4 * model_score
    
    return final_score
```

### 2.2 数据构造流程

```
需求分析 ──► 生成候选回答
              │
              ▼
        [ 计算奖励 ]
              │
              ▼
        [ 组内相对奖励 ]
              │
              ▼
        [ 优化策略 ]
```

---

## 三、实战案例：车载语音助手 GRPO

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

#### 步骤 2：计算奖励

```python
def compute_reward(response, prompt, expected_output):
    """计算回答奖励"""
    # 解析 JSON
    try:
        response_json = json.loads(response)
    except:
        return 0.0
    
    # 检查格式
    if "tool" not in response_json or "params" not in response_json:
        return 0.0
    
    # 检查工具匹配
    if response_json["tool"] != expected_output["tool"]:
        return 0.0
    
    # 检查参数匹配
    for key, value in expected_output["params"].items():
        if key not in response_json["params"]:
            return 0.0
        if response_json["params"][key] != value:
            return 0.0
    
    return 1.0

# 计算组内相对奖励
def compute_group_rewards(candidates, prompt, expected_output):
    """计算组内相对奖励"""
    rewards = []
    
    for candidate in candidates:
        reward = compute_reward(candidate, prompt, expected_output)
        rewards.append(reward)
    
    # 标准化奖励
    mean_reward = np.mean(rewards)
    std_reward = np.std(rewards) + 1e-8
    normalized_rewards = [(r - mean_reward) / std_reward for r in rewards]
    
    return normalized_rewards
```

### 3.3 模型训练

#### 使用 TRL 训练

```python
from transformers import AutoModelForCausalLM, AutoTokenizer, TrainingArguments
from peft import LoraConfig
from trl import GRPOTrainer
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
trainer = GRPOTrainer(
    model=model,
    args=training_args,
    train_dataset=train_dataset,
    peft_config=peft_config,
)

trainer.train()
```

### 3.4 模型评测

#### 评测指标

1. **任务成功率**：模型正确完成任务的比例
2. **工具调用准确率**：工具调用的准确率
3. **误控率**：错误控制设备的比例

#### 评测代码

```python
from transformers import AutoModelForCausalLM, AutoTokenizer
import torch

# 加载模型
model = AutoModelForCausalLM.from_pretrained(
    "./output/qwen2.5-7b-grpo",
    torch_dtype=torch.bfloat16,
    device_map="auto"
)
tokenizer = AutoTokenizer.from_pretrained("./output/qwen2.5-7b-grpo")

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
      "expected_output": {
        "tool": "ac_control",
        "params": {"temperature": 24}
      },
      "category": "basic"
    }
  ]
}
```

### 4.2 badcase 归因与回流

#### badcase 分类

1. **数据问题**：训练数据缺失或质量差
2. **模型问题**：模型能力不足
3. **推理问题**：推理参数设置不当

#### 回流流程

```
发现 badcase ──► 归因分析
                  │
                  ▼
            [ 数据问题 ] ──► 补充数据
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

1. **奖励函数设计**：奖励函数决定训练效果
2. **组内相对奖励**：GRPO 的核心优势
3. **评测闭环**：建立完整的评测与回流机制

### 5.2 下一步

1. 扩展更多工具集
2. 优化奖励函数设计
3. 建立持续评测机制