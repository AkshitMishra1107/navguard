import json
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from unittest.mock import patch

from navguard.capture import capture_bytes
from navguard.demo import sample
from navguard.warehouse import Warehouse

_spec = spec_from_file_location("process_cloud", Path(__file__).resolve().parents[1] / "scripts/process_cloud.py")
processor = module_from_spec(_spec)
_spec.loader.exec_module(processor)
process_cloud = processor.process_cloud


class ProcessCloudTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name) / "data" / "live"
        self.root.mkdir(parents=True)
        self.db = Warehouse(self.root / "navguard.duckdb", backend="sqlite")
        self.at = datetime(2026, 12, 2, 1, tzinfo=timezone.utc)

    def tearDown(self):
        self.db.close()
        self.temp.cleanup()

    def capture(self, body: bytes, at: datetime):
        return capture_bytes(
            body,
            self.root,
            fetched_at=at,
            source_kind="live",
            url="https://portal.amfiindia.com/spages/NAVAll.txt",
            trigger_kind="scheduled",
        )

    def run_cloud(self, at):
        with patch.object(processor, "refresh_analytics"):
            return process_cloud(self.root, self.db, now=at)

    def test_failed_capture_is_persisted_and_does_not_block_a_later_capture(self):
        failed_at = self.at
        failed = self.capture(b"\xff", failed_at)

        first = self.run_cloud(failed_at + timedelta(minutes=2))

        stored_failure = self.db.rows(
            "select status from pipeline_runs where run_id=?", [failed["run_id"]]
        )[0]
        self.assertEqual(stored_failure["status"], "failed")
        self.assertEqual(first["latest_run_status"], "failed")
        self.assertEqual(first["error_count"], 1)
        self.assertFalse(first["heartbeat_advanced"])
        self.assertFalse((self.root / "heartbeat.json").exists())

        recovered_at = failed_at + timedelta(hours=1)
        recovered = self.capture(sample(recovered_at.date()).encode(), recovered_at)
        recovered_summary = self.run_cloud(recovered_at + timedelta(minutes=2))

        statuses = self.db.rows(
            "select run_id,status from pipeline_runs where run_id in (?,?)",
            [failed["run_id"], recovered["run_id"]],
        )
        self.assertEqual({row["run_id"]: row["status"] for row in statuses}, {
            failed["run_id"]: "failed",
            recovered["run_id"]: "success",
        })
        self.assertTrue(recovered_summary["healthy"])
        self.assertEqual(recovered_summary["latest_run_status"], "success")
        self.assertTrue(recovered_summary["heartbeat_advanced"])
        heartbeat_doc = json.loads((self.root / "heartbeat.json").read_text(encoding="utf-8"))
        self.assertEqual(heartbeat_doc["fetched_at"], recovered["fetched_at"])
        self.assertFalse(recovered_summary["downstream_checks_verified"])

    def test_new_quarantined_run_removes_an_old_healthy_heartbeat_candidate(self):
        self.capture(sample(self.at.date()).encode(), self.at)
        initial = self.run_cloud(self.at + timedelta(minutes=2))
        self.assertTrue(initial["heartbeat_advanced"])
        self.assertTrue((self.root / "heartbeat.json").exists())

        later = self.at + timedelta(hours=1)
        bad = self.capture(b"not a NAV file", later)
        summary = self.run_cloud(later + timedelta(minutes=2))

        self.assertEqual(summary["latest_run_id"], bad["run_id"])
        self.assertEqual(summary["latest_run_status"], "quarantined")
        self.assertTrue(summary["source_freshness"]["healthy"])
        self.assertFalse(summary["healthy"])
        self.assertFalse(summary["heartbeat_advanced"])
        self.assertFalse((self.root / "heartbeat.json").exists())

    def test_replay_of_existing_failed_sidecars_does_not_reopen_failed_run(self):
        failed = self.capture(b"\xff", self.at)
        first = self.run_cloud(self.at + timedelta(minutes=1))
        self.assertEqual(first["latest_run_status"], "failed")

        replay = self.run_cloud(self.at + timedelta(minutes=2))

        self.assertEqual(replay["latest_run_id"], failed["run_id"])
        self.assertEqual(replay["latest_run_status"], "failed")
        self.assertFalse(replay["healthy"])
        self.assertFalse(replay["heartbeat_advanced"])
        self.assertEqual(
            self.db.rows("select count(*) as n from pipeline_runs where run_id=?", [failed["run_id"]])[0]["n"],
            1,
        )

    def test_raw_capture_without_sidecar_is_reported_and_cannot_advance_heartbeat(self):
        self.capture(sample(self.at.date()).encode(), self.at)
        initial = self.run_cloud(self.at + timedelta(minutes=2))
        self.assertTrue(initial["heartbeat_advanced"])

        orphan = self.root / "raw" / "amfi" / "navall" / f"dt={self.at.date()}" / "orphan.txt"
        orphan.write_bytes(b"capture was stored but metadata write failed")
        summary = self.run_cloud(self.at + timedelta(minutes=3))

        self.assertFalse(summary["healthy"])
        self.assertFalse(summary["heartbeat_advanced"])
        self.assertEqual(summary["error_count"], 1)
        self.assertEqual(summary["processing_errors"][0]["error_type"], "MissingCaptureMetadata")
        self.assertFalse((self.root / "heartbeat.json").exists())

    def test_checksum_failure_before_insert_is_recorded_and_not_retried_forever(self):
        broken = self.capture(sample(self.at.date()).encode(), self.at)
        Path(broken["raw_path"]).write_bytes(b"changed after capture")
        result = self.run_cloud(self.at + timedelta(minutes=1))
        self.assertEqual(result["latest_run_status"], "failed")
        self.assertEqual(self.db.rows("select status from pipeline_runs where run_id=?", [broken["run_id"]])[0]["status"], "failed")
        later = self.at + timedelta(hours=1)
        self.capture(sample(later.date()).encode(), later)
        recovered = self.run_cloud(later + timedelta(minutes=1))
        self.assertTrue(recovered["healthy"])
        self.assertEqual(recovered["processing_errors"], [])


if __name__ == "__main__":
    unittest.main()
