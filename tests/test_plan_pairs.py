import tempfile
import unittest
from pathlib import Path

from navguard.analytics import direct_regular_gap
from navguard.warehouse import Warehouse


class PlanPairTests(unittest.TestCase):
    def test_matching_dates_and_unambiguous_pair_are_required(self):
        with tempfile.TemporaryDirectory() as root:
            db = Warehouse(Path(root) / "pairs.db", backend="sqlite")
            common = dict(
                base_fund_name="example",
                fund_house="Example AMC",
                category="Equity",
                as_of="2026-11-28",
                horizon_days=30,
                eligible=1,
                trust_score=100,
                history_fingerprint="dates-a",
                window_start="2026-10-29",
                window_end="2026-11-28",
            )
            db.insert(
                "analytics_metrics",
                [
                    dict(common, scheme_code="1", plan_type="Direct", period_return=0.05),
                    dict(common, scheme_code="2", plan_type="Regular", period_return=0.04),
                ],
            )
            self.assertAlmostEqual(direct_regular_gap(db)[0]["period_return_gap"], 0.01)
            db.execute("update analytics_metrics set history_fingerprint='dates-b' where scheme_code='2'")
            self.assertEqual(direct_regular_gap(db), [])
            db.execute("update analytics_metrics set history_fingerprint='dates-a'")
            db.insert(
                "analytics_metrics", [dict(common, scheme_code="3", plan_type="Regular", period_return=0.03)]
            )
            self.assertEqual(direct_regular_gap(db), [])
            db.close()
