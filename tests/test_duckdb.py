import importlib.util
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

from navguard.capture import capture_bytes
from navguard.cloud import export_athena
from navguard.demo import sample
from navguard.pipeline import process_capture
from navguard.presentation import content_digests
from navguard.transfer import export_tables, restore_tables
from navguard.warehouse import Warehouse


@unittest.skipUnless(
    importlib.util.find_spec("duckdb"), "DuckDB not installed; network package installation unavailable"
)
class DuckDBTests(unittest.TestCase):
    def test_bulk_insert_is_atomic_on_duplicate_and_preserves_values(self):
        import duckdb

        with tempfile.TemporaryDirectory() as folder:
            db = Warehouse(Path(folder) / 'bulk.duckdb', backend='duckdb')
            try:
                with self.assertRaises(duckdb.ConstraintException):
                    db.insert('incident_events', [{'event_id': 'duplicate'}, {'event_id': 'duplicate'}])
                self.assertEqual(db.rows('select count(*) as n from incident_events')[0]['n'], 0)
                records = [{'event_id': str(i), 'detail': '₹ Unicode "quotes" \\path\nnext',
                            'at': None, 'event_type': {'sequence': i}} for i in range(1200)]
                db.execute('begin transaction')
                db.insert('incident_events', records)
                self.assertEqual(db.rows('select count(*) as n from incident_events')[0]['n'], 1200)
                first = db.rows('select detail, "at", event_type from incident_events where event_id=?', ['0'])[0]
                self.assertEqual(first['detail'], records[0]['detail'])
                self.assertIsNone(first['at'])
                self.assertEqual(first['event_type'], '{"sequence": 0}')
                db.connection.rollback()
                self.assertEqual(db.rows('select count(*) as n from incident_events')[0]['n'], 0)
            finally:
                db.close()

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

    def test_reserved_audit_columns_survive_all_transfer_formats(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            db = Warehouse(root / "source.duckdb", backend="duckdb")
            try:
                db.insert("incident_events", [{
                    "event_id": "event", "incident_key": "incident", "run_id": "run",
                    "event_type": "opened", "at": "2026-11-28T18:00:00Z", "detail": "synthetic",
                }])
                db.insert("assistant_audit", [{
                    "at": "2026-11-28T18:00:01Z", "question": "open incidents", "sql_text": None,
                    "row_count": 0, "outcome": "query", "provider": "local",
                }])
                db.commit()
                expected = content_digests(db)
                for format in ("csv", "jsonl", "parquet"):
                    with self.subTest(format=format):
                        export = root / format
                        export_tables(db, export, format)
                        restored = Warehouse(root / f"restored-{format}.duckdb", backend="duckdb")
                        try:
                            restore_tables(restored, export)
                            self.assertEqual(content_digests(restored), expected)
                            self.assertEqual(restored.rows('select "at" from incident_events'),
                                             [{"at": "2026-11-28T18:00:00Z"}])
                        finally:
                            restored.close()
            finally:
                db.close()

    def test_reserved_column_can_be_added_to_legacy_duckdb_table(self):
        import duckdb

        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "legacy.duckdb"
            connection = duckdb.connect(str(path))
            connection.execute("create table incident_events (event_id text primary key)")
            connection.close()
            db = Warehouse(path, backend="duckdb")
            try:
                db.insert("incident_events", [{"event_id": "migration", "at": "2026-11-28T18:00:00Z"}])
                self.assertEqual(db.rows('select "at" from incident_events'),
                                 [{"at": "2026-11-28T18:00:00Z"}])
            finally:
                db.close()
