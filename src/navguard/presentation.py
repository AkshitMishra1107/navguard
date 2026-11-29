"""Safety and content checks for fictional, shareable demonstration evidence."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

from navguard.warehouse import SCHEMA, Warehouse


def verified_polly_audio(storyboard: Path, directory: Path) -> tuple[list[Path], dict]:
    """Reject partial, stale or changed cloud narration before replacing a good video."""
    manifest = json.loads((directory / "manifest.json").read_text(encoding="utf-8"))
    if manifest.get("provider") != "aws-polly" or manifest.get("complete") is not True:
        raise ValueError("Polly narration is incomplete")
    if manifest.get("storyboard_sha256") != hashlib.sha256(storyboard.read_bytes()).hexdigest():
        raise ValueError("Polly narration belongs to a different storyboard")
    clips = manifest.get("clips", [])
    if [clip["id"] for clip in clips] != list(range(1, 10)):
        raise ValueError("Expected all nine Polly narration clips")
    paths = []
    for clip in clips:
        expected = f"scene-{clip['id']:02d}.mp3"
        if clip["file"] != expected:
            raise ValueError("Unexpected Polly clip filename")
        path = directory / expected
        if hashlib.sha256(path.read_bytes()).hexdigest() != clip["sha256"]:
            raise ValueError("Polly narration audio changed after synthesis")
        paths.append(path)
    return paths, {key: manifest[key] for key in ("provider", "voice", "engine", "language", "region")}


def require_synthetic(db: Warehouse):
    kinds = {row["source_kind"] for row in db.rows("select distinct source_kind from pipeline_runs")}
    if kinds != {"synthetic"}:
        raise ValueError("Public demonstration assets require a nonempty, exclusively synthetic dataset")


def content_digests(db: Warehouse) -> dict:
    """Order-independent, duplicate-preserving hashes of every exported table."""
    results = {}
    for table in SCHEMA:
        columns = sorted(field[0] for field in db.execute(f"select * from {table} limit 0").description)
        quoted = ",".join('"' + column.replace('"', '""') + '"' for column in columns)
        cursor = db.execute(f"select {quoted} from {table}")
        hashes = []
        while rows := cursor.fetchmany(1000):
            hashes.extend(
                hashlib.sha256(json.dumps(list(row), ensure_ascii=False, separators=(",", ":"), default=str).encode()).hexdigest()
                for row in rows
            )
        payload = json.dumps(columns) + "\n" + "\n".join(sorted(hashes))
        results[table] = {"rows": len(hashes), "sha256": hashlib.sha256(payload.encode()).hexdigest()}
    return results
