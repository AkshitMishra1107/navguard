import json
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

from navguard.capture import capture_bytes
from navguard.demo import sample
from navguard.pipeline import heartbeat, process_capture
from navguard.warehouse import Warehouse


class PipelineTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.db = Warehouse(self.root / "test.db", backend="sqlite")
        self.at = datetime(2026, 11, 27, 18, tzinfo=timezone.utc)

    def tearDown(self):
        self.db.close()
        self.temp.cleanup()

    def run_file(self, body, at=None):
        at = at or self.at
        metadata = capture_bytes(body, self.root, fetched_at=at)
        return metadata, process_capture(self.db, metadata, processed_at=at + timedelta(seconds=1))

    def test_idempotent_capture_replay_and_accounting(self):
        body = sample(self.at.date()).encode()
        metadata, run = self.run_file(body)
        repeated = process_capture(self.db, metadata)
        self.assertEqual(run["run_id"], repeated["run_id"])
        self.assertEqual(self.db.rows("select count(*) as n from observations")[0]["n"], 12)
        self.assertEqual(Path(metadata["raw_path"]).read_bytes(), body)
        self.assertEqual(run["status"], "success")
        self.assertEqual(
            run["nonblank_lines"],
            run["header_lines"] + run["heading_lines"] + run["rows_loaded"] + run["rows_rejected"],
        )
        self.assertTrue(Path(metadata["raw_path"]).with_suffix(".json").exists())

    def test_raw_mutation_is_detected(self):
        metadata = capture_bytes(sample(self.at.date()).encode(), self.root, fetched_at=self.at)
        Path(metadata["raw_path"]).write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError, "checksum"):
            process_capture(self.db, metadata)

    def test_critical_gate_and_transaction_failure(self):
        metadata, run = self.run_file(b"not a NAV file")
        self.assertEqual(run["published"], 0)
        self.assertEqual(run["status"], "quarantined")
        self.assertTrue(self.db.rows("select * from dq_incidents where severity='Critical'"))
        metadata = capture_bytes(b"\xff", self.root, fetched_at=self.at + timedelta(days=1))
        with self.assertRaises(UnicodeDecodeError):
            process_capture(self.db, metadata)
        self.assertEqual(
            self.db.rows("select status from pipeline_runs where run_id=?", [metadata["run_id"]])[0][
                "status"
            ],
            "failed",
        )

    def test_revision_scd_and_three_pass_incident_closure(self):
        body = sample(self.at.date())
        self.run_file(body.encode())
        # Select actual scheme row, not the category/fund-house heading.
        row = next(line for line in body.splitlines() if line.startswith("900001;"))
        first_nav = row.split(";")[-2]
        revised = body.replace(first_nav, "101.0000", 1)
        self.run_file(revised.encode(), self.at + timedelta(hours=1))
        self.assertEqual(len(self.db.rows("select * from nav_revisions")), 1)
        incident = self.db.rows("select * from dq_incidents where rule_id='R-ACC-01'")[0]
        self.assertEqual(incident["status"], "open")
        for day in range(1, 4):
            self.run_file(
                sample((self.at + timedelta(days=day)).date(), day).encode(), self.at + timedelta(days=day)
            )
        # New dates have no same-date reference, so R-ACC-01 is skipped and must not auto-close.
        incident = self.db.rows("select * from dq_incidents where rule_id='R-ACC-01'")[0]
        self.assertEqual(incident["pass_streak"], 0)
        self.assertEqual(incident["status"], "open")
        history = self.db.rows("select * from scheme_history where scheme_code='900001'")
        self.assertEqual(len(history), 1)
        self.assertEqual(json.loads(history[0]["attributes"])["plan_type"], "Direct")

    def test_no_synthetic_live_reliability_claim(self):
        self.run_file(sample(self.at.date()).encode())
        self.assertFalse(heartbeat(self.db, self.at)["healthy"])

    def test_history_selects_latest_date_once_per_scheme_in_a_capture(self):
        body = sample(self.at.date())
        row = next(line for line in body.splitlines() if line.startswith('900012;'))
        extra = row.replace(self.at.strftime('%d-%b-%Y'),
                            (self.at - timedelta(days=1)).strftime('%d-%b-%Y'))
        self.run_file((body + extra + '\n').encode())
        history = self.db.rows("select * from scheme_history where scheme_code='900012' and is_current=1")
        self.assertEqual(len(history), 1)
        self.assertEqual(len(self.db.rows('select * from scheme_history where is_current=1')), 12)


if __name__ == "__main__":
    unittest.main()
