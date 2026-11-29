"""Atomic replay of private captures into staging, controls and evidence tables."""

from __future__ import annotations

import hashlib
import json
import uuid
from collections import Counter
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

from navguard.incidents import update_incidents
from navguard.parser import parse
from navguard.quality import Context, evaluate, trust_scores
from navguard.warehouse import Warehouse


def record_capture_failure(
    db: Warehouse,
    *,
    error: str,
    at: datetime | None = None,
    run_id: str | None = None,
    trigger_kind: str = "manual",
) -> str:
    at = at or datetime.now(timezone.utc)
    run_id = run_id or uuid.uuid4().hex
    if db.rows("select run_id from pipeline_runs where run_id=?", [run_id]):
        return run_id
    kinds = {r["source_kind"] for r in db.rows("select distinct source_kind from pipeline_runs")}
    if kinds and kinds != {"live"}:
        raise ValueError("Capture failures belong in a separate live database")
    db.insert(
        "pipeline_runs",
        [
            {
                "run_id": run_id,
                "fetched_at": at.isoformat(),
                "finished_at": at.isoformat(),
                "status": "failed",
                "source_kind": "live",
                "trigger_kind": trigger_kind,
                "bytes": 0,
                "rows_loaded": 0,
                "rows_rejected": 0,
                "published": 0,
                "error": error[:1000],
            }
        ],
    )
    db.commit()
    return run_id


def latest_observations(db: Warehouse, source_kind: str) -> list[dict]:
    return db.rows(
        """select * from (
        select o.*, p.fetched_at, row_number() over
        (partition by o.scheme_code order by p.fetched_at desc, o.nav_date desc, o.line_number) as rn
        from observations o join pipeline_runs p on o.run_id=p.run_id
        where o.typed_valid=1 and p.status in ('success','quarantined') and p.source_kind=?
    ) t where rn=1""",
        [source_kind],
    )


