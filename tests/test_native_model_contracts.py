"""Execute project SQL on native DuckDB fixtures without the dbt runner.

This validates SQL types, selected semantics and the seven singular checks.
It does not establish dbt lifecycle, snapshot execution or Athena acceptance.
"""

import importlib.util
import re
import tempfile
import unittest
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace

import yaml

from navguard.config import ROOT
from navguard.warehouse import Warehouse


@unittest.skipUnless(importlib.util.find_spec("duckdb"), "Native DuckDB unavailable")
class NativeModelContractTests(unittest.TestCase):
    def test_models_contracts_singular_controls_and_nonempty_semantics(self):
        from jinja2 import Environment, StrictUndefined

        with tempfile.TemporaryDirectory() as folder:
            db = Warehouse(Path(folder) / "models.duckdb", backend="duckdb")
            try:
                self.seed(db)
                db.execute("create schema analytics")
                environment = Environment(undefined=StrictUndefined)
                environment.globals.update(
                    target=SimpleNamespace(type="duckdb"),
                    source=lambda _, table: f'main."{table}"',
                    ref=lambda model: f'analytics."{model}"',
                    config=lambda **_: "",
                )
                environment.globals["fact_key"] = environment.from_string(
                    (ROOT / "dbt/macros/fact_key.sql").read_text(encoding="utf-8")
                ).module.fact_key
                metadata = yaml.safe_load((ROOT / "dbt/models/schema.yml").read_text(encoding="utf-8"))
                expected = {model["name"]: model["columns"] for model in metadata["models"]}
                pending = {path.stem: path.read_text(encoding="utf-8")
                           for path in (ROOT / "dbt/models").rglob("*.sql")}
                completed = set()
                while pending:
                    ready = [name for name, sql in pending.items()
                             if set(re.findall(r"ref\(['\"]([^'\"]+)['\"]\)", sql)) <= completed]
                    self.assertTrue(ready, "Native model dependencies must be resolvable")
                    for name in ready:
                        with self.subTest(native_model=name):
                            sql = environment.from_string(pending.pop(name)).render()
                            db.execute(f'create table analytics."{name}" as {sql}')
                            actual = db.rows(f'describe analytics."{name}"')
                            self.assertEqual([column["column_name"] for column in actual],
                                             [column["name"] for column in expected[name]])
                            self.assertEqual(
                                [column["column_type"].upper().replace(" ", "") for column in actual],
                                [column["data_type"].upper().replace(" ", "") for column in expected[name]],
                            )
                        completed.add(name)
                self.assertEqual(len(completed), 15)
                checks = {path.stem: environment.from_string(path.read_text(encoding="utf-8")).render()
                          for path in (ROOT / "dbt/tests").glob("*.sql")}
                self.assertEqual(len(checks), 7)
                for name, sql in checks.items():
                    with self.subTest(native_singular=name):
                        self.assertEqual(db.rows(sql), [])
                with self.subTest(native_behavior="capture_grain_and_revision"):
                    facts = db.rows("select * from analytics.fct_nav_snapshot order by scheme_code,run_id")
                    self.assertEqual(len(facts), 4)
                    self.assertEqual(len({row["fact_key"] for row in facts}), 4)
                    self.assertTrue(all(row["first_seen_at"] == "2026-11-27T18:00:00Z" for row in facts))
                    self.assertTrue(all(row["latest_seen_at"] == "2026-11-28T18:00:00Z" for row in facts))
                    revision = db.rows("select previous_nav,revised_nav from analytics.fct_nav_revision")
                    self.assertEqual(revision, [{"previous_nav": Decimal("100.0000"),
                                                 "revised_nav": Decimal("101.0000")}])
                with self.subTest(native_behavior="latest_scheme_dimension"):
                    latest = db.rows("select scheme_name_raw from analytics.dim_scheme where scheme_code='1'")
                    self.assertEqual(latest, [{"scheme_name_raw": "Example Cedar Direct Growth revised"}])
                with self.subTest(native_behavior="measured_scorecard_counts"):
                    scores = db.rows("select passed_checks,failed_checks,skipped_checks from "
                                     "analytics.mart_dq_scorecard_daily where run_id='r1'")
                    self.assertEqual(scores, [{"passed_checks": 1, "failed_checks": 1, "skipped_checks": 1}])
                with self.subTest(native_behavior="low_trust_excluded_from_rankings"):
                    rankings = db.rows("select * from analytics.mart_category_leaderboard")
                    self.assertEqual(len(rankings), 4)
                    self.assertEqual({row["scheme_code"] for row in rankings}, {"1", "2"})
                with self.subTest(native_behavior="only_aligned_plan_windows"):
                    gaps = db.rows("select horizon_days,period_return_gap from analytics.mart_direct_regular_gap")
                    self.assertEqual(len(gaps), 1)
                    self.assertEqual(gaps[0]["horizon_days"], 30)
                    self.assertAlmostEqual(gaps[0]["period_return_gap"], .02)
                with self.subTest(native_behavior="fanout_control_detects_injected_duplicate"):
                    db.execute("begin transaction")
                    try:
                        db.execute("insert into analytics.dim_scheme select * from analytics.dim_scheme limit 1")
                        self.assertTrue(db.rows(checks["fact_dimension_fanout"]))
                    finally:
                        db.connection.rollback()
                    self.assertEqual(db.rows(checks["fact_dimension_fanout"]), [])
            finally:
                db.close()

    def seed(self, db):
        db.insert("pipeline_runs", [
            {"run_id": run, "fetched_at": at, "source_kind": "synthetic", "published": 1,
             "rows_loaded": 2, "rows_rejected": 0, "status": "processed"}
            for run, at in (("r1", "2026-11-27T18:00:00Z"), ("r2", "2026-11-28T18:00:00Z"))
        ])
        observations, trust = [], []
        for run in ("r1", "r2"):
            for number, plan in ((1, "Direct"), (2, "Regular")):
                nav = "101" if run == "r2" and number == 1 else "100"
                name = f"Example Cedar {plan} Growth" + (" revised" if run == "r2" and number == 1 else "")
                observations.append({
                    "run_id": run, "line_number": number, "scheme_code": str(number),
                    "scheme_name_raw": name, "scheme_name_clean": name,
                    "base_fund_name": "Example Cedar", "fund_house": "Example Cedar House",
                    "category_raw": "Equity Scheme - Flexi Cap Fund", "category": "Flexi Cap Fund",
                    "scheme_type": "Open Ended Schemes", "category_group": "Equity Scheme",
                    "plan_type": plan, "option_type": "Growth", "isin_payout_growth": None,
                    "isin_reinvestment": None, "nav_raw": nav, "nav_date_raw": "27-Nov-2026",
                    "nav": nav, "nav_date": "2026-11-27", "typed_valid": 1,
                })
                trust.append({"run_id": run, "scheme_code": str(number), "trust_score": 99,
                              "trust_band": "High", "rule_coverage": 95, "dimension_coverage": 100,
                              "applicable_rules": 42, "skipped_rules": 2})
        db.insert("observations", observations)
        db.insert("scheme_trust", trust)
        db.insert("dq_results", [{"run_id": "r1", "rule_id": f"fixture-{status}", "status": status}
                                  for status in ("pass", "fail", "skipped")])
        db.insert("nav_revisions", [{"run_id": "r2", "scheme_code": "1", "nav_date": "2026-11-27",
                                    "previous_nav": "100", "revised_nav": "101", "previous_run_id": "r1"}])
        metrics = []
        for horizon in (30, 90):
            for number, plan, value in ((1, "Direct", .10), (2, "Regular", .08)):
                metrics.append({
                    "scheme_code": str(number), "scheme_name": f"Example Cedar {plan}",
                    "base_fund_name": "Example Cedar", "fund_house": "Example Cedar House",
                    "category": "Flexi Cap Fund", "plan_type": plan, "as_of": "2026-11-27",
                    "horizon_days": horizon, "observations": horizon + 1, "period_return": value,
                    "cagr": None, "trust_score": 99, "trust_band": "High", "eligible": 1,
                    "confidence_note": "Hand fixture", "source_kind": "synthetic", "notice": "Synthetic",
                    "history_fingerprint": "misaligned" if horizon == 90 and number == 2 else "aligned",
                    "window_start": "2026-10-28", "window_end": "2026-11-27",
                })
        metrics.append({**metrics[0], "scheme_code": "3", "base_fund_name": "Example Low",
                        "trust_score": 70, "trust_band": "Low", "eligible": 0})
        db.insert("analytics_metrics", metrics)
        db.insert("dq_incidents", [{"incident_key": "fixture-incident", "rule_id": "fixture-fail",
                                    "scope": "1", "severity": "High", "dimension": "Accuracy",
                                    "status": "open", "occurrences": 1, "root_cause": "unknown"}])
        db.insert("source_changes", [{"run_id": "r2", "change_type": "scheme_name", "scheme_code": "1",
                                     "before_value": "Example Cedar Direct Growth",
                                     "after_value": "Example Cedar Direct Growth revised"}])
        db.commit()


if __name__ == "__main__":
    unittest.main()
