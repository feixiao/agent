"""实战案例 2 自动评测脚本：对比微调前后 JSON 合法率与字段准确率。"""

from __future__ import annotations

import argparse
import json
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class EvalMetrics:
    total: int
    valid_json: int
    category_ok: int
    urgency_ok: int
    order_id_ok: int
    need_human_ok: int
    exact_match: int
    bad_cases: list[dict[str, Any]]

    def to_dict(self) -> dict[str, Any]:
        denom = self.total or 1
        return {
            "total": self.total,
            "valid_json": self.valid_json,
            "valid_json_rate": round(self.valid_json / denom, 4),
            "category_ok": self.category_ok,
            "category_rate": round(self.category_ok / denom, 4),
            "urgency_ok": self.urgency_ok,
            "urgency_rate": round(self.urgency_ok / denom, 4),
            "order_id_ok": self.order_id_ok,
            "order_id_rate": round(self.order_id_ok / denom, 4),
            "need_human_ok": self.need_human_ok,
            "need_human_rate": round(self.need_human_ok / denom, 4),
            "exact_match": self.exact_match,
            "exact_match_rate": round(self.exact_match / denom, 4),
            "bad_cases": self.bad_cases,
        }


def parse_strict_json_object(raw_output: str) -> dict[str, Any] | None:
    """严格解析纯 JSON 对象：带 Markdown 代码块或前后废话一律判失败。"""
    text = raw_output.strip()
    if not text.startswith("{") or not text.endswith("}"):
        return None
    try:
        parsed = json.loads(text)
    except json.JSONDecodeError:
        return None
    return parsed if isinstance(parsed, dict) else None


def evaluate_predictions(
    rows: list[dict[str, Any]],
    predict_fn: Callable[[list[dict[str, str]]], str],
) -> EvalMetrics:
    """对测试集逐条推理并统计各项硬指标（纯逻辑函数，便于单测）。"""
    total = len(rows)
    valid_json = 0
    category_ok = 0
    urgency_ok = 0
    order_id_ok = 0
    need_human_ok = 0
    exact_match = 0
    bad_cases: list[dict[str, Any]] = []

    for idx, row in enumerate(rows):
        msgs = row["messages"][:2]
        gold = json.loads(row["messages"][2]["content"])
        raw_out = predict_fn(msgs)
        pred = parse_strict_json_object(raw_out)

        if pred is None:
            bad_cases.append(
                {
                    "index": idx,
                    "input": msgs[1]["content"],
                    "gold": gold,
                    "raw_output": raw_out,
                    "reason": "invalid_json",
                }
            )
            continue

        valid_json += 1
        c = pred.get("category") == gold["category"]
        u = pred.get("urgency") == gold["urgency"]
        o = pred.get("order_id") == gold["order_id"]
        h = (
            isinstance(pred.get("need_human"), bool)
            and pred.get("need_human") == gold["need_human"]
        )

        category_ok += int(c)
        urgency_ok += int(u)
        order_id_ok += int(o)
        need_human_ok += int(h)

        if c and u and o and h:
            exact_match += 1
        else:
            bad_cases.append(
                {
                    "index": idx,
                    "input": msgs[1]["content"],
                    "gold": gold,
                    "pred": pred,
                    "reason": "field_mismatch",
                }
            )

    return EvalMetrics(
        total=total,
        valid_json=valid_json,
        category_ok=category_ok,
        urgency_ok=urgency_ok,
        order_id_ok=order_id_ok,
        need_human_ok=need_human_ok,
        exact_match=exact_match,
        bad_cases=bad_cases,
    )


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    with path.open("r", encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def build_mlx_predictor(
    model_name: str,
    adapter_path: str | None,
    max_tokens: int = 128,
) -> Callable[[list[dict[str, str]]], str]:
    try:
        from mlx_lm import generate, load
        from mlx_lm.sample_utils import make_sampler
    except ImportError as exc:
        raise SystemExit(
            '未检测到 mlx-lm，请先安装：pip install -U "mlx-lm[train]"'
        ) from exc

    model, tokenizer = load(model_name, adapter_path=adapter_path)
    sampler = make_sampler(temp=0.0)

    def _predict(msgs: list[dict[str, str]]) -> str:
        prompt = tokenizer.apply_chat_template(
            msgs, tokenize=False, add_generation_prompt=True
        )
        return generate(
            model,
            tokenizer,
            prompt=prompt,
            max_tokens=max_tokens,
            sampler=sampler,
            verbose=False,
        )

    return _predict


def print_report(label: str, metrics: EvalMetrics) -> None:
    d = metrics.to_dict()
    total = d["total"]
    print(f"\n===== 评测结果 ({label}) =====")
    print(f"样本总数        : {total}")
    print(f"纯 JSON 合法率   : {d['valid_json']}/{total} ({d['valid_json_rate']:.1%})")
    print(f"分类准确率      : {d['category_ok']}/{total} ({d['category_rate']:.1%})")
    print(f"紧急度准确率    : {d['urgency_ok']}/{total} ({d['urgency_rate']:.1%})")
    print(f"订单号准确率    : {d['order_id_ok']}/{total} ({d['order_id_rate']:.1%})")
    print(f"转人工判断准确率 : {d['need_human_ok']}/{total} ({d['need_human_rate']:.1%})")
    print(f"全字段完全一致   : {d['exact_match']}/{total} ({d['exact_match_rate']:.1%})")

    if metrics.bad_cases:
        print("\n--- 前 3 条错题示例 ---")
        for item in metrics.bad_cases[:3]:
            print(f"[{item['index']}] 输入: {item['input']}")
            print(f"    标准: {item['gold']}")
            actual = item.get("pred", item.get("raw_output"))
            print(f"    预测: {actual}")


def main() -> None:
    default_test = Path(__file__).resolve().parent / "case2_data" / "test.jsonl"
    parser = argparse.ArgumentParser(description="实战案例 2 中文工单 JSON 自动评测")
    parser.add_argument("--model", default="mlx-community/Qwen2.5-3B-Instruct-4bit")
    parser.add_argument("--adapter-path", default=None)
    parser.add_argument("--test-file", type=Path, default=default_test)
    parser.add_argument("--max-samples", type=int, default=None)
    parser.add_argument("--json-out", type=Path, default=None)
    args = parser.parse_args()

    rows = load_jsonl(args.test_file)
    if args.max_samples is not None:
        rows = rows[: args.max_samples]

    predict_fn = build_mlx_predictor(args.model, args.adapter_path)
    metrics = evaluate_predictions(rows, predict_fn)

    label = args.adapter_path or "未微调 Baseline"
    print_report(label, metrics)

    if args.json_out is not None:
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "label": label,
            "model": args.model,
            "adapter_path": args.adapter_path,
            "metrics": metrics.to_dict(),
        }
        args.json_out.write_text(
            json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        print(f"\n评测报告已写入: {args.json_out}")


if __name__ == "__main__":
    main()
