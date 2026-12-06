"""Deterministic regression tests for the Harvard CS2680 extension suite (`experiments/cs2680-mads`)."""

from __future__ import annotations

import importlib.util
import sys
import unittest
from pathlib import Path

CS2680_ROOT = Path(__file__).resolve().parents[2] / "experiments" / "cs2680-mads"


def _load_module(name: str, file_path: Path):
    spec = importlib.util.spec_from_file_location(name, file_path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


class TestCS2680MadsExtension(unittest.TestCase):
    """Covers pure-stdlib invariants across mads/, a1_lens/, a4_serve/, and repo hygiene."""

    @classmethod
    def setUpClass(cls) -> None:
        if str(CS2680_ROOT) not in sys.path:
            sys.path.insert(0, str(CS2680_ROOT))

    def test_no_course_pdfs_vendored(self) -> None:
        """Course PDFs stay in upstream feixiao/cs2680-harvard due to instructor license."""
        pdfs = sorted(p.relative_to(CS2680_ROOT).as_posix() for p in CS2680_ROOT.rglob("*.pdf"))
        self.assertEqual(pdfs, [], f"Unexpected course PDFs vendored: {pdfs}")

    def test_mads_full_stack_deterministic_and_beats_naive(self) -> None:
        from mads import AgentConfig, baseline_config, make_tasks, run_workload

        m1, _ = run_workload(make_tasks(16, seed=42), baseline_config())
        m2, _ = run_workload(make_tasks(16, seed=42), baseline_config())

        self.assertEqual(m1["tasks_completed"], 16)
        self.assertEqual(m1["e2e_latency_s"], m2["e2e_latency_s"])
        self.assertEqual(m1["total_cost_usd"], m2["total_cost_usd"])
        self.assertEqual(m1["total_tokens"], m2["total_tokens"])
        self.assertEqual(m1["cache_hit_rate"], m2["cache_hit_rate"])
        self.assertGreater(m1["cache_hit_rate"], 0.5)

        naive, _ = run_workload(make_tasks(16, seed=42), AgentConfig())
        self.assertEqual(naive["tasks_completed"], 16)
        self.assertLess(m1["e2e_latency_s"] * 10, naive["e2e_latency_s"])
        self.assertLess(m1["total_cost_usd"] * 10, naive["total_cost_usd"])

    def test_a1_lens_cost_accounting_never_fabricates(self) -> None:
        lens_cost = _load_module("cs2680_lens_cost", CS2680_ROOT / "a1_lens" / "lens_cost.py")

        usage = {
            "input_tokens": 1000,
            "output_tokens": 500,
            "cache_read_input_tokens": 2000,
            "cache_creation_input_tokens": 1000,
        }
        cost, unknown, is_local, matched, tokens = lens_cost.cost_for_usage(
            usage, "claude-sonnet-4-5-20250929"
        )
        self.assertFalse(unknown)
        self.assertFalse(is_local)
        self.assertEqual(matched, "claude-sonnet-4-5")
        self.assertGreater(cost, 0.0)
        self.assertEqual(tokens["cache_read"], 2000.0)

        local_cost, local_unknown, local_flag, _, _ = lens_cost.cost_for_usage(
            usage, "lmstudio/qwen3.8-27b-splash"
        )
        self.assertEqual(local_cost, 0.0)
        self.assertTrue(local_flag)
        self.assertTrue(local_unknown)

        unk_cost, unk_flag, unk_local, _, _ = lens_cost.cost_for_usage(
            usage, "mystery-vendor/nonexistent-model-999"
        )
        self.assertEqual(unk_cost, 0.0)
        self.assertTrue(unk_flag)
        self.assertFalse(unk_local)

    def test_a4_paged_kv_cache_prefix_match_and_lru_eviction(self) -> None:
        kv_mod = _load_module("cs2680_a4_kv_cache", CS2680_ROOT / "a4_serve" / "kv_cache.py")
        cache = kv_mod.PagedKVCache(max_blocks=4, block_size=16)

        prefix = list(range(1, 17))
        seq_a = prefix + list(range(101, 117))
        seq_b = prefix + list(range(201, 217))
        unrelated = list(range(500, 532))

        self.assertEqual(cache.match_prefix(seq_a), 0)
        cache.register(seq_a)
        self.assertEqual(cache.match_prefix(seq_a), 32)
        self.assertEqual(cache.match_prefix(seq_b), 16)
        self.assertEqual(cache.match_prefix(unrelated), 0)

        # LRU eviction with max_blocks=2
        small = kv_mod.PagedKVCache(max_blocks=2, block_size=16)
        b1 = list(range(1, 17))
        b2 = list(range(101, 117))
        b3 = list(range(201, 217))
        small.register(b1)
        small.register(b2)
        # Touch b1 so b2 becomes least-recently-used
        self.assertEqual(small.match_prefix(b1), 16)
        small.register(b3)
        self.assertEqual(small.match_prefix(b1), 16)
        self.assertEqual(small.match_prefix(b3), 16)
        self.assertEqual(small.match_prefix(b2), 0)


if __name__ == "__main__":
    unittest.main()
