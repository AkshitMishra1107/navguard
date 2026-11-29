import tempfile
import unittest
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from navguard.capture import capture_bytes
from navguard.catalog import build_bundle, build_site
from navguard.demo import sample
from navguard.pipeline import process_capture
from navguard.warehouse import Warehouse


class CatalogTests(unittest.TestCase):
    def test_live_values_and_raw_paths_are_excluded(self):
        with tempfile.TemporaryDirectory() as root:
            db = Warehouse(Path(root) / "test.db", backend="sqlite")
            at = datetime(2026, 11, 28, 18, tzinfo=timezone.utc)
            metadata = capture_bytes(
                sample(date(2026, 11, 28)).encode(), Path(root), fetched_at=at, source_kind="live"
            )
            process_capture(db, metadata, processed_at=at + timedelta(seconds=1))
            bundle = build_bundle(db)
            self.assertEqual(bundle["mode"], "live")
            self.assertEqual(bundle["history"], [])
            self.assertEqual(bundle["metrics"], [])
            self.assertNotIn("raw_path", bundle["latest"])
            self.assertTrue(all("evidence" not in i for i in bundle["incidents"]))
            self.assertTrue(all("mismatches" not in row["detail"] for row in bundle["reconciliation"]))
            path = build_site(db, Path(root) / "public")
            self.assertTrue(path.exists())
            self.assertTrue((path.parent / "assets/app.js").exists())
            self.assertNotIn(metadata["raw_path"], path.read_text(encoding="utf-8"))
            architecture = (path.parent / "docs/architecture.html").read_text(encoding="utf-8")
            self.assertIn("<h1>Architecture</h1>", architecture)
            self.assertTrue((path.parent / "docs/incidents/drill-01.html").exists())
            db.close()
