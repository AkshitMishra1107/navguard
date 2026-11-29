"""Run after private S3 captures and state have been downloaded by the workflow."""

import json
from datetime import datetime, timezone
from pathlib import Path

from navguard.analytics import refresh_analytics
from navguard.pipeline import heartbeat, process_capture, record_capture_failure
from navguard.warehouse import Warehouse

root = Path("data/live")
db = Warehouse(root / "navguard.duckdb", backend="duckdb")
try:
    captures = []
    for path in (root / "raw").rglob("*.json"):
        metadata = json.loads(path.read_text(encoding="utf-8"))
        if metadata.get("status") == "capture_failed":
            record_capture_failure(
                db,
                error=metadata["error_type"],
                at=datetime.fromisoformat(metadata["fetched_at"]),
                run_id=metadata["run_id"],
                trigger_kind=metadata["trigger_kind"],
            )
            continue
        metadata["raw_path"] = str(path.with_suffix(".txt").resolve())
        captures.append(metadata)
    if not captures and not db.rows("select run_id from pipeline_runs limit 1"):
        raise SystemExit("No private captures were downloaded")
    for metadata in sorted(captures, key=lambda m: (m["fetched_at"], m["run_id"])):
        process_capture(db, metadata, processed_at=datetime.now(timezone.utc))
    refresh_analytics(db)
    status = heartbeat(db)
    if status["healthy"]:
        latest = db.rows(
            "select fetched_at from pipeline_runs where status='success' order by fetched_at desc limit 1"
        )[0]
        (root / "heartbeat.json").write_text(
            json.dumps({**latest, "processed_at": datetime.now(timezone.utc).isoformat()}), encoding="utf-8"
        )
    (root / "processing-summary.json").write_text(json.dumps(status), encoding="utf-8")
finally:
    db.close()
