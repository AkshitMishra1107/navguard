import importlib.util
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

from navguard.capture import capture_bytes
from navguard.cloud import export_athena
from navguard.demo import sample
from navguard.pipeline import process_capture
from navguard.warehouse import Warehouse


@unittest.skipUnless(
    importlib.util.find_spec("duckdb"), "DuckDB not installed; network package installation unavailable"
)
class DuckDBTests(unittest.TestCase):
    def test_duckdb_pipeline_and_partitioned_parquet_roundtrip(self):
        with tempfile.TemporaryDirectory() as root:
            db = Warehouse(Path(root) / "test.duckdb", backend="duckdb")
            at = datetime(2026, 11, 28, 18, tzinfo=timezone.utc)
            metadata = capture_bytes(sample(at.date()).encode(), Path(root), fetched_at=at)
            process_capture(db, metadata, processed_at=at + timedelta(seconds=1))
            export_athena(db, Path(root) / "exports")
            path = str(Path(root) / "exports/observations/dt=2026-11-28/data.parquet").replace("'", "''")
            rows = db.rows(f"select count(*) as n from read_parquet('{path}')")
            self.assertEqual(rows[0]["n"], 12)
            db.close()
