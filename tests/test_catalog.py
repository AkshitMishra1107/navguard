import tempfile
import unittest
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

from navguard.capture import capture_bytes
from navguard.catalog import build_bundle, build_site
from navguard.demo import sample
from navguard.pipeline import process_capture
from navguard.warehouse import Warehouse


class CatalogTests(unittest.TestCase):
    def test_failed_install_and_rollback_preserve_last_good_site(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            db = Warehouse(root / 'fixture.sqlite', backend='sqlite')
            output = (root / 'public').resolve()
            try:
                build_site(db, output)
                original = (output / 'index.html').read_bytes()
                rename = Path.rename

                def locked_install(path, destination):
                    if Path(destination) == output:
                        raise PermissionError('destination locked')
                    return rename(path, destination)

                with patch.object(Path, 'rename', locked_install):
                    with self.assertRaises((PermissionError, RuntimeError)):
                        build_site(db, output)
                copies = list(root.glob('.public.backup-*/index.html'))
                self.assertEqual(len(copies), 1)
                self.assertEqual(copies[0].read_bytes(), original)
            finally:
                db.close()
    def test_windows_directory_lock_is_retried_and_failed_build_preserves_previous_site(self):
        from navguard.catalog import replace_directory

        with tempfile.TemporaryDirectory() as folder:
            source, target = Path(folder) / 'source', Path(folder) / 'target'
            source.mkdir()
            rename = Path.rename
            calls = 0

            def transient(path, destination):
                nonlocal calls
                calls += 1
                if calls == 1:
                    error = PermissionError('temporary file sharing lock')
                    error.winerror = 32
                    raise error
                return rename(path, destination)

            with patch.object(Path, 'rename', transient), patch('navguard.catalog.time.sleep'):
                replace_directory(source, target)
            self.assertTrue(target.is_dir())
            self.assertEqual(calls, 2)

    def test_rebuild_removes_stale_generated_content(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            db = Warehouse(root / 'warehouse.sqlite', backend='sqlite')
            try:
                output = root / 'public'
                build_site(db, output)
                (output / 'dbt').mkdir()
                (output / 'dbt/private.json').write_text('private previous build', encoding='utf-8')
                (output / 'obsolete.txt').write_text('stale', encoding='utf-8')
                build_site(db, output)
                self.assertFalse((output / 'dbt/private.json').exists())
                self.assertFalse((output / 'obsolete.txt').exists())
                self.assertFalse((output / 'docs/RESUME_NAVGUARD.html').exists())
            finally:
                db.close()

    def test_unowned_directory_and_warehouse_are_preserved(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            db = Warehouse(root / 'warehouse.sqlite', backend='sqlite')
            try:
                output = root / 'personal'
                output.mkdir()
                sentinel = output / 'important.txt'
                sentinel.write_text('keep', encoding='utf-8')
                with self.assertRaisesRegex(ValueError, 'generated|warehouse'):
                    build_site(db, output)
                with self.assertRaisesRegex(ValueError, 'generated|warehouse'):
                    build_site(db, root)
                self.assertEqual(sentinel.read_text(encoding='utf-8'), 'keep')
                self.assertTrue(db.path.exists())
            finally:
                db.close()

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
