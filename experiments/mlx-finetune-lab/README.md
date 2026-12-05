# MLX 微调小白实战配套代码（Mac Studio M4 Max）

本目录是教程 [docs/training/LLM_FINETUNING_BEGINNER_GUIDE.md](../../docs/training/LLM_FINETUNING_BEGINNER_GUIDE.md) 的开箱即用配套脚本，所有数据生成、训练配置、自动评测和一键验收脚本均已就绪。

## 目录内容

| 文件 | 用途 |
| :--- | :--- |
| `case1_make_data.py` | 生成实战案例 1 数据集（极简毒舌代码评审员，30 条：22 训练 / 4 验证 / 4 测试） |
| `case1_config.yaml` | 实战案例 1 的 `mlx-lm` LoRA 配置文件 |
| `case2_make_data.py` | 生成实战案例 2 数据集（中文口语化工单 → 严格 JSON，240 条：180 / 30 / 30） |
| `case2_config.yaml` | 实战案例 2 的 `mlx-lm` LoRA 配置文件 |
| `case2_eval.py` | 实战案例 2 自动评测脚本（输出纯 JSON 合法率、各字段准确率、全字段一致率与 JSON 报告） |
| `run_acceptance.sh` | 一键验收脚本（支持 `preflight` / `case1` / `case2` / `all`） |

## 快速验收步骤

### 0. 准备 `mlx-lm`（仅首次需要）

```bash
pip install -U "mlx-lm[train]"
# 国内如下载模型慢，可启用镜像：
export HF_ENDPOINT=https://hf-mirror.com
```

### 1. 无模型预检（秒级，验证数据生成 + 配置文件 + 评测逻辑）

```bash
cd experiments/mlx-finetune-lab
./run_acceptance.sh preflight
```

### 2. 一键验收实战案例 1（风格微调，约 1 分钟）

```bash
./run_acceptance.sh case1
```

会依次自动执行：**未微调 Baseline 输出 → LoRA 训练 → 挂载 Adapter 对比输出**。

### 3. 一键验收实战案例 2（工单严格 JSON + 自动评测，约 2 分钟）

```bash
./run_acceptance.sh case2
```

会依次自动执行：**Baseline 评测 → LoRA 训练 → 微调后复测涨点 → 通用问答防退化体检**，并把前后评测结果保存到 `outputs/case2_baseline_eval.json` 与 `outputs/case2_sft_eval.json`。

### 4. 想换 7B 模型直接对比？

```bash
MODEL=mlx-community/Qwen2.5-7B-Instruct-4bit ./run_acceptance.sh case2
```
