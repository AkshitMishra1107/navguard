"""Process downloaded live captures without extending a stale heartbeat."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

from navguard.analytics import refresh_analytics
from navguard.pipeline import heartbeat, process_capture, record_capture_failure
from navguard.warehouse import Warehouse


def _read_capture_metadata(root: Path) -> tuple[list[tuple[datetime, Path, dict]], list[dict]]:
    attempts = []
    errors = []
    raw_root = root / "raw"
    if not raw_root.exists():
        return attempts, errors

    for path in raw_root.rglob("*.json"):
        try:
            metadata = json.loads(path.read_text(encoding="utf-8"))
            fetched_at = datetime.fromisoformat(metadata["fetched_at"])
            if fetched_at.tzinfo is None:
                raise ValueError("Capture timestamp must include a timezone")
            if not metadata.get("run_id"):
                raise ValueError("Capture metadata has no run ID")
            if metadata.get("source_kind") != "live":
                raise ValueError("Cloud processing only accepts live captures")
            attempts.append((fetched_at, path, metadata))
        except (OSError, UnicodeError, ValueError, KeyError, TypeError, json.JSONDecodeError) as exc:
            errors.append({"path": path.relative_to(root).as_posix(), "error_type": type(exc).__name__})

    # Lambda writes the immutable bytes and metadata in separate S3 puts. A failed
    # metadata write can leave a raw object that would otherwise be invisible here.
    # If Lambda also wrote its failure sidecar, that attempt is already auditable.
    for path in raw_root.rglob("*.txt"):
        failure_sidecar = path.with_name(f"{path.stem}.failure.json")
        if not path.with_suffix(".json").exists() and not failure_sidecar.exists():
            errors.append(
                {"path": path.relative_to(root).as_posix(), "error_type": "MissingCaptureMetadata"}
            )

    attempts.sort(key=lambda item: (item[0], item[2]["run_id"]))
    return attempts, errors


def _write_json(path: Path, payload: dict) -> None:
    temporary = path.with_name(f".{path.name}.tmp")
    try:
        temporary.write_text(json.dumps(payload), encoding="utf-8")
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)


def process_cloud(root: Path, db: Warehouse, *, now: datetime | None = None) -> dict:
    """Process new captures and write a heartbeat candidate only for a fresh success.

    The nightly workflow runs dbt and DuckDB/Athena parity after this function.
    Its processing summary is therefore explicitly not a downstream pipeline receipt.
    """
    root = Path(root)
    root.mkdir(parents=True, exist_ok=True)
    heartbeat_path = root / "heartbeat.json"
    summary_path = root / "processing-summary.json"
    # A prior local heartbeat must never be uploaded after this run fails to advance it.
    heartbeat_path.unlink(missing_ok=True)
    summary_path.unlink(missing_ok=True)

    attempts, metadata_errors = _read_capture_metadata(root)
    existing = {
        row["run_id"]: row["status"] for row in db.rows("select run_id,status from pipeline_runs")
    }
    if not attempts and not existing and not metadata_errors:
        raise SystemExit("No private captures were downloaded")

    processed_run_ids = set()
    processing_errors = list(metadata_errors)
    new_attempt_errors = 0

    for _fetched_at, path, metadata in attempts:
        run_id = metadata["run_id"]
        if run_id in existing:
            # Failed/running terminal IDs are immutable too. Retrying them blocks every
            # later capture; a new capture gets a new run ID and preserves provenance.
            continue

        processed_run_ids.add(run_id)
        if metadata.get("status") == "capture_failed":
            try:
                record_capture_failure(
                    db,
                    error=metadata.get("error_type", "CaptureFailed"),
                    at=_fetched_at,
                    run_id=run_id,
                    trigger_kind=metadata.get("trigger_kind", "manual"),
                )
                existing[run_id] = "failed"
                new_attempt_errors += 1
            except Exception as exc:
                processing_errors.append({"run_id": run_id, "error_type": type(exc).__name__})
                new_attempt_errors += 1
            continue

        metadata["raw_path"] = str(path.with_suffix(".txt").resolve())
        try:
            result = process_capture(db, metadata, processed_at=now or datetime.now(timezone.utc))
            existing[run_id] = result["status"]
            if result["status"] != "success":
                new_attempt_errors += 1
        except Exception as exc:
            # process_capture records a failed run before re-raising. Continue in source
            # order so a later good capture can recover the warehouse in this same job.
            processing_errors.append({"run_id": run_id, "error_type": type(exc).__name__})
            new_attempt_errors += 1
            failed = db.rows("select status from pipeline_runs where run_id=?", [run_id])
            if not failed:
                record_capture_failure(
                    db, error=type(exc).__name__, at=_fetched_at, run_id=run_id,
                    trigger_kind=metadata.get("trigger_kind", "manual"),
                )
                failed = db.rows("select status from pipeline_runs where run_id=?", [run_id])
            if failed:
                existing[run_id] = failed[0]["status"]

    refresh_analytics(db)
    latest_rows = db.rows(
        """select run_id,fetched_at,status,source_kind from pipeline_runs
        where source_kind='live' order by fetched_at desc,run_id desc limit 1"""
    )
    latest = latest_rows[0] if latest_rows else None
    source_freshness = heartbeat(db, now=now)

    advanced = bool(
        latest
        and latest["run_id"] in processed_run_ids
        and latest["status"] == "success"
        and source_freshness["healthy"]
        and not metadata_errors
    )
    if advanced:
        _write_json(
            heartbeat_path,
            {"fetched_at": latest["fetched_at"], "processed_at": (now or datetime.now(timezone.utc)).isoformat()},
        )

    latest_status = latest["status"] if latest else None
    error_count = new_attempt_errors + len(metadata_errors)
    if latest_status not in (None, "success") and error_count == 0:
        error_count = 1
    summary = {
        "healthy": advanced,
        "latest_run_id": latest["run_id"] if latest else None,
        "latest_run_status": latest_status,
        "error_count": error_count,
        "heartbeat_advanced": advanced,
        "source_freshness": source_freshness,
        "processed_new_runs": len(processed_run_ids),
        "processing_errors": processing_errors,
        "downstream_checks_verified": False,
        "scope": "Capture processing and local analytics only; downstream dbt/Athena parity is not yet verified.",
    }
    _write_json(summary_path, summary)
    return summary


def main() -> None:
    root = Path("data/live")
    db = Warehouse(root / "navguard.duckdb", backend="duckdb")
    try:
        summary = process_cloud(root, db)
        print(json.dumps(summary, sort_keys=True))
    finally:
        db.close()


if __name__ == "__main__":
    main()
