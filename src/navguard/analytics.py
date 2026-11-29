"""NAV-only Growth analytics with explicit horizon and trust eligibility."""

from __future__ import annotations

import hashlib
import math
from collections import defaultdict
from datetime import date, timedelta
from statistics import median, stdev

from navguard.config import NOTICE
from navguard.warehouse import Warehouse


def calculate(points: list[dict], horizon: int, as_of: date | None = None) -> dict:
    points = sorted(points, key=lambda p: p["date"])
    if as_of is None and points:
        as_of = points[-1]["date"]
    target = as_of - timedelta(days=horizon) if as_of else None
    # A weekend/holiday may use the last observation on or before the target, at most four days away.
    starts = [p for p in points if target and p["date"] <= target and (target - p["date"]).days <= 4]
    end = points[-1] if points else None
    start = starts[-1] if starts else None
    window = [p for p in points if start and start["date"] <= p["date"] <= as_of]
    values = [float(p["nav"]) for p in window]
    full = bool(start and end and (as_of - end["date"]).days <= 4 and all(v > 0 for v in values))
    observed_scores = [p["trust_score"] for p in window if p.get("trust_score") is not None]
    score = min(observed_scores) if observed_scores else None
    low = sum(p.get("trust_score") is None or p["trust_score"] < 80 for p in window) / max(len(window), 1)
    gap_ok = all(0 < (b["date"] - a["date"]).days <= 4 for a, b in zip(window, window[1:], strict=False))
    period_return = values[-1] / values[0] - 1 if full else None
    elapsed = (end["date"] - start["date"]).days if full else 0
    cagr = (values[-1] / values[0]) ** (365 / elapsed) - 1 if full and elapsed > 365 else None
    returns = [b / a - 1 for a, b in zip(values, values[1:], strict=False)] if full and gap_ok else []
    volatility = stdev(returns) * math.sqrt(252) if len(returns) >= 2 else None
    peak, drawdown = 0, 0
    for value in values:
        peak = max(peak, value)
        if peak:
            drawdown = min(drawdown, value / peak - 1)
    yearly = []
    for p in window:
        anchor = [q for q in points if 0 <= (p["date"] - timedelta(days=365) - q["date"]).days <= 4]
        if anchor and float(anchor[-1]["nav"]) > 0:
            yearly.append(float(p["nav"]) / float(anchor[-1]["nav"]) - 1)
    return {
        "window_start": start["date"].isoformat() if start else None,
        "window_end": end["date"].isoformat() if end else None,
        "history_fingerprint": hashlib.sha256(
            "|".join(p["date"].isoformat() for p in window).encode()
        ).hexdigest(),
        "horizon_days": horizon,
        "observations": len(window),
        "period_return": period_return,
        "cagr": cagr,
        "annualized_volatility": volatility,
        "max_drawdown": drawdown if full else None,
        "rolling_1y_median": median(yearly) if yearly else None,
        "rolling_1y_positive_share": sum(v > 0 for v in yearly) / len(yearly) if yearly else None,
        "trust_score": score,
        "trust_band": "Unmeasured"
        if score is None
        else "High"
        if score >= 95
        else "Medium"
        if score >= 80
        else "Low",
        "low_trust_share": low,
        "eligible": int(full and gap_ok and score is not None and score >= 80),
        "confidence_note": "Insufficient horizon history"
        if not full
        else "Observation gaps exceed four calendar days"
        if not gap_ok
        else "Window includes Low or unmeasured trust"
        if low > 0
        else "All observed days have at least Medium trust",
    }


