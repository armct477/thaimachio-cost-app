"""Offline tests. Run python Pipeline/test_project2.py from the project folder."""
import unittest
from unittest.mock import patch
import os, tempfile
import app, config, review_queue, export_check, evaluation, pricing
from types import SimpleNamespace


class Checks(unittest.TestCase):
    def setUp(self):
        self.pg = dict(w=[16.5, 13.5], nt=30, stack_conf={1:(.6, ""), 2:(.9, "")}, nt_conf=0,
                       book=1, no=2, code="sample", p=1, sizes=[], mark=2, plies_total=20, pcs=40)
        self.orders = [dict(pd="TEST", source="sample.pdf", pages=[self.pg], inputs={}, rm=[])]

    def test_matching_total_does_not_clear_low_confidence(self):
        with tempfile.TemporaryDirectory() as d, patch.object(config,"QUEUE_FILE",os.path.join(d,"q.json")), \
             patch.object(review_queue,"SNIPS",d), patch.object(review_queue,"load_all",return_value=self.orders), \
             patch.object(review_queue.S,"snip_for",return_value=None), patch.object(config,"load_settings",return_value={}):
            q = review_queue.build()
            self.assertEqual(["stack","nt"], [i["kind"] for i in q["items"]])
            self.assertEqual(1, q["trusted_not_reviewed"])

    def test_block_unreviewed(self):
        for status in ("pending","skipped"):
            check=export_check.inspect(dict(items=[dict(status=status)]), self.orders)
            self.assertTrue(export_check.problem(check,check["token"]))

    def test_matched_pilot(self):
        from score_pilot import score, METHODS, FIELDS
        rows = [dict(zip(FIELDS, ["X", method, 5, 3, 4, 1, 2, 3, 0, 100, 110])) for method in METHODS]
        self.assertAlmostEqual(score(rows)["agent"]["median_abs_cogs_error"],.1)
        self.assertEqual(score(rows)["vision"]["final_accuracy"],.8)
        with self.assertRaises(ValueError):
            score(rows[:-1])
        rows[0]["fields"] = 6
        with self.assertRaises(ValueError):
            score(rows)

    def test_clean(self):
        self.assertFalse(export_check.problem(export_check.inspect(dict(items=[]),self.orders),""))

    def test_confirmation_bound_to_snapshot(self):
        self.pg.update(pcs=41,nt=29)
        q=dict(items=[])
        a=export_check.inspect(q,self.orders)
        self.assertEqual(2,len(a["notes"]))
        self.assertTrue(export_check.problem(a,""))
        self.assertFalse(export_check.problem(a,a["token"]))
        self.pg["nt"]=28
        self.assertTrue(export_check.problem(export_check.inspect(q,self.orders),a["token"]))

    def test_server_rejects_skips(self):
        stub=SimpleNamespace(_send=lambda code,result:code)
        with patch.object(export_check,"preflight",return_value=dict(pending=1,notes=[],token="")), patch.object(app,"_start") as start:
            self.assertEqual(app.H._post(stub,"/api/finalize",{}),409)
            start.assert_not_called()

    def test_past_only(self):
        rows=[dict(month=m,order_qty=10,garment_type="tee",main_code="X",sleeve="Short",decoration="none",
                   customer="A",total_cost=8,price=10,body_fabric_price=10000) for m in ["2026-01","2026-02","2026-02","2026-03"]]
        with patch.object(pricing,"recommend",return_value=dict(price=10,cost=8)) as rec:
            report=evaluation.evaluate(rows)
            self.assertEqual([len(c.kwargs["prior_jobs"]) for c in rec.call_args_list],[1,1,3])
            self.assertTrue(all("fabric_price_override" not in c.kwargs for c in rec.call_args_list))
            self.assertEqual(report["model"]["median"],0)

    def test_no_live_lookup_in_forward_test(self):
        if not os.path.exists(pricing.history.DB_PATH):
            self.skipTest("Demo history missing")
        with patch.object(pricing,"fabric_price",side_effect=AssertionError("live price lookup")):
            d=evaluation.evaluate()
        self.assertGreater(d["model"]["n"],0)
        self.assertEqual(d["model"]["n"],d["baseline"]["n"])


if __name__=="__main__":
    unittest.main(verbosity=2)
