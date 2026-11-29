from collections import defaultdict
from datetime import date, datetime, timedelta

from navguard.config import rules
from navguard.warehouse import Warehouse


def ledger(db: Warehouse) -> dict:
    runs = db.rows("select * from pipeline_runs order by fetched_at")
    live = [r for r in runs if r["source_kind"] == "live"]
    daily = defaultdict(list)
    for run in live:
        daily[run["fetched_at"][:10]].append(run)
    streak = longest = 0
    previous_day = None
    for day, values in sorted(daily.items()):
        current = date.fromisoformat(day)
        good = any(
            v["status"] == "success"
            and v["trigger_kind"] == "scheduled"
            and v["finished_at"]
            and 0
            <= (
                datetime.fromisoformat(v["finished_at"]) - datetime.fromisoformat(v["fetched_at"])
            ).total_seconds()
            <= 26 * 3600
            for v in values
        )
        contiguous = previous_day is not None and current == previous_day + timedelta(days=1)
        streak = (streak + 1 if contiguous else 1) if good else 0
        longest = max(longest, streak)
        previous_day = current
    real_incidents = (
        db.rows(
            "select count(*) as n from dq_incidents where status='closed' and root_cause in ('source change','source error')"
        )[0]["n"]
        if live
        else 0
    )
    reconciled = db.rows(
        "select sum(expected_count) as compared,sum(mismatch_count) as mismatches from reconciliation_results where control='cross_source' and status<>'skipped'"
    )[0]
    return {
        "rule_count": len(rules()),
        "total_runs": len(runs),
        "live_runs": len(live),
        "synthetic_runs": len(runs) - len(live),
        "longest_unattended_live_days": longest,
        "average_live_scheme_rows": sum(r["rows_loaded"] or 0 for r in live) / len(live) if live else None,
        "reviewed_closed_real_source_incidents": real_incidents,
        "cross_source_compared": reconciled["compared"] or 0,
        "cross_source_mismatches": reconciled["mismatches"] or 0,
        "gemini_accuracy": None,
        "athena_parity_verified": False,
        "stranger_test_passed": False,
        "power_bi_report_verified": False,
        "note": "Synthetic runs and injected incidents do not establish live reliability or real source incidents.",
    }
