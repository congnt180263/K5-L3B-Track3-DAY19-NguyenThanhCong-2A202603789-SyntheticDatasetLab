"""Unit tests cho BudgetEnv và verifier."""

from __future__ import annotations

import json
import unittest

from src.env import CATEGORIES, BudgetEnv


class TestBudgetEnvAndVerifier(unittest.TestCase):
    def test_reset_is_deterministic(self) -> None:
        env1 = BudgetEnv()
        env2 = BudgetEnv()
        t1 = env1.reset(42)
        t2 = env2.reset(42)
        self.assertEqual(t1, t2)
        self.assertEqual(env1.ref_solution, env2.ref_solution)

    def test_ref_solution_passes_100_seeds(self) -> None:
        env = BudgetEnv()
        for seed in range(100):
            env.reset(seed)
            assert env.ref_solution is not None
            res = env.step(json.dumps(env.ref_solution))
            self.assertTrue(res["passed"], f"Seed {seed} failed: {res['reasons']}")
            self.assertEqual(res["status"], "PASS")

    def test_rejects_bad_types_and_missing_keys(self) -> None:
        env = BudgetEnv()
        env.reset(7)
        assert env.ref_solution is not None

        # Thiếu key
        missing = dict(env.ref_solution)
        del missing["giai_tri"]
        res = env.step(missing)
        self.assertFalse(res["passed"])
        self.assertIn("Thiếu danh mục", res["reasons"][0])

        # Bool thay cho int
        bool_val = dict(env.ref_solution)
        bool_val["giai_tri"] = True  # type: ignore[assignment]
        res = env.step(bool_val)
        self.assertFalse(res["passed"])
        self.assertIn("số nguyên", res["reasons"][0])

        # Số âm
        neg = dict(env.ref_solution)
        neg["giai_tri"] = -100
        neg["tiet_kiem"] += 100
        res = env.step(neg)
        self.assertFalse(res["passed"])
        self.assertIn("không được âm", res["reasons"][0])

        # Không chia hết cho 100
        odd = dict(env.ref_solution)
        odd["an_uong"] += 50
        odd["tiet_kiem"] -= 50
        res = env.step(odd)
        self.assertFalse(res["passed"])
        self.assertIn("bội số của 100", res["reasons"][0])

    def test_rejects_sum_mismatch(self) -> None:
        env = BudgetEnv()
        env.reset(10)
        assert env.ref_solution is not None
        bad = dict(env.ref_solution)
        bad["tiet_kiem"] += 100
        res = env.step(bad)
        self.assertFalse(res["passed"])
        self.assertTrue(any("exact_sum" in r for r in res["reasons"]))

    def test_rejects_duplicate_json_keys(self) -> None:
        env = BudgetEnv()
        env.reset(42)
        assert env.ref_solution is not None
        dup_raw = '{"nha_o": 999999, ' + json.dumps(env.ref_solution)[1:]
        res = env.step(dup_raw)
        self.assertFalse(res["passed"])
        self.assertIn("lặp", res["reasons"][0])


if __name__ == "__main__":
    unittest.main()
