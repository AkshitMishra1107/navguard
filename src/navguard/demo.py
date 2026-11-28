"""Deterministic, visibly fictional demonstration and fault drills."""

from __future__ import annotations

import math
from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal
from pathlib import Path

from navguard.analytics import refresh_analytics
from navguard.capture import capture_bytes
from navguard.config import contract
from navguard.parser import parse
from navguard.pipeline import process_capture
from navguard.quality import isin_valid
from navguard.warehouse import Warehouse


def synthetic_isin(number: int) -> str:
    base = "IN" + f"{number:09d}"
    return next(base + str(digit) for digit in range(10) if isin_valid(base + str(digit)))


def sample(day: date, offset: int = 0) -> str:
    lines = [";".join(contract()["layouts"]["extended_v2"]), ""]
    for category_index, category in enumerate(
        ("Equity Scheme - Flexi Cap Fund", "Debt Scheme - Liquid Fund")
    ):
        lines.append(f"Open Ended Schemes({category})")
        for fund_index, fund in enumerate(("Cedar", "Harbor", "Maple")):
            lines.append(f"Example {fund} Asset Management (SYNTHETIC)")
            for plan_index, plan in enumerate(("Direct", "Regular")):
                identifier = 900001 + category_index * 6 + fund_index * 2 + plan_index
                daily = (0.00035 if category_index == 0 else 0.00015) - plan_index * 0.000015
                nav = Decimal(
                    str(
                        100
                        * math.exp(
                            daily * offset
                            + (0.003 if category_index == 0 else 0.00002) * math.sin(offset / 7 + fund_index)
                        )
                    )
                ).quantize(Decimal("0.0001"))
                lines.append(
                    f"{identifier};{synthetic_isin(identifier)};-;Example {fund} {'Equity' if category_index == 0 else 'Liquid'} {plan} Growth;{plan} Plan;Growth;{nav};{day.strftime('%d-%b-%Y')}"
                )
        lines.append("")
    return "\n".join(lines) + "\n"


def build_demo(db: Warehouse, root: Path, days: int = 100, end: date = date(2026, 11, 28)) -> dict:
    if db.rows("select run_id from pipeline_runs limit 1"):
        raise ValueError(
            "Demo database already has runs. Use a new --data-dir; nothing is deleted automatically"
        )
    if days < 10:
        raise ValueError("Use at least ten demo days")
    start = end - timedelta(days=days - 1)
    drills = []
    for offset in range(days):
        day = start + timedelta(days=offset)
        clean = sample(day, offset)
        reference = parse(clean)
        db.insert(
            "historical_reference",
            [
                {
                    "scheme_code": r.scheme_code,
                    "nav_date": r.nav_date.isoformat(),
                    "nav": str(r.nav),
                    "source": "synthetic://expected-fixture",
                    "evidence_path": "src/navguard/demo.py",
                }
                for r in reference.rows
            ],
        )
        db.commit()
        text = clean
        if offset == days // 4:
            text += reference.rows[0].raw_line + "\n"
            drills.append({"date": day.isoformat(), "fault": "duplicated row", "rule": "R-UNQ-01"})
        if offset == days // 2:
            text = text.replace(reference.rows[0].nav_raw, "-10.0000", 1)
            drills.append({"date": day.isoformat(), "fault": "negative NAV", "rule": "R-VAL-01"})
        if offset == 3 * days // 4:
            text = text.replace(reference.rows[0].isin_payout_growth, "INVALIDISIN", 1)
            drills.append({"date": day.isoformat(), "fault": "corrupted ISIN", "rule": "R-VAL-03"})
        at = datetime.combine(day, time(18), timezone.utc)
        metadata = capture_bytes(text.encode(), root, fetched_at=at, trigger_kind="synthetic_demo")
        process_capture(db, metadata, processed_at=at + timedelta(seconds=2))
    count = refresh_analytics(db)
    return {
        "mode": "synthetic",
        "days": days,
        "runs": len(db.rows("select run_id from pipeline_runs")),
        "analytics_rows": count,
        "drills": drills,
        "backend": db.backend,
        "notice": "All schemes, NAVs, references, runs and incidents are fictional test fixtures. No live operating-history claim.",
    }
