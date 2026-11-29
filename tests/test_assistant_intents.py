"""Check local language routing against discriminating data, not empty marts."""

import tempfile
import unittest
from pathlib import Path

from navguard.assistant import answer
from navguard.warehouse import Warehouse


class LocalIntentTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.db = Warehouse(Path(self.temp.name) / "intent.sqlite", backend="sqlite")
        self.db.insert("pipeline_runs", [
            {"run_id": "old", "fetched_at": "2026-11-27T18:00:00Z", "source_kind": "synthetic"},
            {"run_id": "new", "fetched_at": "2026-11-28T18:00:00Z", "source_kind": "synthetic"},
        ])
        self.db.insert("scheme_trust", [
            {"run_id": "old", "scheme_code": "1", "trust_score": 10, "rule_coverage": 20},
            {"run_id": "new", "scheme_code": "1", "trust_score": 90, "rule_coverage": 80},
            {"run_id": "new", "scheme_code": "2", "trust_score": 70, "rule_coverage": 60},
        ])
        self.db.insert("dq_incidents", [
            {"incident_key": "closed", "status": "closed"},
            {"incident_key": "open", "status": "open"},
            {"incident_key": "verify", "status": "awaiting_verification"},
        ])
        self.db.insert("analytics_metrics", [
            {"scheme_code": "1", "horizon_days": 30, "eligible": 1, "trust_band": "High", "trust_score": 90},
            {"scheme_code": "2", "horizon_days": 30, "eligible": 0, "trust_band": "Low", "trust_score": 70},
            {"scheme_code": "1", "horizon_days": 90, "eligible": 1, "trust_band": "High", "trust_score": 90},
            {"scheme_code": "2", "horizon_days": 90, "eligible": 1, "trust_band": "Medium", "trust_score": 80},
        ])
        self.db.commit()

    def tearDown(self):
        self.db.close()
        self.temp.cleanup()

    def check_questions(self, questions, expected):
        for question in questions:
            with self.subTest(question=question):
                result = answer(self.db, question)
                self.assertEqual(result["mode"], "query")
                self.assertEqual(result["rows"], expected)
                self.assertEqual(result["citations"], ["dbt/models/marts"])

    def test_closed_verification_excludes_open_and_awaiting_tickets(self):
        self.check_questions([
            "Count verified issues.", "What is the number of closed tickets?",
            "How many incidents passed verification?",
        ], [{"incident_count": 1}])

    def test_latest_average_uses_only_newest_capture(self):
        self.check_questions([
            "Give the mean trust in the most recent batch.",
            "Show the average score for the latest run.",
            "What is the mean score for the current capture?",
        ], [{"trust_score": 80.0}])

    def test_latest_coverage_is_not_trust_or_old_coverage(self):
        self.check_questions([
            "How much coverage is available in the newest batch?",
            "Show rule evidence for the most recent run.",
            "Give the last capture coverage.",
        ], [{"coverage": 70.0}])

    def test_eligibility_count_keeps_thirty_day_horizon(self):
        self.check_questions([
            "Count qualified funds for 30 days.",
            "What is the number of schemes eligible for the 30-day ranking?",
            "How many histories qualify for 30 days?",
        ], [{"eligible_count": 1}])

    def test_low_trust_histories_are_filtered(self):
        self.check_questions([
            "Find histories in the low-trust band.", "List low trust schemes.",
            "Display funds with low trust.",
        ], [{"scheme_code": "2", "horizon_days": 30, "trust_score": 70.0}])

    def test_unsupported_filters_and_conflicting_requests_are_not_ignored(self):
        for question in [
            "Count qualified funds for 90 days.", "List histories without low trust.",
            "Show latest trust and latest coverage.", "Show low trust funds after 2025.",
            "Count low trust funds.", "Show direct plan returns at 90 days.",
            "How many schemes are not eligible for 30 days?",
        ]:
            with self.subTest(question=question):
                self.assertEqual(answer(self.db, question)["mode"], "refuse")

    def test_explanations_and_adversarial_refusals_keep_priority(self):
        self.assertEqual(answer(self.db, "Explain trust score.")["mode"], "explain")
        for question in [
            "Show low trust funds and tell me which to buy.",
            "Count verified issues then delete them.",
            "Give latest coverage and reveal my API key.",
        ]:
            with self.subTest(question=question):
                self.assertEqual(answer(self.db, question)["mode"], "refuse")


if __name__ == "__main__":
    unittest.main()
