"""Explain a NAV's published history from retained capture and control evidence."""

from __future__ import annotations

from collections import Counter
from datetime import date, datetime, timezone
from decimal import Decimal

from navguard.config import NOTICE
from navguard.warehouse import Warehouse


def timestamp(value: str) -> datetime:
    parsed = datetime.fromisoformat(value)
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValueError("Capture/as-of timestamps must include a timezone")
    return parsed.astimezone(timezone.utc)


def trace_nav(db: Warehouse, scheme_code: str, valuation_date: str, *, as_of: str | None = None,
              limit: int = 200) -> dict:
    """Read-only lineage; an as-of view never incorporates later captures or controls."""
    if not isinstance(scheme_code, str) or not scheme_code.isascii() or not scheme_code.isdigit():
        raise ValueError("Scheme code must contain ASCII digits only")
    valuation_date = date.fromisoformat(valuation_date).isoformat()
    if not 1 <= limit <= 2000:
        raise ValueError("Trace limit must be between 1 and 2000")
    cutoff = timestamp(as_of) if as_of else None
    captures = [row for row in db.rows("select run_id,fetched_at,finished_at,published,status from pipeline_runs")
                if not cutoff or (timestamp(row["fetched_at"]) <= cutoff and row["finished_at"]
                                  and timestamp(row["finished_at"]) <= cutoff)]
    latest_capture = max(captures, key=lambda row: (timestamp(row["fetched_at"]), row["run_id"]), default=None)
    rows = db.rows("""select o.run_id,o.line_number,o.nav,o.nav_raw,o.typed_valid,o.option_type,o.scheme_type,
        p.fetched_at,p.finished_at,p.sha256,p.source_kind,p.published,p.status,s.trust_score,s.rule_coverage
        from observations o join pipeline_runs p on p.run_id=o.run_id
        left join scheme_trust s on s.run_id=o.run_id and s.scheme_code=o.scheme_code
        where o.scheme_code=? and o.nav_date=?""", [scheme_code, valuation_date])
    rows = sorted((row for row in rows if not cutoff or (timestamp(row["fetched_at"]) <= cutoff
                   and row["finished_at"] and timestamp(row["finished_at"]) <= cutoff)),
                  key=lambda row: (timestamp(row["fetched_at"]), row["run_id"], -row["line_number"]))
    versions, previous, selected = [], None, None
    for row in rows:
        controls = db.rows("""select rule_id,scope,status,dimension,severity,detail from dq_results
            where run_id=? and scope in ('file',?) order by rule_id,scope""", [row["run_id"], scheme_code])
        eligible = bool(row["typed_valid"] and row["published"] and row["nav"] is not None
                        and row["option_type"] == "Growth" and (row["scheme_type"] or "").startswith("Open Ended"))
        reasons = []
        if not row["typed_valid"]:
            reasons.append("Row failed type or uniqueness acceptance")
        if not row["published"]:
            reasons.append("Capture failed its publication gate")
        if row["option_type"] != "Growth" or not (row["scheme_type"] or "").startswith("Open Ended"):
            reasons.append("Outside the open-ended Growth analytics universe")
        delta = str(Decimal(row["nav"]) - previous) if eligible and previous is not None else None
        version = {
            "run_id": row["run_id"], "source_line": row["line_number"],
            "captured_at": row["fetched_at"], "source_kind": row["source_kind"],
            "recorded_source_sha256": row["sha256"], "nav": row["nav"], "source_nav": row["nav_raw"],
            "row_accepted": bool(row["typed_valid"]), "capture_published": bool(row["published"]),
            "history_eligible": eligible, "exclusion_reasons": reasons,
            "trust_score": row["trust_score"], "rule_coverage": row["rule_coverage"],
            "control_counts": dict(Counter(control["status"] for control in controls)),
            "failed_controls": [control for control in controls if control["status"] == "fail"],
            "delta_from_previous_published": delta,
        }
        if eligible:
            previous, selected = Decimal(row["nav"]), version
        versions.append(version)
    visible_run_ids = {row["run_id"] for row in rows}
    revisions = [row for row in db.rows("""select run_id,previous_run_id,previous_nav,revised_nav
        from nav_revisions where scheme_code=? and nav_date=?""", [scheme_code, valuation_date])
                 if row["run_id"] in visible_run_ids]
    return {
        "scheme_code": scheme_code, "valuation_date": valuation_date,
        "as_of": cutoff.isoformat() if cutoff else None,
        "as_of_basis": "Both capture and processing must have completed by the cutoff", "found": bool(rows),
        "capture_rows": len(rows), "history_truncated": len(rows) > limit,
        "latest_published_history": selected, "versions": versions[-limit:], "revisions": revisions,
        "latest_file_publication": latest_capture,
        "explanation": "Latest accepted, published open-ended Growth observation is retained. "
                       "Invalid or unpublished corrections remain visible. Current analytics can still be "
                       "withheld by the latest file gate, history requirements or window trust.",
        "integrity_note": "The recorded source digest is shown; raw bytes are not rehashed by this read-only trace.",
        "notice": NOTICE,
    }
