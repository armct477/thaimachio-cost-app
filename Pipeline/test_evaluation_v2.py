"""Offline tests for the V2 evaluation metrics. Runs without the private database or the rest of the app:
python Engineering/Source/test_evaluation_v2.py"""
import sys, types, unittest
from unittest.mock import patch

if "pricing" not in sys.modules:                      # stand-alone run: stub the app module
    sys.modules["pricing"] = types.SimpleNamespace(jobs=lambda: [], recommend=None)
import evaluation, pricing


class Metrics(unittest.TestCase):
    def test_summary_keeps_v1_keys_and_adds_tail_and_direction(self):
        s = evaluation.summarize([-.30, -.10, 0, .05, .20])
        self.assertEqual(s["n"], 5)
        self.assertAlmostEqual(s["median"], .10)
        self.assertAlmostEqual(s["within10"], .6)
        self.assertAlmostEqual(s["within20"], .8)
        self.assertAlmostEqual(s["p90"], .26)
        self.assertAlmostEqual(s["under"], .4)
        self.assertAlmostEqual(s["bias"], 0)

    def test_paired_gap_interval_and_win_rate(self):
        a = [.05, -.05, .10, -.10] * 25
        b = [.20, -.30, .05, -.25] * 25
        p = evaluation.paired(a, b, boot=300)
        self.assertAlmostEqual(p["gap_pp"], .225 - .075)
        self.assertAlmostEqual(p["relative"], (.225 - .075) / .225)
        self.assertLessEqual(p["gap_ci"][0], p["gap_pp"])
        self.assertGreaterEqual(p["gap_ci"][1], p["gap_pp"])
        self.assertAlmostEqual(p["win_rate"], .75)
        self.assertEqual(evaluation.paired(a, b, boot=300), p)          # seeded, reproducible

    def test_forward_only_and_three_methods(self):
        rows = [dict(month=m, order_qty=10, garment_type="tee", main_code="X", sleeve="Short", decoration="none",
                     customer="A", total_cost=8, price=pr) for m, pr in
                [("2026-01", 10), ("2026-02", 12), ("2026-02", 8), ("2026-03", 10)]]
        rec = lambda **k: dict(price=11, cost=8, comparable_price=9)
        with patch.object(pricing, "recommend", side_effect=rec) as m:
            d = evaluation.evaluate(rows, boot=50)
        self.assertEqual([len(c.kwargs["prior_jobs"]) for c in m.call_args_list], [1, 1, 3])
        self.assertEqual(d["model"]["n"], d["baseline"]["n"])
        self.assertEqual(d["model"]["n"], d["comparable"]["n"])
        self.assertEqual(d["eligible"], 3)
        self.assertEqual(d["skipped"], 0)
        self.assertIn("vs_comparable", d)
        self.assertEqual(d["segments"], [])                             # fewer than 20 orders: no segment

    def test_no_price_is_counted_as_skipped(self):
        rows = [dict(month=m, order_qty=10, garment_type="tee", main_code="X", sleeve="Short", decoration="none",
                     customer="A", total_cost=8, price=10) for m in ("2026-01", "2026-02")]
        with patch.object(pricing, "recommend", return_value=dict(price=None)):
            d = evaluation.evaluate(rows, boot=10)
        self.assertEqual((d["eligible"], d["skipped"], d["model"]["n"]), (1, 1, 0))


if __name__ == "__main__":
    unittest.main(verbosity=2)