def refresh_analytics(db: Warehouse, horizons=(30, 90, 365, 1095)) -> int:
    rows = db.rows("""select * from (
        select o.*, p.source_kind,p.fetched_at, s.trust_score,
          row_number() over(partition by o.scheme_code,o.nav_date order by p.fetched_at desc,o.line_number) as n
        from observations o join pipeline_runs p on o.run_id=p.run_id
        left join scheme_trust s on s.run_id=o.run_id and s.scheme_code=o.scheme_code
        where o.typed_valid=1 and p.published=1 and o.option_type='Growth'
          and o.scheme_type like 'Open Ended%'
    ) t where n=1 order by scheme_code,nav_date""")
    groups = defaultdict(list)
    for row in rows:
        groups[row["scheme_code"]].append(row)
    latest_run = db.rows("select fetched_at,published from pipeline_runs order by fetched_at desc limit 1")
    db.execute("delete from analytics_metrics")
    # Do not serve an old ranking as current when the latest run fails the critical publication gate.
    if not latest_run or not latest_run[0]["published"]:
        db.commit()
        return 0
    as_of = date.fromisoformat(latest_run[0]["fetched_at"][:10])
    records = []
    trust_history = defaultdict(list)
    for row in db.rows(
        "select s.scheme_code,s.trust_score,p.fetched_at,p.published from scheme_trust s join pipeline_runs p on s.run_id=p.run_id"
    ):
        trust_history[row["scheme_code"]].append(row)
    latest_codes = {
        row["scheme_code"]
        for row in db.rows(
            "select scheme_code from observations where run_id=(select run_id from pipeline_runs order by fetched_at desc limit 1) and typed_valid=1"
        )
    }
    for code, history in groups.items():
        latest = history[-1]
        if latest["plan_type"] not in ("Direct", "Regular"):
            continue
        points = [
            {"date": date.fromisoformat(r["nav_date"]), "nav": r["nav"], "trust_score": r["trust_score"]}
            for r in history
        ]
        for horizon in horizons:
            metric = calculate(points, horizon, as_of)
            # Include controls for observations quarantined out of the NAV series.
            # Otherwise removing an invalid NAV could silently improve window trust.
            measured = [
                r
                for r in trust_history[code]
                if metric["window_start"]
                and metric["window_start"] <= r["fetched_at"][:10] <= as_of.isoformat()
            ]
            scores = [r["trust_score"] if r["published"] else 0 for r in measured]
            if scores:
                metric["trust_score"] = min(scores)
                metric["trust_band"] = (
                    "High" if min(scores) >= 95 else "Medium" if min(scores) >= 80 else "Low"
                )
                metric["low_trust_share"] = sum(s < 80 for s in scores) / len(scores)
                if min(scores) < 80:
                    metric.update(
                        eligible=0,
                        confidence_note="Window includes Low trust or a Critical publication failure",
                    )
            if code not in latest_codes:
                metric.update(
                    eligible=0,
                    confidence_note="Scheme is absent from the latest accepted file; history retained",
                )
            metric.update(
                scheme_code=code,
                scheme_name=latest["scheme_name_clean"],
                fund_house=latest["fund_house"],
                category=latest["category"],
                base_fund_name=latest["base_fund_name"],
                plan_type=latest["plan_type"],
                as_of=as_of.isoformat(),
                source_kind=latest["source_kind"],
                notice=NOTICE,
            )
            records.append(metric)
    db.insert("analytics_metrics", records)
    db.commit()
    return len(records)


def leaderboard(db: Warehouse, horizon: int = 30) -> list[dict]:
    return db.rows(
        """select *, percent_rank() over(partition by category order by period_return) as category_percentile
        from analytics_metrics where eligible=1 and horizon_days=? order by category,period_return desc""",
        [horizon],
    )


def direct_regular_gap(db: Warehouse) -> list[dict]:
    return db.rows("""with qualified as (
        select base_fund_name,fund_house,as_of,horizon_days from analytics_metrics where eligible=1
        group by base_fund_name,fund_house,as_of,horizon_days
        having sum(case when plan_type='Direct' then 1 else 0 end)=1
           and sum(case when plan_type='Regular' then 1 else 0 end)=1
        ) select d.base_fund_name,d.category,d.as_of,d.horizon_days,
        d.scheme_code as direct_code,r.scheme_code as regular_code,
        case when d.cagr is not null and r.cagr is not null then d.cagr-r.cagr else null end as cagr_gap,
        d.period_return-r.period_return as period_return_gap,
        case when d.trust_score<r.trust_score then d.trust_score else r.trust_score end as trust_score
        from analytics_metrics d join analytics_metrics r
          on d.base_fund_name=r.base_fund_name and d.fund_house=r.fund_house
          and d.horizon_days=r.horizon_days and d.as_of=r.as_of
        inner join qualified q on d.base_fund_name=q.base_fund_name and d.fund_house=q.fund_house
          and d.horizon_days=q.horizon_days and d.as_of=q.as_of
        where d.plan_type='Direct' and r.plan_type='Regular' and d.eligible=1 and r.eligible=1
          and d.history_fingerprint=r.history_fingerprint
          and d.window_start=r.window_start and d.window_end=r.window_end""")
