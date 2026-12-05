"""Publish the current Treasury capture next to the fictional NAV catalog."""

import argparse
import json
import os
from pathlib import Path

from navguard.treasury_site import build_operations


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--report", type=Path, default=Path("artifacts/treasury/daily_rates.json"))
    parser.add_argument("--receipt", type=Path, default=Path("artifacts/treasury/extraction_receipt.json"))
    parser.add_argument("--output", type=Path, default=Path("site/public/operations"))
    args = parser.parse_args()
    run = os.getenv("GITHUB_RUN_ID", "")
    url = f"https://github.com/AkshitMishra1107/navguard/actions/runs/{run}" if run.isdigit() else ""
    page = build_operations(json.loads(args.report.read_text(encoding="utf-8")),
                            json.loads(args.receipt.read_text(encoding="utf-8")), args.output, run_url=url)
    print(f"Treasury operations page built at {page}")


if __name__ == "__main__":
    main()