def process_capture(db: Warehouse, metadata: dict, *, processed_at: datetime | None = None) -> dict:
    run_id = metadata["run_id"]
    existing = db.rows("select * from pipeline_runs where run_id=?", [run_id])
    if existing:
        if existing[0]["status"] in ("success", "quarantined"):
            return existing[0]
        raise ValueError("Run already failed or is running; create a new capture to retry with provenance")
    body = Path(metadata["raw_path"]).read_bytes()
    if hashlib.sha256(body).hexdigest() != metadata["sha256"]:
        raise ValueError("Raw capture checksum mismatch; immutable evidence was modified")
    source_kind = metadata["source_kind"]
    kinds = {r["source_kind"] for r in db.rows("select distinct source_kind from pipeline_runs")}
    if kinds and kinds != {source_kind}:
        raise ValueError("Use separate databases for synthetic and live observations")
    fetched = datetime.fromisoformat(metadata["fetched_at"])
    finished = processed_at or datetime.now(timezone.utc)
    earlier = db.rows(
        "select * from pipeline_runs where status in ('success','quarantined') order by fetched_at desc limit 1"
    )
    if earlier and earlier[0]["fetched_at"] > metadata["fetched_at"]:
        raise ValueError("Replay must be chronological; rebuild into a new database for historical replay")
    previous_meta = earlier[0] if earlier else None
    unchanged = previous_meta is not None and previous_meta["sha256"] == metadata["sha256"]
    if previous_meta:
        previous_meta = dict(previous_meta)
        same_hash = db.rows(
            "select min(fetched_at) as first_at from pipeline_runs where sha256=?", [metadata["sha256"]]
        )
        previous_meta["unchanged_since"] = same_hash[0]["first_at"] if unchanged else None
    db.insert(
        "pipeline_runs",
        [
            {
                "run_id": run_id,
                "fetched_at": metadata["fetched_at"],
                "status": "running",
                "source_kind": source_kind,
                "trigger_kind": metadata.get("trigger_kind", "manual"),
                "sha256": metadata["sha256"],
                "bytes": metadata["bytes"],
                "raw_path": metadata["raw_path"],
            }
        ],
    )
    db.commit()
    try:
        db.execute("begin transaction")
        parsed = parse(body.decode("utf-8-sig", errors="strict"))
        previous = {r["scheme_code"]: r for r in latest_observations(db, source_kind)}
        # Use the latest observation of each date, retaining all older revisions in the source table.
        prior = db.rows("""select * from (select o.*, row_number() over
            (partition by o.scheme_code,o.nav_date order by p.fetched_at desc,o.line_number) as n
            from observations o join pipeline_runs p on o.run_id=p.run_id
            where o.typed_valid=1 and o.nav is not null) t where n=1""")
        baseline = db.rows(
            """select substr(fetched_at,1,10) as day, max(rows_loaded) as n
            from pipeline_runs where status='success' and substr(fetched_at,1,10) < ?
            group by substr(fetched_at,1,10) order by day desc limit 14""",
            [fetched.date().isoformat()],
        )
        historical = db.rows("select * from historical_reference")
        spot = db.rows("select * from spot_checks")
        ctx = Context(
            parsed=parsed,
            as_of=fetched.date(),
            fetched_at=fetched,
            processed_at=finished,
            previous=previous,
            prior_navs={(r["scheme_code"], r["nav_date"]): r for r in prior},
            baseline_counts=[r["n"] for r in reversed(baseline)],
            previous_meta=previous_meta,
            historical={(r["scheme_code"], r["nav_date"]): Decimal(r["nav"]) for r in historical},
            spot_checks={(r["scheme_code"], r["nav_date"]): Decimal(r["nav"]) for r in spot},
            expected_reference_schemes={r["scheme_code"] for r in historical},
        )
        accepted_lines = {r.line_number for r in ctx.accepted_rows}
        records = []
        for row in parsed.rows:
            record = row.record()
            record.update(run_id=run_id, typed_valid=int(row.line_number in accepted_lines))
            records.append(record)
        db.insert("observations", records)
        db.insert("rejected_rows", [dict(r, run_id=run_id) for r in parsed.rejected])
        ctx.core_count = db.rows(
            "select count(*) as n from observations where run_id=? and typed_valid=1", [run_id]
        )[0]["n"]
        results = evaluate(ctx)
        db.insert("dq_results", [dict(r, run_id=run_id) for r in results])
        db.insert(
            "scheme_trust",
            [dict(r, run_id=run_id) for r in trust_scores(results, {r.scheme_code for r in parsed.rows})],
        )
        update_incidents(db, results, run_id, metadata["fetched_at"])
        _reconcile(db, ctx, run_id)
        _history(db, ctx, run_id, metadata["fetched_at"])
        _changes(db, ctx, run_id)
        for row in ctx.accepted_rows:
            prior_row = ctx.prior_navs.get((row.scheme_code, row.nav_date.isoformat()))
            if prior_row and Decimal(prior_row["nav"]) != row.nav:
                db.insert(
                    "nav_revisions",
                    [
                        {
                            "run_id": run_id,
                            "scheme_code": row.scheme_code,
                            "nav_date": row.nav_date.isoformat(),
                            "previous_nav": prior_row["nav"],
                            "revised_nav": str(row.nav),
                            "previous_run_id": prior_row["run_id"],
                        }
                    ],
                )
        critical = any(r["severity"] == "Critical" and r["status"] == "fail" for r in results)
        status = "quarantined" if critical else "success"
        db.execute(
            """update pipeline_runs set finished_at=?,status=?,header_fingerprint=?,category_fingerprint=?,
            nonblank_lines=?,heading_lines=?,header_lines=?,rows_loaded=?,rows_rejected=?,unchanged=?,published=?
            where run_id=?""",
            [
                finished.isoformat(),
                status,
                parsed.header_fingerprint,
                parsed.category_fingerprint,
                parsed.nonblank_lines,
                len(parsed.headings),
                parsed.header_lines,
                len(parsed.rows),
                len(parsed.rejected),
                int(unchanged),
                int(not critical),
                run_id,
            ],
        )
        db.commit()
    except Exception as exc:
        db.connection.rollback()
        db.execute(
            "update pipeline_runs set status='failed',finished_at=?,error=? where run_id=?",
            [finished.isoformat(), str(exc)[:1000], run_id],
        )
        db.commit()
        raise
    return db.rows("select * from pipeline_runs where run_id=?", [run_id])[0]


