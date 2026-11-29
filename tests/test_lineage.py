import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

from navguard.capture import capture_bytes
from navguard.demo import sample
from navguard.lineage import trace_nav
from navguard.pipeline import process_capture
from navguard.presentation import content_digests
from navguard.warehouse import Warehouse


class NavLineageTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.db = Warehouse(self.root / "trace.sqlite", backend="sqlite")
        self.at = datetime(2026, 11, 28, 18, tzinfo=timezone.utc)
        self.clean = sample(self.at.date())
        self.original_nav = next(line for line in self.clean.splitlines() if line.startswith("900001;")).split(";")[-2]

    def tearDown(self):
        self.db.close()
        self.temp.cleanup()

    def capture(self, value, hour):
        at = self.at + timedelta(hours=hour)
        body = self.clean.replace(self.original_nav, value, 1).encode()
        metadata = capture_bytes(body, self.root, fetched_at=at)
        return process_capture(self.db, metadata, processed_at=at + timedelta(seconds=1))

    def test_correction_and_as_of_view_use_only_evidence_available_then(self):
        first = self.capture("100.0000", 0)
        second = self.capture("101.0000", 1)
        current = trace_nav(self.db, "900001", "2026-11-28")
        self.assertEqual(current["latest_published_history"]["run_id"], second["run_id"])
        self.assertEqual(current["latest_published_history"]["delta_from_previous_published"], "1.0000")
        self.assertEqual(len(current["revisions"]), 1)
        earlier = trace_nav(self.db, "900001", "2026-11-28", as_of="2026-11-28T23:45:00+05:30")
        self.assertEqual(earlier["capture_rows"], 1)
        self.assertEqual(earlier["latest_published_history"]["run_id"], first["run_id"])
        self.assertEqual(earlier["revisions"], [])
        self.assertNotIn(second["run_id"], str(earlier))
        pending = trace_nav(self.db, "900001", "2026-11-28", as_of="2026-11-28T18:00:00.500000Z")
        self.assertFalse(pending["found"])
        self.assertIsNone(pending["latest_file_publication"])

    def test_invalid_later_value_cannot_replace_the_published_history(self):
        self.capture("100.0000", 0)
        good = self.capture("101.0000", 1)
        self.capture("-10.0000", 2)
        result = trace_nav(self.db, "900001", "2026-11-28")
        self.assertEqual(result["latest_published_history"]["run_id"], good["run_id"])
        self.assertFalse(result["versions"][-1]["row_accepted"])
        self.assertIn("R-VAL-01", [row["rule_id"] for row in result["versions"][-1]["failed_controls"]])
        self.assertNotIn("raw_path", str(result))

    def test_unpublished_capture_and_file_controls_remain_visible(self):
        good = self.capture("100.0000", 0)
        blocked = self.capture("102.0000", 1)
        self.db.execute("update pipeline_runs set published=0,status='quarantined' where run_id=?", [blocked["run_id"]])
        self.db.insert("dq_results", [{"run_id": blocked["run_id"], "rule_id": "R-STR-01", "scope": "file",
                                       "status": "fail", "severity": "Critical", "dimension": "validity"}])
        self.db.commit()
        result = trace_nav(self.db, "900001", "2026-11-28", limit=1)
        self.assertTrue(result["history_truncated"])
        self.assertEqual(result["latest_published_history"]["run_id"], good["run_id"])
        self.assertEqual(result["latest_file_publication"]["published"], 0)
        self.assertFalse(result["versions"][-1]["history_eligible"])
        self.assertIn("R-STR-01", [row["rule_id"] for row in result["versions"][-1]["failed_controls"]])

    def test_trace_is_read_only_and_validates_inputs(self):
        self.capture("100.0000", 0)
        before = content_digests(self.db)
        trace_nav(self.db, "900001", "2026-11-28")
        self.assertEqual(content_digests(self.db), before)
        for arguments in (("900001' OR 1=1", "2026-11-28", None),
                          ("900001", "not-a-date", None), ("900001", "2026-11-28", "2026-11-28T18:00:00")):
            with self.subTest(arguments=arguments), self.assertRaises(ValueError):
                trace_nav(self.db, arguments[0], arguments[1], as_of=arguments[2])

    def test_no_match_is_explicit_and_does_not_invent_evidence(self):
        result = trace_nav(self.db, "900001", "2026-11-28")
        self.assertFalse(result["found"])
        self.assertIsNone(result["latest_published_history"])
        self.assertEqual(result["versions"], [])
