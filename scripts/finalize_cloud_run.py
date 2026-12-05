"""Create a private processing receipt only after all downstream gates passed."""

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path


def finalize(root: Path):
    processing = json.loads((root / "processing-summary.json").read_text(encoding="utf-8"))
    parity = json.loads((root / "parity.json").read_text(encoding="utf-8"))
    if processing.get("healthy") is not True or parity.get("success") is not True:
        raise ValueError("Fresh successful processing and downstream parity are required")
    heartbeat = json.loads((root / "heartbeat.json").read_text(encoding="utf-8"))
    if not heartbeat.get("fetched_at"):
        raise ValueError("Missing source heartbeat")
    now = datetime.now(timezone.utc)
    fetched = datetime.fromisoformat(heartbeat["fetched_at"])
    if fetched.tzinfo is None or not 0 <= (now - fetched).total_seconds() <= 26 * 3600:
        raise ValueError("The source heartbeat is not current")
    receipt = {"checked_at": now.isoformat(), "success": True,
               "latest_run_id": processing.get("latest_run_id"), "source_fetched_at": heartbeat["fetched_at"],
               "downstream_checks_verified": True,
               "warehouse_sha256": hashlib.sha256((root / "navguard.duckdb").read_bytes()).hexdigest()}
    (root / "pipeline-receipt.json").write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
    print("Fresh AMFI processing and downstream model parity verified")
    return receipt


if __name__ == "__main__":
    finalize(Path("data/live"))
