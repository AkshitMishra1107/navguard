import tempfile
import unittest
from pathlib import Path

from navguard.transfer import export_tables, restore_tables
from navguard.warehouse import Warehouse


class TransferTests(unittest.TestCase):
    def test_csv_and_jsonl_roundtrip_preserves_null_empty_and_backslash(self):
        for format in ("csv", "jsonl"):
            with self.subTest(format=format), tempfile.TemporaryDirectory() as root:
                source = Warehouse(Path(root) / "source.db", backend="sqlite")
                destination = Warehouse(Path(root) / "destination.db", backend="sqlite")
                records = [
                    {"event_id": str(i), "incident_key": key, "detail": detail}
                    for i, (key, detail) in enumerate(
                        [(None, ""), ("x", "\\N"), ("y", "\\server\\path"), ("z", 'a,"quoted"\nline')]
                    )
                ]
                source.insert("incident_events", records)
                source.commit()
                output = Path(root) / "export"
                export_tables(source, output, format)
                restore_tables(destination, output)
                self.assertEqual(
                    source.rows("select * from incident_events order by event_id"),
                    destination.rows("select * from incident_events order by event_id"),
                )
                with self.assertRaisesRegex(ValueError, "empty"):
                    restore_tables(destination, output)
                source.close()
                destination.close()

    def test_tampered_exports_fail_before_loading(self):
        with tempfile.TemporaryDirectory() as root:
            source = Warehouse(Path(root) / "source.db", backend="sqlite")
            destination = Warehouse(Path(root) / "destination.db", backend="sqlite")
            output = Path(root) / "export"
            export_tables(source, output)
            with (output / "observations.csv").open("a") as handle:
                handle.write("tampered")
            with self.assertRaisesRegex(ValueError, "checksum"):
                restore_tables(destination, output)
            self.assertEqual(destination.rows("select count(*) as n from observations")[0]["n"], 0)
            source.close()
            destination.close()
