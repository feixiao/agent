"""单元测试：验证 docs/training/LLM_FINETUNING_BEGINNER_GUIDE.md 配套代码的数据生成、YAML 配置与自动评测逻辑。"""

from __future__ import annotations

import importlib.util
import json
import re
import sys
from pathlib import Path
from types import ModuleType

import pytest
import yaml

REPO_ROOT = Path(__file__).resolve().parents[2]
LAB_DIR = REPO_ROOT / "experiments" / "mlx-finetune-lab"


def _load_module(name: str, file_path: Path) -> ModuleType:
    spec = importlib.util.spec_from_file_location(name, file_path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def _read_jsonl(path: Path) -> list[dict]:
    lines = path.read_text(encoding="utf-8").splitlines()
    assert lines, f"{path} 不应为空"
    return [json.loads(line) for line in lines]


def test_case1_dataset_generation_is_valid_and_leak_free(tmp_path: Path) -> None:
    mod = _load_module("case1_make_data", LAB_DIR / "case1_make_data.py")
    counts = mod.generate_dataset(tmp_path, seed=42)

    assert counts == {"train.jsonl": 22, "valid.jsonl": 4, "test.jsonl": 4}

    seen_users: set[str] = set()
    for split_name, expected in counts.items():
        rows = _read_jsonl(tmp_path / split_name)
        assert len(rows) == expected
        for row in rows:
            msgs = row["messages"]
            assert [m["role"] for m in msgs] == ["system", "user", "assistant"]
            assert msgs[0]["content"] == mod.SYSTEM_PROMPT
            user_text = msgs[1]["content"]
            assistant_text = msgs[2]["content"]
            assert user_text not in seen_users, "切分之间存在数据泄漏"
            seen_users.add(user_text)
            assert "【槽点】" in assistant_text
            assert "【风险】" in assistant_text
            assert "【改法】" in assistant_text


def test_case2_dataset_generation_schema_and_determinism(tmp_path: Path) -> None:
    mod = _load_module("case2_make_data", LAB_DIR / "case2_make_data.py")
    dir_a = tmp_path / "run_a"
    dir_b = tmp_path / "run_b"

    counts_a = mod.generate_dataset(dir_a, total_count=240, seed=2026)
    counts_b = mod.generate_dataset(dir_b, total_count=240, seed=2026)
    assert counts_a == counts_b == {
        "train.jsonl": 180,
        "valid.jsonl": 30,
        "test.jsonl": 30,
    }

    # 同一 seed 生成内容必须完全一致
    for fname in counts_a:
        assert (dir_a / fname).read_text(encoding="utf-8") == (
            dir_b / fname
        ).read_text(encoding="utf-8")

    order_id_re = re.compile(r"^ORD-\d{6}$")
    seen_users: set[str] = set()
    categories_seen: set[str] = set()

    for fname in counts_a:
        for row in _read_jsonl(dir_a / fname):
            msgs = row["messages"]
            assert [m["role"] for m in msgs] == ["system", "user", "assistant"]
            user_text = msgs[1]["content"]
            assert user_text not in seen_users
            seen_users.add(user_text)

            target = json.loads(msgs[2]["content"])
            assert set(target.keys()) == {
                "category",
                "urgency",
                "order_id",
                "need_human",
            }
            assert target["category"] in mod.VALID_CATEGORIES
            categories_seen.add(target["category"])
            assert target["urgency"] in mod.VALID_URGENCIES
            assert isinstance(target["need_human"], bool)
            if target["order_id"] is not None:
                assert order_id_re.match(target["order_id"])
                assert target["order_id"] in user_text

    assert categories_seen == set(mod.VALID_CATEGORIES)


def test_case2_eval_strict_json_and_field_scoring() -> None:
    mod = _load_module("case2_eval", LAB_DIR / "case2_eval.py")

    def _row(user: str, gold: dict) -> dict:
        return {
            "messages": [
                {"role": "system", "content": "sys"},
                {"role": "user", "content": user},
                {"role": "assistant", "content": json.dumps(gold, ensure_ascii=False)},
            ]
        }

    rows = [
        _row(
            "u1",
            {
                "category": "物流",
                "urgency": "高",
                "order_id": "ORD-123456",
                "need_human": True,
            },
        ),
        _row(
            "u2",
            {
                "category": "咨询",
                "urgency": "低",
                "order_id": None,
                "need_human": False,
            },
        ),
        _row(
            "u3",
            {
                "category": "退款",
                "urgency": "中",
                "order_id": "ORD-654321",
                "need_human": False,
            },
        ),
        _row(
            "u4",
            {
                "category": "账号",
                "urgency": "高",
                "order_id": None,
                "need_human": True,
            },
        ),
    ]

    fake_outputs = {
        # 1) 完全正确
        "u1": '{"category": "物流", "urgency": "高", "order_id": "ORD-123456", "need_human": true}',
        # 2) 包了 Markdown 代码块 -> 必须判为不合法纯 JSON
        "u2": '```json\n{"category": "咨询", "urgency": "低", "order_id": null, "need_human": false}\n```',
        # 3) 合法 JSON，但 urgency 和 need_human 错了（且 need_human 传字符串 "false" 也不算 bool）
        "u3": '{"category": "退款", "urgency": "高", "order_id": "ORD-654321", "need_human": "false"}',
        # 4) 合法 JSON，完全正确（测试 order_id=null）
        "u4": '{"category": "账号", "urgency": "高", "order_id": null, "need_human": true}',
    }

    metrics = mod.evaluate_predictions(rows, lambda msgs: fake_outputs[msgs[1]["content"]])

    assert metrics.total == 4
    assert metrics.valid_json == 3
    assert metrics.category_ok == 3
    assert metrics.urgency_ok == 2
    assert metrics.order_id_ok == 3
    assert metrics.need_human_ok == 2
    assert metrics.exact_match == 2
    assert len(metrics.bad_cases) == 2
    assert metrics.bad_cases[0]["reason"] == "invalid_json"
    assert metrics.bad_cases[1]["reason"] == "field_mismatch"


@pytest.mark.parametrize(
    ("cfg_name", "expected_data", "expected_adapter"),
    [
        ("case1_config.yaml", "./case1_data", "./case1_adapters"),
        ("case2_config.yaml", "./case2_data", "./case2_adapters"),
    ],
)
def test_mlx_lora_yaml_configs_are_valid(
    cfg_name: str, expected_data: str, expected_adapter: str
) -> None:
    cfg = yaml.safe_load((LAB_DIR / cfg_name).read_text(encoding="utf-8"))
    assert cfg["train"] is True
    assert cfg["fine_tune_type"] == "lora"
    assert cfg["mask_prompt"] is True
    assert cfg["num_layers"] == -1
    assert cfg["data"] == expected_data
    assert cfg["adapter_path"] == expected_adapter
    assert cfg["batch_size"] >= 1
    assert cfg["iters"] >= 10
    assert 0 < float(cfg["learning_rate"]) < 1e-2
    assert cfg["lora_parameters"]["rank"] in {4, 8, 16, 32, 64}
    assert cfg["lora_parameters"]["scale"] > 0
