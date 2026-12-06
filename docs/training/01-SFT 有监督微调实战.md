# SFT 有监督微调实战

> **学习目标**：掌握有监督微调（Supervised Fine-Tuning）的核心原理与实战技巧，能够独立构建高质量指令数据集并完成模型微调。

---

## 一、SFT 核心原理

### 1.1 什么是 SFT

有监督微调（Supervised Fine-Tuning，SFT）是在预训练模型基础上，使用高质量指令数据进行进一步训练的过程。

**核心思想**：
- 预训练模型：学习语言通用知识（大规模无标注文本）
- SFT：学习特定任务或领域的指令遵循能力（高质量指令数据）

### 1.2 SFT vs 预训练

| 维度 | 预训练 | SFT |
|---|---|---|
| **数据** | 大规模无标注文本 | 高质量指令数据 |
| **目标** | 学习语言通用知识 | 学习指令遵循能力 |
| **数据量** | 万亿级 token | 万级~十万级样本 |
| **训练时间** | 数周~数月 | 数小时~数天 |
| **计算资源** | 数千 GPU | 数十 GPU |

---

## 二、数据准备

### 2.1 指令数据格式

标准 SFT 数据格式：

```json
{
  "instruction": "系统指令（可选）",
  "input": "用户输入",
  "output": "期望输出"
}
```

**示例**：

```json
{
  "instruction": "你是一个车载语音助手，负责控制车辆硬件设备。",
  "input": "把空调温度调到 24 度",
  "output": "{\"tool\": \"ac_control\", \"params\": {\"temperature\": 24, \"action\": \"set\"}}"
}
```

### 2.2 数据质量标准

高质量 SFT 数据应满足以下标准：

1. **准确性**：指令与输出一致
2. **多样性**：覆盖多种场景
3. **完整性**：覆盖边界情况
4. **安全性**：无有害内容

### 2.3 数据构造流程

```
需求分析 ──► 数据收集
              │
              ▼
        [ 数据清洗 ]
              │
              ▼
        [ 数据标注 ]
              │
              ▼
        [ 数据增强 ]
              │
              ▼
        [ 数据校验 ]
```

---

## 三、实战案例：车载语音助手 SFT

### 3.1 场景定义

**目标**：训练模型理解车载语音指令并调用相应工具。

**工具集**：
- `ac_control`：空调控制
- `seat_control`：座椅控制
- `window_control`：车窗控制
- `light_control`：氛围灯控制
- `media_control`：媒体播放控制

### 3.2 数据构造

#### 步骤 1：定义工具契约

```python
TOOLS = {
    "ac_control": {
        "description": "控制车辆空调系统",
        "parameters": {
            "temperature": {"type": "number", "min": 16, "max": 30},
            "action": {"type": "string", "enum": ["set", "increase", "decrease"]}
        }
    },
    "seat_control": {
        "description": "控制车辆座椅",
        "parameters": {
            "position": {"type": "string", "enum": ["driver", "passenger", "rear_left", "rear_right"]},
            "action": {"type": "string", "enum": ["adjust", "fold", "unfold"]}
        }
    }
}
```

#### 步骤 2：生成训练数据

```python
import json
import random

def generate_training_data(tools, num_samples=1000):
    """生成 SFT 训练数据"""
    data = []
    
    # 模板库
    templates = [
        "把{component}调到{value}",
        "{component}设置为{value}",
        "打开{component}",
        "关闭{component}",
        "{component}调到{value}度"
    ]
    
    for _ in range(num_samples):
        # 随机选择工具
        tool_name = random.choice(list(tools.keys()))
        tool = tools[tool_name]
        
        # 随机选择模板
        template = random.choice(templates)
        
        # 生成参数
        params = {}
        for param_name, param_def in tool["parameters"].items():
            if param_def["type"] == "number":
                params[param_name] = random.randint(param_def.get("min", 0), param_def.get("max", 100))
            elif param_def["type"] == "string":
                params[param_name] = random.choice(param_def.get("enum", []))
        
        # 构造指令
        instruction = template.format(
            component=tool_name.replace("_", " "),
            value=params.get("temperature", params.get("value", ""))
        )
        
        # 构造输出
        output = json.dumps({"tool": tool_name, "params": params}, ensure_ascii=False)
        
        data.append({
            "instruction": "你是一个车载语音助手，负责控制车辆硬件设备。",
            "input": instruction,
            "output": output
        })
    
    return data

# 生成数据
tools = {
    "ac_control": {
        "description": "控制车辆空调系统",
        "parameters": {
            "temperature": {"type": "number", "min": 16, "max": 30},
            "action": {"type": "string", "enum": ["set", "increase", "decrease"]}
        }
    }
}

training_data = generate_training_data(tools, num_samples=1000)

# 保存数据
with open("training_data.json", "w", encoding="utf-8") as f:
    json.dump(training_data, f, ensure_ascii=False, indent=2)
```

