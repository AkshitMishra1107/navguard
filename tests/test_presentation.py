import hashlib
import json
import sqlite3
import tempfile
import unittest
from pathlib import Path

from navguard.presentation import content_digests, require_synthetic, verified_polly_audio
from navguard.warehouse import Warehouse


class PresentationSafetyTests(unittest.TestCase):
    def test_polly_audio_rejects_partial_stale_changed_and_unsafe_clips(self):
        with tempfile.TemporaryDirectory() as folder:
            directory = Path(folder)
            storyboard = directory / "storyboard.json"
            storyboard.write_text("reviewed storyboard", encoding="utf-8")
            clips = []
            for index in range(1, 10):
                path = directory / f"scene-{index:02d}.mp3"
                path.write_bytes(f"audio-{index}".encode())
                clips.append({"id": index, "file": path.name,
                              "sha256": hashlib.sha256(path.read_bytes()).hexdigest()})
            manifest = {"provider": "aws-polly", "complete": True, "clips": clips,
                        "storyboard_sha256": hashlib.sha256(storyboard.read_bytes()).hexdigest(),
                        "voice": "Kajal", "engine": "neural", "language": "en-IN", "region": "ap-south-1"}

            def save(value):
                (directory / "manifest.json").write_text(json.dumps(value), encoding="utf-8")

            save(manifest)
            paths, metadata = verified_polly_audio(storyboard, directory)
            self.assertEqual(len(paths), 9)
            self.assertEqual(metadata["voice"], "Kajal")
            for changed in ({**manifest, "complete": False},
                            {**manifest, "storyboard_sha256": "stale"},
                            {**manifest, "clips": clips[:-1]},
                            {**manifest, "clips": [{**clips[0], "file": "../outside.mp3"}, *clips[1:]]}):
                with self.subTest(changed=changed):
                    save(changed)
                    with self.assertRaises(ValueError):
                        verified_polly_audio(storyboard, directory)
            save(manifest)
            paths[0].write_bytes(b"changed")
            with self.assertRaisesRegex(ValueError, "changed after synthesis"):
                verified_polly_audio(storyboard, directory)

    def test_content_comparison_uses_column_names_across_schema_migrations(self):
        with tempfile.TemporaryDirectory() as directory:
            legacy_path = Path(directory) / "legacy.sqlite"
            connection = sqlite3.connect(legacy_path)
            connection.execute("create table pipeline_runs (source_kind text, run_id text primary key)")
            connection.close()
            legacy = Warehouse(legacy_path, backend="sqlite")
            current = Warehouse(Path(directory) / "current.sqlite", backend="sqlite")
            try:
                row = {"run_id": "a", "source_kind": "synthetic", "rows_loaded": 12}
                legacy.insert("pipeline_runs", [row])
                current.insert("pipeline_runs", [row])
                self.assertEqual(content_digests(legacy), content_digests(current))
            finally:
                legacy.close()
                current.close()

    def test_empty_live_and_mixed_data_cannot_be_published_as_a_demo(self):
        with tempfile.TemporaryDirectory() as directory:
            db = Warehouse(Path(directory) / "fixture.sqlite", backend="sqlite")
            with self.assertRaisesRegex(ValueError, "exclusively synthetic"):
                require_synthetic(db)
            db.insert("pipeline_runs", [{"run_id": "a", "source_kind": "live"}])
            with self.assertRaises(ValueError):
                require_synthetic(db)
            db.insert("pipeline_runs", [{"run_id": "b", "source_kind": "synthetic"}])
            with self.assertRaises(ValueError):
                require_synthetic(db)
            db.execute("delete from pipeline_runs where run_id='a'")
            require_synthetic(db)
            db.close()

    def test_content_hash_detects_value_changes_and_preserves_duplicate_counts(self):
        with tempfile.TemporaryDirectory() as directory:
            db = Warehouse(Path(directory) / "fixture.sqlite", backend="sqlite")
            db.insert("rejected_rows", [{"run_id": "a", "raw_line": "value", "reason": "test"}])
            first = content_digests(db)["rejected_rows"]
            db.execute("update rejected_rows set raw_line='different'")
            self.assertNotEqual(content_digests(db)["rejected_rows"]["sha256"], first["sha256"])
            db.insert("rejected_rows", [{"run_id": "a", "raw_line": "different", "reason": "test"}])
            self.assertEqual(content_digests(db)["rejected_rows"]["rows"], 2)
            db.close()
