# 评测集建设与 badcase 归因

> **学习目标**：掌握评测集建设方法与 badcase 归因流程，能够独立构建完整的评测与回流机制。

---

## 一、评测集建设

### 1.1 评测集构成

#### 基础能力评测

评估模型的通用指令遵循能力。

**示例**：
```json
{
  "prompt": "把空调温度调到 24 度",
  "expected_output": "{\"tool\": \"ac_control\", \"params\": {\"temperature\": 24}}",
  "category": "basic"
}
```

#### 领域能力评测

评估模型在特定领域的能力。

**示例**：
```json
{
  "prompt": "我有点冷",
  "expected_output": "{\"tool\": \"ac_control\", \"params\": {\"action\": \"increase\"}}",
  "category": "domain"
}
```

#### 边界能力评测

评估模型在边界情况下的表现。

**示例**：
```json
{
  "prompt": "把空调温度调到 100 度",
  "expected_output": "{\"tool\": \"ac_control\", \"params\": {\"temperature\": 30}}",
  "category": "boundary"
}
```

### 1.2 评测集格式

标准评测集格式：

```json
{
  "eval_samples": [
    {
      "prompt": "用户输入",
      "expected_output": "期望输出",
      "category": "basic|domain|boundary",
      "difficulty": "easy|medium|hard",
      "tags": ["tag1", "tag2"]
    }
  ]
}
```

### 1.3 评测集建设流程

```
需求分析 ──► 场景定义
              │
              ▼
        [ 数据收集 ]
              │
              ▼
        [ 数据标注 ]
              │
              ▼
        [ 数据校验 ]
              │
              ▼
        [ 数据入库 ]
```

---

## 二、评测指标

### 2.1 任务成功率

```python
def compute_task_success_rate(eval_data):
    """计算任务成功率"""
    correct = 0
    total = len(eval_data)
    
    for sample in eval_data:
        prompt = sample["prompt"]
        expected = sample["expected_output"]
        
        # 生成回答
        response = generate_response(prompt)
        
        # 判断是否正确
        if compare(response, expected):
            correct += 1
    
    return correct / total
```

### 2.2 工具调用准确率

```python
def compute_tool_call_accuracy(eval_data):
    """计算工具调用准确率"""
    correct = 0
    total = len(eval_data)
    
    for sample in eval_data:
        prompt = sample["prompt"]
        tools = sample.get("tools", [])
        
        # 生成回答
        response = generate_response(prompt)
        
        # 判断工具调用是否正确
        if compare_tool_call(response, tools):
            correct += 1
    
    return correct / total
```

### 2.3 误控率

```python
def compute_false_control_rate(eval_data):
    """计算误控率"""
    false_control = 0
    total = len(eval_data)
    
    for sample in eval_data:
        prompt = sample["prompt"]
        response = generate_response(prompt)
        
        # 判断是否误控
        if should_false_control(response, sample):
            false_control += 1
    
    return false_control / total
```

---

## 三、badcase 归因

### 3.1 badcase 分类

#### 数据问题

- **缺数据**：需要某类数据的样本不足
- **数据错误**：数据标注或内容有误
- **数据偏差**：数据分布不均衡

#### 模型问题

- **能力不足**：模型不具备某类能力
- **过拟合**：模型过度拟合某个模式
- **欠拟合**：模型训练不充分

#### 推理问题

- **参数设置**：推理参数设置不当
- **提示词问题**：提示词设计不合理
- **上下文限制**：上下文长度受限

### 3.2 归因流程

```
发现 badcase ──► 问题分类
                  │
                  ▼
            [ 数据问题 ] ──► 补充数据
                              │
                              ▼
                        [ 模型问题 ] ──► 调整训练
                                          │
                                          ▼
                                    [ 推理问题 ] ──► 优化参数
                                                      │
                                                      ▼
                                                [ 重新训练 ]
```

### 3.3 归因工具

```python
def attribute_badcase(response, expected, prompt):
    """归因 badcase"""
    problems = []
    
    # 检查数据问题
    if not has_sufficient_data(prompt, expected):
        problems.append("数据不足")
    
    # 检查模型问题
    if not model_knows(prompt, expected):
        problems.append("模型能力不足")
    
    # 检查推理问题
    if not reasonable(response):
        problems.append("推理参数不当")
    
    return problems
```

---

## 四、回流机制

### 4.1 回流流程

```
发现 badcase ──► 归因分析
                  │
                  ▼
            [ 补充数据 ]
                  │
                  ▼
            [ 重新训练 ]
                  │
                  ▼
            [ 评测验证 ]
```

### 4.2 回流优先级

| 问题类型 | 优先级 | 处理方式 |
|---|---|---|
| 数据不足 | P0 | 补充数据 |
| 模型能力不足 | P1 | 调整训练 |
| 推理参数不当 | P2 | 优化参数 |

### 4.3 回流记录

```python
def log_backflow(sample, reason, handled):
    """记录回流"""
    log_entry = {
        "timestamp": datetime.now().isoformat(),
        "sample": sample,
        "reason": reason,
        "handled": handled
    }
    
    with open("backflow_log.json", "a") as f:
        f.write(json.dumps(log_entry) + "\n")
```

---

## 五、总结

### 5.1 核心要点

1. **评测集质量优先**：高质量评测集比大量评测集更重要
2. **归因准确**：准确归因才能精准优化
3. **闭环迭代**：建立完整的评测与回流机制

### 5.2 下一步

1. 扩展更多评测场景
2. 优化归因方法
3. 建立持续评测机制