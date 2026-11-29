"""Bounded historical requests and strictly validated reference imports."""

from __future__ import annotations

import csv
import time
from datetime import date, timedelta
from pathlib import Path
from urllib.parse import urlencode

from navguard.capture import capture_bytes, fetch
from navguard.parser import decimal_nav, parse_date
from navguard.warehouse import Warehouse


def windows(start: date, end: date):
    if start > end:
        raise ValueError("Start must not follow end")
    while start <= end:
        stop = min(end, start + timedelta(days=89))
        yield start, stop
        start = stop + timedelta(days=1)


def import_reference(db: Warehouse, path: Path, independent: bool = False) -> int:
    records = list(csv.DictReader(path.open(encoding="utf-8-sig", newline="")))
    table = "spot_checks" if independent else "historical_reference"
    prepared = []
    for record in records:
        required = {"scheme_code", "nav_date", "nav", "source", "evidence_path"}
        if independent:
            required |= {"checked_at", "reviewer"}
        if not required <= record.keys() or any(not record[k] for k in required):
            raise ValueError(f"Reference CSV requires populated fields: {sorted(required)}")
        parsed_date = date.fromisoformat(record["nav_date"])
        value = decimal_nav(record["nav"])
        if not record["scheme_code"].isdigit() or value is None or value < 0:
            raise ValueError("Invalid scheme code or NAV in reference")
        prepared.append(
            {k: record[k] for k in required} | {"nav": str(value), "nav_date": parsed_date.isoformat()}
        )
    if len({(r["scheme_code"], r["nav_date"]) for r in prepared}) != len(prepared):
        raise ValueError("Duplicate reference keys; resolve conflicts before import")
    db.execute("begin transaction")
    try:
        for record in prepared:
            db.execute(
                f"delete from {table} where scheme_code=? and nav_date=?",
                [record["scheme_code"], record["nav_date"]],
            )
        db.insert(table, prepared)
        db.commit()
    except Exception:
        db.connection.rollback()
        raise
    return len(prepared)


def parse_historical(body: bytes) -> list[dict]:
    allowed = {
        (
            "Scheme Code",
            "Scheme Name",
            "ISIN Div Payout/ ISIN Growth",
            "ISIN Div Reinvestment",
            "Net Asset Value",
            "Repurchase Price",
            "Sale Price",
            "Date",
        ),
        (
            "Scheme Code",
            "ISIN Div Payout/ ISIN Growth",
            "ISIN Div Reinvestment",
            "Scheme Name",
            "Net Asset Value",
            "Date",
        ),
        (
            "Scheme Code",
            "Scheme Name",
            "ISIN Div Payout/ ISIN Growth",
            "ISIN Div Reinvestment",
            "Net Asset Value",
            "Date",
        ),
    }
    columns, records = None, []
    for raw in body.decode("utf-8-sig").splitlines():
        if ";" not in raw:
            continue
        fields = [s.strip().replace("Payout/ISIN", "Payout/ ISIN") for s in raw.split(";")]
        if columns is None:
            if tuple(fields) not in allowed:
                raise ValueError("Unregistered historical header; review the source layout")
            columns = fields
            continue
        if fields == columns:
            continue
        if len(fields) != len(columns):
            raise ValueError("Malformed historical row; entire reference import stopped")
        row = dict(zip(columns, fields, strict=True))
        value, day = decimal_nav(row["Net Asset Value"]), parse_date(row["Date"])
        if value is None or value < 0 or day is None or not row["Scheme Code"].isdigit():
            raise ValueError("Invalid typed historical row; reference import stopped")
        records.append({"scheme_code": row["Scheme Code"], "nav_date": day.isoformat(), "nav": str(value)})
    if not columns or not records:
        raise ValueError("No historical rows returned")
    return records


def backfill(db: Warehouse, root: Path, fund_house: int, start: date, end: date) -> int:
    total = 0
    for number, (first, last) in enumerate(windows(start, end)):
        if number:
            time.sleep(1)
        url = "https://portal.amfiindia.com/DownloadNAVHistoryReport_Po.aspx?" + urlencode(
            {
                "mf": fund_house,
                "tp": 1,
                "frmdt": first.strftime("%d-%b-%Y"),
                "todt": last.strftime("%d-%b-%Y"),
            }
        )
        body, status = fetch(url)
        capture = capture_bytes(body, root / "history", source_kind="live", url=url, status=status)
        records = parse_historical(body)
        path = Path(capture["raw_path"]).with_suffix(".csv")
        with path.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(
                handle, fieldnames=["scheme_code", "nav_date", "nav", "source", "evidence_path"]
            )
            writer.writeheader()
            writer.writerows(dict(r, source=url, evidence_path=capture["raw_path"]) for r in records)
        total += import_reference(db, path)
    return total
