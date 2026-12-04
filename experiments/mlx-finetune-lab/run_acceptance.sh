#!/usr/bin/env bash
set -euo pipefail

# 大模型微调小白实战一键验收脚本（Mac Studio M4 Max / Apple Silicon）
# 用法：
#   ./run_acceptance.sh preflight   # 仅生成两份数据集 + 跑单元测试（无需下载模型）
#   ./run_acceptance.sh case1       # 实战案例 1：Baseline -> LoRA 训练 -> 风格对比验收
#   ./run_acceptance.sh case2       # 实战案例 2：Baseline 评测 -> LoRA 训练 -> 复测涨点 + 防退化检查
#   ./run_acceptance.sh all         # 依次跑完 preflight + case1 + case2

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/../.." && pwd)"
PYTHON_BIN="${PYTHON_BIN:-python3}"
MODEL="${MODEL:-mlx-community/Qwen2.5-3B-Instruct-4bit}"
MODE="${1:-preflight}"

cd "${SCRIPT_DIR}"

check_mlx() {
  if ! "${PYTHON_BIN}" -c "import mlx_lm" >/dev/null 2>&1; then
    echo "错误：当前 Python (${PYTHON_BIN}) 未安装 mlx-lm。"
    echo '请先执行：pip install -U "mlx-lm[train]"'
    echo "（如国内下载模型慢，可先执行：export HF_ENDPOINT=https://hf-mirror.com）"
    exit 1
  fi
}

run_preflight() {
  echo "=== [Preflight] 生成 Case 1 & Case 2 数据集 ==="
  "${PYTHON_BIN}" "${SCRIPT_DIR}/case1_make_data.py"
  "${PYTHON_BIN}" "${SCRIPT_DIR}/case2_make_data.py"

  echo "=== [Preflight] 运行单元测试验证数据格式、YAML 配置与评测逻辑 ==="
  (cd "${REPO_ROOT}" && "${PYTHON_BIN}" -m pytest -q tests/unit/test_mlx_finetune_lab.py)

  echo "=== [Preflight] 检查 mlx-lm 安装状态 ==="
  if "${PYTHON_BIN}" -c "import mlx_lm; print('mlx-lm 版本:', mlx_lm.__version__)" 2>/dev/null; then
    echo "mlx-lm 已就绪，可直接执行 ./run_acceptance.sh case1 或 case2"
  else
    echo '提示：尚未安装 mlx-lm，明天验收前执行：pip install -U "mlx-lm[train]"'
  fi
}

run_case1() {
  check_mlx
  "${PYTHON_BIN}" "${SCRIPT_DIR}/case1_make_data.py"

  local test_prompt="def get_user(id): return db.execute('SELECT * FROM user WHERE id=' + str(id))"
  local sys_prompt="你是极简代码评审员，请评审用户的代码片段。"

  echo "=== [Case 1] 1/3 未微调 Baseline 输出 ==="
  "${PYTHON_BIN}" -m mlx_lm generate \
    --model "${MODEL}" \
    --system-prompt "${sys_prompt}" \
    --prompt "${test_prompt}" \
    --max-tokens 160 \
    --temp 0.0

  echo "=== [Case 1] 2/3 开始 LoRA 微调 (case1_config.yaml) ==="
  "${PYTHON_BIN}" -m mlx_lm lora -c "${SCRIPT_DIR}/case1_config.yaml" --model "${MODEL}"

  echo "=== [Case 1] 3/3 微调后挂载 Adapter 输出 ==="
  "${PYTHON_BIN}" -m mlx_lm generate \
    --model "${MODEL}" \
    --adapter-path "${SCRIPT_DIR}/case1_adapters" \
    --system-prompt "${sys_prompt}" \
    --prompt "${test_prompt}" \
    --max-tokens 160 \
    --temp 0.0
}

run_case2() {
  check_mlx
  "${PYTHON_BIN}" "${SCRIPT_DIR}/case2_make_data.py"
  mkdir -p "${SCRIPT_DIR}/outputs"

  echo "=== [Case 2] 1/4 评测未微调 Baseline ==="
  "${PYTHON_BIN}" "${SCRIPT_DIR}/case2_eval.py" \
    --model "${MODEL}" \
    --json-out "${SCRIPT_DIR}/outputs/case2_baseline_eval.json"

  echo "=== [Case 2] 2/4 开始 LoRA 微调 (case2_config.yaml) ==="
  "${PYTHON_BIN}" -m mlx_lm lora -c "${SCRIPT_DIR}/case2_config.yaml" --model "${MODEL}"

  echo "=== [Case 2] 3/4 评测微调后效果 ==="
  "${PYTHON_BIN}" "${SCRIPT_DIR}/case2_eval.py" \
    --model "${MODEL}" \
    --adapter-path "${SCRIPT_DIR}/case2_adapters" \
    --json-out "${SCRIPT_DIR}/outputs/case2_sft_eval.json"

  echo "=== [Case 2] 4/4 通用能力防退化体检 ==="
  "${PYTHON_BIN}" -m mlx_lm generate \
    --model "${MODEL}" \
    --adapter-path "${SCRIPT_DIR}/case2_adapters" \
    --prompt "番茄炒蛋先炒蛋还是先炒番茄？用两句话回答。" \
    --max-tokens 120 \
    --temp 0.2
}

case "${MODE}" in
  preflight)
    run_preflight
    ;;
  case1)
    run_case1
    ;;
  case2)
    run_case2
    ;;
  all)
    run_preflight
    run_case1
    run_case2
    ;;
  *)
    echo "未知模式: ${MODE}"
    echo "支持: preflight | case1 | case2 | all"
    exit 2
    ;;
esac
