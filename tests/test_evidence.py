import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

from navguard.evidence import ledger
from navguard.pipeline import record_capture_failure
from navguard.warehouse import Warehouse


class EvidenceTests(unittest.TestCase):
    def test_failed_capture_and_late_replay_do_not_make_a_success_streak(self):
        with tempfile.TemporaryDirectory() as root:
            db = Warehouse(Path(root) / "test.db", backend="sqlite")
            at = datetime(2026, 11, 27, 18, tzinfo=timezone.utc)
            run_id = record_capture_failure(db, error="TimeoutError", at=at, trigger_kind="scheduled")
            record_capture_failure(db, error="TimeoutError", at=at, run_id=run_id)
            self.assertEqual(len(db.rows("select * from pipeline_runs")), 1)
            self.assertEqual(ledger(db)["longest_unattended_live_days"], 0)
            db.insert(
                "pipeline_runs",
                [
                    {
                        "run_id": "late",
                        "fetched_at": at.isoformat(),
                        "finished_at": (at + timedelta(days=3)).isoformat(),
                        "status": "success",
                        "source_kind": "live",
                        "trigger_kind": "scheduled",
                    }
                ],
            )
            self.assertEqual(ledger(db)["longest_unattended_live_days"], 0)
            db.execute(
                "update pipeline_runs set finished_at=? where run_id='late'",
                [(at + timedelta(minutes=3)).isoformat()],
            )
            self.assertEqual(ledger(db)["longest_unattended_live_days"], 1)
            db.close()
