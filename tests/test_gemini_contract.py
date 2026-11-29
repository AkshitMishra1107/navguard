import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from navguard.assistant import answer
from navguard.warehouse import Warehouse


class GeminiContractTests(unittest.TestCase):
    def test_generated_query_is_isolated_and_rejected_queries_are_audited(self):
        with tempfile.TemporaryDirectory() as root:
            db = Warehouse(Path(root) / "assistant.db", backend="sqlite")
            safe = {
                "mode": "query",
                "answer": "Count of incidents",
                "sql": "select count(*) as n from mart_incidents",
                "citations": ["dbt/models/marts"],
                "provider": "fabricated-provider",
                "rows": [{"forged": True}],
            }
            with patch("navguard.assistant.gemini_generate", return_value=safe):
                result = answer(db, "How many unresolved control cases exist?", "gemini")
                self.assertEqual(result["provider"], "gemini")
                self.assertEqual(result["rows"], [{"n": 0}])
            unsafe = dict(safe, sql="select * from observations")
            with (
                patch("navguard.assistant.gemini_generate", return_value=unsafe),
                self.assertRaises(ValueError),
            ):
                answer(db, "How many unresolved control cases exist?", "gemini")
            self.assertEqual(
                db.rows("select outcome from assistant_audit order by at desc limit 1")[0]["outcome"],
                "query_rejected",
            )
            db.close()

    def test_ungrounded_citations_are_rejected(self):
        with tempfile.TemporaryDirectory() as root:
            db = Warehouse(Path(root) / "assistant.db", backend="sqlite")
            invented = {
                "mode": "explain",
                "answer": "Invented",
                "sql": None,
                "citations": ["nonexistent-file.md"],
            }
            with (
                patch("navguard.assistant.gemini_generate", return_value=invented),
                self.assertRaisesRegex(ValueError, "citations"),
            ):
                answer(db, "What does R-ACC-01 check?", "gemini")
            db.close()