def _reconcile(db: Warehouse, ctx: Context, run_id: str):
    parsed = ctx.parsed
    accounted = parsed.header_lines + len(parsed.headings) + len(parsed.rows) + len(parsed.rejected)
    records = [
        {
            "run_id": run_id,
            "control": "source_to_staging",
            "scope": "file",
            "status": "pass" if parsed.accounting_ok else "fail",
            "expected_count": parsed.nonblank_lines,
            "actual_count": accounted,
            "mismatch_count": abs(parsed.nonblank_lines - accounted),
            "detail": "Header lines are counted explicitly",
        }
    ]
    expected = Counter((r.category, r.fund_house) for r in ctx.accepted_rows)
    actual = {
        (r["category"], r["fund_house"]): r["n"]
        for r in db.rows(
            "select category,fund_house,count(*) as n from observations where run_id=? and typed_valid=1 group by category,fund_house",
            [run_id],
        )
    }
    for scope in set(expected) | set(actual):
        left, right = expected[scope], actual.get(scope, 0)
        records.append(
            {
                "run_id": run_id,
                "control": "staging_to_core",
                "scope": " | ".join(scope),
                "status": "pass" if left == right else "fail",
                "expected_count": left,
                "actual_count": right,
                "mismatch_count": abs(left - right),
                "detail": "Accepted unique grains, after explicit type and duplicate quarantine",
            }
        )
    compared, mismatches = 0, []
    for row in ctx.accepted_rows:
        key = (row.scheme_code, row.nav_date.isoformat())
        if key in ctx.historical:
            compared += 1
            if row.nav != ctx.historical[key]:
                mismatches.append(
                    {
                        "scheme_code": row.scheme_code,
                        "nav_date": key[1],
                        "daily": str(row.nav),
                        "reference": str(ctx.historical[key]),
                    }
                )
    records.append(
        {
            "run_id": run_id,
            "control": "cross_source",
            "scope": "configured_universe",
            "status": "skipped" if not compared else "fail" if mismatches else "pass",
            "expected_count": compared,
            "actual_count": compared - len(mismatches),
            "mismatch_count": len(mismatches),
            "detail": json.dumps(
                {
                    "mismatches": mismatches,
                    "limitation": "Both sources are AMFI; reference absence is not a pass",
                }
            ),
        }
    )
    db.insert("reconciliation_results", records)


def _history(db: Warehouse, ctx: Context, run_id: str, at: str):
    current = {r["scheme_code"]: r for r in db.rows("select * from scheme_history where is_current=1")}
    additions = []
    latest = {}
    for row in ctx.accepted_rows:
        old = latest.get(row.scheme_code)
        if old is None or (row.nav_date, -row.line_number) > (old.nav_date, -old.line_number):
            latest[row.scheme_code] = row
    for row in latest.values():
        record = row.record()
        attributes = {
            k: record[k]
            for k in (
                "scheme_name_raw",
                "fund_house",
                "category_raw",
                "plan_type",
                "option_type",
                "isin_payout_growth",
                "isin_reinvestment",
            )
        }
        attributes["status"] = (
            "Dormant" if (ctx.as_of - row.nav_date).days > ctx.settings["dormant_days"] else "Active"
        )
        encoded = json.dumps(attributes, sort_keys=True)
        old = current.get(row.scheme_code)
        if old and old["attributes"] == encoded:
            continue
        if old:
            db.execute(
                "update scheme_history set valid_to=?,is_current=0 where scheme_code=? and is_current=1",
                [at, row.scheme_code],
            )
        additions.append({
            'scheme_code': row.scheme_code, 'valid_from': at, 'is_current': 1,
            'attributes': encoded, 'run_id': run_id,
        })
    db.insert('scheme_history', additions)


def _changes(db: Warehouse, ctx: Context, run_id: str):
    current = {r.scheme_code: r for r in ctx.parsed.rows}
    changes = []
    for code in set(current) - set(ctx.previous):
        changes.append(
            {"change_type": "scheme_added", "scheme_code": code, "after_value": current[code].scheme_name_raw}
        )
    for code in set(ctx.previous) - set(current):
        changes.append(
            {
                "change_type": "scheme_removed",
                "scheme_code": code,
                "before_value": ctx.previous[code]["scheme_name_raw"],
            }
        )
    for code in set(current) & set(ctx.previous):
        if current[code].scheme_name_raw != ctx.previous[code]["scheme_name_raw"]:
            changes.append(
                {
                    "change_type": "scheme_renamed",
                    "scheme_code": code,
                    "before_value": ctx.previous[code]["scheme_name_raw"],
                    "after_value": current[code].scheme_name_raw,
                }
            )
    if ctx.previous_meta:
        for key in ("header_fingerprint", "category_fingerprint"):
            value = getattr(ctx.parsed, key)
            if value != ctx.previous_meta[key]:
                changes.append(
                    {"change_type": key, "before_value": ctx.previous_meta[key], "after_value": value}
                )
    # Supply the same columns for all rows.
    db.insert(
        "source_changes",
        [
            {
                "run_id": run_id,
                "change_type": c["change_type"],
                "scheme_code": c.get("scheme_code"),
                "before_value": c.get("before_value"),
                "after_value": c.get("after_value"),
            }
            for c in changes
        ],
    )


def heartbeat(db: Warehouse, now: datetime | None = None, max_hours: float = 26) -> dict:
    now = now or datetime.now(timezone.utc)
    runs = db.rows(
        "select fetched_at from pipeline_runs where status='success' and source_kind='live' order by fetched_at desc limit 1"
    )
    if not runs:
        return {"healthy": False, "age_hours": None, "reason": "No successful live run exists"}
    age = (now - datetime.fromisoformat(runs[0]["fetched_at"])).total_seconds() / 3600
    return {"healthy": 0 <= age <= max_hours, "age_hours": round(age, 2), "sla_hours": max_hours}
