"""Record a fictional source correction and invalid update for the audit feature."""

import json
from datetime import datetime, timedelta, timezone

from navguard.capture import capture_bytes
from navguard.config import ROOT
from navguard.demo import sample
from navguard.lineage import trace_nav
from navguard.pipeline import process_capture
from navguard.presentation import require_synthetic
from navguard.warehouse import Warehouse


def main():
    started = datetime.now(timezone.utc)
    directory = ROOT / "data/verification" / started.strftime("audit-%Y%m%dT%H%M%S%fZ")
    db = Warehouse(directory / "navguard.sqlite", backend="sqlite")
    try:
        at = datetime(2026, 11, 28, 18, tzinfo=timezone.utc)
        text = sample(at.date())
        first_nav = next(line for line in text.splitlines() if line.startswith("900001;")).split(";")[-2]
        for hour, value in enumerate(("100.0000", "101.0000", "-10.0000")):
            captured = at + timedelta(hours=hour)
            metadata = capture_bytes(text.replace(first_nav, value, 1).encode(), directory,
                                     fetched_at=captured, source_kind="synthetic")
            process_capture(db, metadata, processed_at=captured + timedelta(seconds=1))
        require_synthetic(db)
        before = trace_nav(db, "900001", "2026-11-28", as_of="2026-11-28T18:30:00Z")
        after = trace_nav(db, "900001", "2026-11-28")
        assert before["latest_published_history"]["nav"] == "100.0000"
        assert after["latest_published_history"]["nav"] == "101.0000"
        assert not after["versions"][-1]["history_eligible"]
        report = {"recorded_at": started.isoformat(), "synthetic_only": True,
                  "scenario": "100 original, 101 correction, -10 invalid later update",
                  "before_correction": before, "after_invalid_update": after}
        output = ROOT / "docs/samples/nav-audit-demo.json"
        output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        print(json.dumps({"original": "100.0000", "latest_published_history": "101.0000",
                          "invalid_update_excluded": True, "capture_rows": after["capture_rows"]}))
    finally:
        db.close()


if __name__ == "__main__":
    main()