#### 步骤 3：数据划分

```python
import random

def split_data(data, train_ratio=0.8, val_ratio=0.1, test_ratio=0.1):
    """划分数据集"""
    random.shuffle(data)
    
    n = len(data)
    train_end = int(n * train_ratio)
    val_end = train_end + int(n * val_ratio)
    
    train_data = data[:train_end]
    val_data = data[train_end:val_end]
    test_data = data[val_end:]
    
    return train_data, val_data, test_data

# 划分数据
train_data, val_data, test_data = split_data(training_data)

print(f"训练集: {len(train_data)} 条")
print(f"验证集: {len(val_data)} 条")
print(f"测试集: {len(test_data)} 条")
```

### 3.3 模型训练

#### 使用 LLaMA-Factory 训练

```bash
# 1. 克隆 LLaMA-Factory
git clone https://github.com/hiyouga/LLaMA-Factory.git
cd LLaMA-Factory

# 2. 安装依赖
pip install -e .

# 3. 准备配置文件
cat > train_config.yaml << 'EOF'
model_name_or_path: Qwen/Qwen2.5-7B
stage: sft
do_train: true
finetuning_type: lora
lora_rank: 8
lora_target: all

dataset: my_data
dataset_dir: ./data
template: qwen
cutoff_len: 2048
overwrite_cache: true
preprocessing_num_workers: 16

output_dir: ./output/qwen2.5-7b-sft
logging_steps: 10
save_steps: 500
plot_loss: true
overwrite_output_dir: true

per_device_train_batch_size: 4
gradient_accumulation_steps: 8
learning_rate: 2.0e-5
num_train_epochs: 3.0
lr_scheduler_type: cosine
warmup_ratio: 0.1
bf16: true
EOF

# 4. 转换数据格式
python scripts/convert_dataset.py \
  --file ./data/my_data.json \
  --template qwen

# 5. 开始训练
llamafactory-cli train train_config.yaml
```

#### 使用 TRL 训练

```python
from transformers import AutoModelForCausalLM, AutoTokenizer, TrainingArguments, Trainer
from peft import LoraConfig, get_peft_model
from trl import SFTTrainer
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
    num_train_epochs=3,
    per_device_train_batch_size=4,
    gradient_accumulation_steps=8,
    learning_rate=2e-5,
    bf16=True,
    logging_steps=10,
    save_steps=500,
)

# 开始训练
trainer = SFTTrainer(
    model=model,
    args=training_args,
    train_dataset=train_dataset,
    peft_config=peft_config,
)

trainer.train()
```

### 3.4 模型评测

#### 评测指标

1. **BLEU**：衡量生成文本与参考文本的相似度
2. **ROUGE**：衡量生成文本的召回率
3. **人工评估**：人工评估生成质量

#### 评测代码

```python
from transformers import AutoModelForCausalLM, AutoTokenizer
import torch

# 加载模型
model = AutoModelForCausalLM.from_pretrained(
    "./output/qwen2.5-7b-sft",
    torch_dtype=torch.bfloat16,
    device_map="auto"
)
tokenizer = AutoTokenizer.from_pretrained("./output/qwen2.5-7b-sft")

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
      "instruction": "把空调温度调到 24 度",
      "expected_output": "{\"tool\": \"ac_control\", \"params\": {\"temperature\": 24}}",
      "category": "basic"
    },
    {
      "instruction": "我有点冷",
      "expected_output": "{\"tool\": \"ac_control\", \"params\": {\"action\": \"increase\"}}",
      "category": "fuzzy"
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

1. **数据质量优先**：高质量数据比大量数据更重要
2. **工具契约明确**：定义清楚工具的输入输出格式
3. **评测闭环**：建立完整的评测与回流机制

### 5.2 下一步

1. 扩展更多工具集
2. 优化数据构造方法
3. 建立持续评测机制