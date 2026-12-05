"""Fetch, validate and archive the U.S. Treasury daily SLGS demand-deposit series."""

from __future__ import annotations

import argparse
import json
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from navguard.treasury import (  # noqa: E402
    MAX_WINDOW_DAYS,
    TreasuryDataError,
    run_pipeline,
)


def _date_arg(value: str) -> date:
    try:
        parsed = date.fromisoformat(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("use YYYY-MM-DD") from exc
    if parsed.isoformat() != value:
        raise argparse.ArgumentTypeError("use YYYY-MM-DD")
    return parsed


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--days", type=int, default=MAX_WINDOW_DAYS,
                        help="calendar-day window, 1 to 90 (default: 90)")
    parser.add_argument("--start-date", type=_date_arg)
    parser.add_argument("--end-date", type=_date_arg)
    parser.add_argument("--previous-report", type=Path,
                        help="prior canonical daily_rates.json for revision comparison")
    parser.add_argument("--page-size", type=int, default=100)
    parser.add_argument("--timeout", type=float, default=15.0)
    args = parser.parse_args(argv)
    if (args.start_date is None) != (args.end_date is None):
        parser.error("--start-date and --end-date must be supplied together")
    try:
        report, receipt = run_pipeline(
            raw_root=ROOT / "data" / "treasury",
            artifacts_dir=ROOT / "artifacts" / "treasury",
            start_date=args.start_date,
            end_date=args.end_date,
            days=args.days,
            previous_report=args.previous_report,
            page_size=args.page_size,
            timeout=args.timeout,
        )
    except TreasuryDataError as exc:
        print(json.dumps({
            "status": "failed",
            "error_code": exc.code,
            "receipt": "artifacts/treasury/extraction_receipt.json",
        }, sort_keys=True))
        return 1

    print(json.dumps({
        "status": receipt["status"],
        "fetched_at": receipt["fetched_at"],
        "source_age_days": receipt["source_age_days"],
        "record_count": report["summary"]["record_count"],
        "latest_record_date": report["summary"]["latest_record_date"],
        "latest_rate_percent": report["summary"]["latest_rate_percent"],
        "corrected_record_count": report["summary"]["corrected_record_count"],
    }, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
