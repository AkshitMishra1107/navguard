"""Verify local/Athena row counts and NAV totals; never assume cloud parity."""

import argparse
import json
import os
import re
import time
from decimal import Decimal
from pathlib import Path

from navguard.warehouse import Warehouse

MODELS = [
    "mart_direct_regular_gap",
    "stg_amfi_nav",
    "dim_scheme",
    "dim_category",
    "dim_fund_house",
    "dim_date",
    "fct_nav_snapshot",
    "fct_nav_revision",
    "mart_dq_scheme_trust",
    "mart_dq_scorecard_daily",
    "mart_source_change_log",
    "mart_fund_returns",
    "mart_fund_risk",
    "mart_category_leaderboard",
    "mart_incidents",
]


def main():
    import boto3

    p = argparse.ArgumentParser()
    p.add_argument("--db", type=Path, required=True)
    p.add_argument("--output", type=Path, default=Path("data/live/parity.json"))
    p.add_argument("--athena-schema", default=os.getenv("NAVGUARD_ATHENA_SCHEMA", "navguard_analytics"))
    p.add_argument("--workgroup", default=os.getenv("NAVGUARD_ATHENA_WORKGROUP", "navguard"))
    args = p.parse_args()
    if not re.fullmatch(r"[a-z][a-z0-9_]{0,127}", args.athena_schema):
        p.error("--athena-schema must be a lowercase Glue identifier")
    db = Warehouse(args.db, backend="duckdb", read_only=True)
    try:
        expected = {
            model: db.rows(f"select count(*) as n from analytics.{model}")[0]["n"] for model in MODELS
        }
        nav_sum = db.rows("select coalesce(sum(nav),0) as total from analytics.fct_nav_snapshot")[0]["total"]
    finally:
        db.close()
    sql = " union all ".join(
        f"select '{model}' as model,cast(count(*) as varchar) as n from {args.athena_schema}.{model}"
        for model in MODELS
    )
    sql += f" union all select 'nav_sum',cast(coalesce(sum(nav),0) as varchar) from {args.athena_schema}.fct_nav_snapshot"
    client = boto3.client("athena")
    query_id = client.start_query_execution(QueryString=sql, WorkGroup=args.workgroup)["QueryExecutionId"]
    started = time.monotonic()
    while time.monotonic() - started < 120:
        execution = client.get_query_execution(QueryExecutionId=query_id)["QueryExecution"]
        state = execution["Status"]["State"]
        if state in ("FAILED", "CANCELLED"):
            raise RuntimeError(execution["Status"].get("StateChangeReason", state))
        if state == "SUCCEEDED":
            break
        time.sleep(2)
    else:
        client.stop_query_execution(QueryExecutionId=query_id)
        raise TimeoutError("Athena parity query timed out")
    rows = client.get_query_results(QueryExecutionId=query_id)["ResultSet"]["Rows"][1:]
    actual = {r["Data"][0]["VarCharValue"]: r["Data"][1]["VarCharValue"] for r in rows}
    checks = [
        {
            "model": model,
            "local_rows": count,
            "athena_rows": int(actual[model]),
            "match": count == int(actual[model]),
        }
        for model, count in expected.items()
    ]
    total_match = Decimal(str(nav_sum)) == Decimal(actual["nav_sum"])
    success = all(c["match"] for c in checks) and total_match
    report = {
        "success": success,
        "athena_schema": args.athena_schema,
        "workgroup": args.workgroup,
        "checks": checks,
        "nav_total_match": total_match,
        "query_id": query_id,
        "bytes_scanned": execution.get("Statistics", {}).get("DataScannedInBytes"),
        "limitation": "Counts and aggregate NAV totals; this does not establish row-by-row numerical identity.",
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))
    if not success:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
