"""Rulebook-dispatched controls. Unavailable evidence is skipped, never passed."""

from __future__ import annotations

import re
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from decimal import Decimal
from statistics import median

from navguard.config import rules, thresholds
from navguard.parser import NavRow, ParseResult, infer_option, infer_plan


def isin_valid(value: str) -> bool:
    if not re.fullmatch(r"[A-Z]{2}[A-Z0-9]{9}[0-9]", value):
        return False
    digits = "".join(str(ord(c) - 55) if c.isalpha() else c for c in value)
    total = 0
    for offset, char in enumerate(reversed(digits)):
        number = int(char) * (2 if offset % 2 else 1)
        total += number // 10 + number % 10
    return total % 10 == 0


def business_age(start: date, end: date, holidays: list[str]) -> int:
    if start >= end:
        return 0
    # Only used for active observations; dormant rows are filtered first.
    return sum(
        1
        for i in range(1, (end - start).days + 1)
        if (start + timedelta(days=i)).weekday() < 5
        and (start + timedelta(days=i)).isoformat() not in holidays
    )


@dataclass
class Context:
    parsed: ParseResult
    as_of: date
    fetched_at: datetime
    processed_at: datetime
    previous: dict[str, dict] = field(default_factory=dict)
    prior_navs: dict[tuple[str, str], dict] = field(default_factory=dict)
    baseline_counts: list[int] = field(default_factory=list)
    previous_meta: dict | None = None
    historical: dict[tuple[str, str], Decimal] = field(default_factory=dict)
    spot_checks: dict[tuple[str, str], Decimal] = field(default_factory=dict)
    expected_reference_schemes: set[str] = field(default_factory=set)
    core_count: int | None = None
    settings: dict = field(default_factory=thresholds)
    indexes: dict = field(default_factory=dict, repr=False)

    def accepted(self, row: NavRow) -> bool:
        return bool(
            row.typed_valid
            and row.nav_date >= date(1990, 1, 1)
            and row.nav_date <= self.as_of + timedelta(days=self.settings["future_tolerance_days"])
            and (row.nav > 0 or row.scheme_code in self.settings["zero_nav_allowlist"])
        )

    @property
    def accepted_rows(self) -> list[NavRow]:
        seen = set()
        result = []
        for row in self.parsed.rows:
            key = (row.scheme_code, row.nav_date)
            if self.accepted(row) and key not in seen:
                result.append(row)
                seen.add(key)
        return result


def _file_check(check: str, ctx: Context) -> tuple[bool | None, object, str]:
    parsed, settings = ctx.parsed, ctx.settings
    rejects = Counter(r["reason"] for r in parsed.rejected)
    previous = ctx.previous
    count = len(parsed.rows)
    if check == "header":
        return (
            bool(parsed.layout) and not rejects["R-STR-01"],
            parsed.layout,
            "Registered header; unknown and repeated headers fail",
        )
    if check == "field_count":
        return not rejects["R-STR-02"], rejects["R-STR-02"], "Rejected field-count rows"
    if check == "heading_context":
        return not rejects["R-STR-03"], rejects["R-STR-03"], "Missing section context is quarantined"
    if check == "volume":
        if not ctx.baseline_counts:
            return None, None, "No previous daily count baseline"
        baseline = median(ctx.baseline_counts[-14:])
        change = abs(count - baseline) / max(baseline, 1)
        return change <= settings["volume_fraction"], change, "Deviation from prior daily median"
    if check == "accounting":
        return parsed.accounting_ok, parsed.nonblank_lines, "Header + heading + parsed + rejected = nonblank"
    if check == "reject_rate":
        rate = len(parsed.rejected) / max(1, count + len(parsed.rejected))
        return rate <= settings["max_reject_fraction"], rate, "Structural quarantine fraction"
    if check == "missing_labels":
        if parsed.layout != "extended_v2" or not count:
            return None, None, "Labels are not supplied in legacy layout or file has no rows"
        rate = sum(not r.plan_raw or not r.option_raw for r in parsed.rows) / count
        return rate <= settings["missing_labels_fraction"], rate, "Empty plan or option labels"
    if check == "dropped_schemes":
        if not previous:
            return None, None, "No prior observation"
        missing = set(previous) - {r.scheme_code for r in parsed.rows}
        return not missing, len(missing), "Removed scheme keys; history retained"
    if check == "nonempty":
        return count > 0, count, "Parsed scheme rows"
    if check == "fund_house_coverage":
        if not previous:
            return None, None, "No prior fund-house universe"
        missing = {r["fund_house"] for r in previous.values()} - {r.fund_house for r in parsed.rows}
        return not missing, sorted(missing), "Previously observed fund houses absent today"
    if check == "lines_unique":
        duplicates = count - len({r.raw_line for r in parsed.rows})
        return duplicates == 0, duplicates, "Exact repeated scheme rows"
    if check == "pipeline_age":
        hours = (ctx.processed_at - ctx.fetched_at).total_seconds() / 3600
        return (
            hours <= settings["freshness_hours"],
            hours,
            "Capture-to-processing hours; heartbeat covers missed capture",
        )
    if check == "unchanged":
        if not ctx.previous_meta:
            return None, None, "No previous file"
        unchanged = bool(ctx.previous_meta.get("unchanged_since"))
        if not unchanged:
            return True, False, "File content changed"
        hours = (
            ctx.fetched_at - datetime.fromisoformat(ctx.previous_meta["unchanged_since"])
        ).total_seconds() / 3600
        return (
            hours <= settings["freshness_hours"],
            hours,
            "Same content duration; one unchanged run is not an error",
        )
    if check == "chronological":
        return (
            ctx.processed_at >= ctx.fetched_at,
            ctx.processed_at.isoformat(),
            "Processing timestamp follows capture",
        )
    if check == "category_change":
        if not ctx.previous_meta:
            return None, None, "No prior category fingerprint"
        same = parsed.category_fingerprint == ctx.previous_meta["category_fingerprint"]
        return same, parsed.category_fingerprint, "Category changes are nonbreaking and separately logged"
    if check == "core_reconciliation":
        expected = len(ctx.accepted_rows)
        if ctx.core_count is None:
            return None, expected, "Core load count not yet available"
        return (
            expected == ctx.core_count,
            ctx.core_count,
            f"Expected accepted unique staging rows: {expected}",
        )
    raise ValueError(f"Unimplemented file check {check}")


def _scheme_check(
    check: str, row: NavRow, siblings: list[NavRow], ctx: Context
) -> tuple[bool | None, object, str]:
    settings, today = ctx.settings, ctx.as_of
    previous = ctx.previous.get(row.scheme_code)
    isins = [x for x in (row.isin_payout_growth, row.isin_reinvestment) if x]
    if check == "required":
        return (
            bool(row.scheme_code and row.nav_raw and row.nav_date_raw),
            None,
            "Natural key NAV and date are populated",
        )
    if check == "name_present":
        return bool(row.scheme_name_raw), row.scheme_name_raw, "Source scheme name"
    if check == "nav":
        valid = row.nav is not None and (
            row.nav > 0 or (row.nav == 0 and row.scheme_code in settings["zero_nav_allowlist"])
        )
        return (
            valid,
            row.nav_raw,
            "Zero requires explicit scheme allow-list; negative and nonfinite values fail",
        )
    if check == "date":
        valid = row.nav_date is not None and row.nav_date <= today + timedelta(
            days=settings["future_tolerance_days"]
        )
        return valid, row.nav_date_raw, "Parse date and compare with capture date"
    if check in ("isin_format", "isin_luhn"):
        if not isins:
            return None, None, "No supplied ISIN"
        valid = all(
            isin_valid(i) if check == "isin_luhn" else bool(re.fullmatch(r"[A-Z]{2}[A-Z0-9]{9}[0-9]", i))
            for i in isins
        )
        return valid, isins, "Supplied identifier format/check digit"
    if check == "scheme_code":
        return bool(re.fullmatch(r"[0-9]+", row.scheme_code)), row.scheme_code, "Numeric natural key"
    if check in ("plan_label", "option_label"):
        raw = row.plan_raw if check == "plan_label" else row.option_raw
        if not raw:
            return None, None, "Source label absent"
        allowed = (
            {"direct plan", "regular plan", "direct", "regular"}
            if check == "plan_label"
            else {"growth", "growth option", "idcw payout", "idcw reinvestment", "bonus"}
        )
        return raw.casefold() in allowed, raw, "Registered label vocabulary"
    if check == "nav_precision":
        return (
            row.nav is not None and row.nav.as_tuple().exponent >= -4,
            row.nav_raw,
            "At most four decimal places",
        )
    if check == "date_floor":
        return (
            row.nav_date is not None and row.nav_date >= date(1990, 1, 1),
            row.nav_date_raw,
            "Date floor 1990-01-01",
        )
    if check == "nav_unique":
        key = row.nav_date or row.nav_date_raw
        count = sum((r.nav_date or r.nav_date_raw) == key for r in siblings)
        return count == 1, count, "Rows at scheme/date grain, including identical duplicates"
    if check == "isin_unique":
        if not isins:
            return None, None, "No supplied ISIN"
        if ctx.indexes.get("prepared"):
            codes = set().union(*(ctx.indexes["isin_owners"].get(isin, set()) for isin in isins))
        else:
            codes = {
                r.scheme_code
                for r in ctx.parsed.rows
                if set(isins) & {r.isin_payout_growth, r.isin_reinvestment}
            }
        return len(codes) == 1, sorted(codes), "ISIN-to-natural-key mapping"
    if check == "isin_slots_distinct":
        if len(isins) < 2:
            return None, None, "Fewer than two supplied ISIN slots"
        return len(set(isins)) == 2, isins, "Payout and reinvestment identifiers"
    if check == "active_freshness":
        if not row.nav_date or (today - row.nav_date).days > settings["dormant_days"]:
            return None, None, "Invalid date or dormant scheme; no active freshness alert"
        age = business_age(row.nav_date, today, settings["holidays"])
        window = settings["category_age_days"].get(row.category, settings["active_nav_age_days"])
        return age <= window, age, f"Business-day age; allowed {window}"
    if check == "dormant_classification":
        if not row.nav_date:
            return None, None, "Date unavailable"
        dormant = (today - row.nav_date).days > settings["dormant_days"]
        return (
            True,
            "Dormant" if dormant else "Active",
            "Classification only; dormant is not itself a failure",
        )
    if check == "name_labels":
        comparisons = []
        if row.plan_raw and infer_plan(row.scheme_name_raw) != "Unknown":
            comparisons.append(infer_plan(row.plan_raw) == infer_plan(row.scheme_name_raw))
        if row.option_raw and infer_option(row.scheme_name_raw) != "Unknown":
            comparisons.append(infer_option(row.option_raw) == infer_option(row.scheme_name_raw))
        return (all(comparisons) if comparisons else None), None, "Name inference versus explicit labels"
    if check in ("classification_change", "isin_change", "plan_change"):
        if previous is None:
            return None, None, "No prior scheme observation"
        keys = {
            "classification_change": ("fund_house", "category_raw"),
            "isin_change": ("isin_payout_growth", "isin_reinvestment"),
            "plan_change": ("plan_type",),
        }[check]
        return all(previous[k] == getattr(row, k) for k in keys), list(keys), "Versioned metadata comparison"
    if check == "canonical_whitespace":
        return (
            row.scheme_name_raw == " ".join(row.scheme_name_raw.split()),
            row.scheme_name_raw,
            "Raw label retained after normalization",
        )
    if check == "revision":
        key = (row.scheme_code, row.nav_date.isoformat() if row.nav_date else "")
        prior = ctx.prior_navs.get(key)
        if prior is None or row.nav is None:
            return None, None, "No earlier observation for same scheme/date"
        return row.nav == Decimal(prior["nav"]), row.nav_raw, f"Previous NAV: {prior['nav']}"
    if check == "outlier":
        if row.option_type != "Growth":
            return None, None, "NAV-only outliers exclude distribution options"
        if ctx.indexes.get("prepared"):
            z = ctx.indexes["outlier_z"].get(row.line_number)
            if z is None:
                return None, None, "Insufficient comparable Growth peers or previous NAV gap"
            return (
                abs(z) <= settings["outlier_z"],
                z,
                "Robust category z-score; threshold requires labelled precision review",
            )
        peers = []
        own_return = None
        for peer in ctx.parsed.rows:
            prior = ctx.previous.get(peer.scheme_code)
            if (
                peer.option_type != "Growth"
                or peer.category != row.category
                or peer.nav_date != row.nav_date
                or not prior
                or not peer.nav_date
                or peer.nav is None
                or peer.nav <= 0
            ):
                continue
            old_date = date.fromisoformat(prior["nav_date"]) if prior.get("nav_date") else None
            if (
                not old_date
                or not 0 < (peer.nav_date - old_date).days <= settings["max_return_gap_days"]
                or Decimal(prior["nav"]) <= 0
            ):
                continue
            value = float(peer.nav / Decimal(prior["nav"]) - 1)
            peers.append(value)
            if peer.scheme_code == row.scheme_code:
                own_return = value
        if own_return is None or len(peers) < settings["outlier_min_peers"]:
            return None, None, "Insufficient comparable Growth peers or previous NAV gap"
        center = median(peers)
        mad = median(abs(p - center) for p in peers)
        floor = settings["category_mad_floor"].get(row.category, settings["mad_floor"])
        z = (own_return - center) / (1.4826 * max(mad, floor))
        return (
            abs(z) <= settings["outlier_z"],
            z,
            "Robust category z-score; threshold requires labelled precision review",
        )
    if check in ("cross_source", "spot_check", "reference_coverage"):
        key = (row.scheme_code, row.nav_date.isoformat() if row.nav_date else "")
        evidence = ctx.spot_checks if check == "spot_check" else ctx.historical
        if check == "reference_coverage":
            if row.scheme_code not in ctx.expected_reference_schemes:
                return None, None, "Scheme outside configured historical universe"
            return key in evidence, key[1], "Historical key coverage"
        if key not in evidence:
            return None, None, "Reference evidence not collected; cannot claim accuracy"
        return (
            row.nav == evidence[key],
            str(evidence[key]),
            "Independent issuer reference"
            if check == "spot_check"
            else "AMFI-to-AMFI reconciliation is not independent validation",
        )
    raise ValueError(f"Unimplemented scheme check {check}")


def prepare_indexes(ctx: Context):
    owners = defaultdict(set)
    peers = defaultdict(list)
    own = {}
    for row in ctx.parsed.rows:
        for isin in (row.isin_payout_growth, row.isin_reinvestment):
            if isin:
                owners[isin].add(row.scheme_code)
        prior = ctx.previous.get(row.scheme_code)
        day, nav = row.nav_date, row.nav
        if (
            row.option_type != "Growth"
            or not day
            or nav is None
            or nav <= 0
            or not prior
            or not prior.get("nav_date")
        ):
            continue
        old_day = date.fromisoformat(prior["nav_date"])
        if not 0 < (day - old_day).days <= ctx.settings["max_return_gap_days"] or Decimal(prior["nav"]) <= 0:
            continue
        if (ctx.as_of - day).days > ctx.settings["dormant_days"]:
            continue
        value = float(nav / Decimal(prior["nav"]) - 1)
        group = (row.category, day)
        peers[group].append(value)
        own[row.line_number] = (group, value)
    statistics = {}
    for group, values in peers.items():
        if len(values) >= ctx.settings["outlier_min_peers"]:
            center = median(values)
            mad = median(abs(value - center) for value in values)
            floor = ctx.settings["category_mad_floor"].get(group[0], ctx.settings["mad_floor"])
            statistics[group] = (center, 1.4826 * max(mad, floor))
    scores = {
        line: (value - statistics[group][0]) / statistics[group][1]
        for line, (group, value) in own.items()
        if group in statistics
    }
    ctx.indexes = {"prepared": True, "isin_owners": owners, "outlier_z": scores}


def evaluate(ctx: Context) -> list[dict]:
    prepare_indexes(ctx)
    results = []
    grouped = defaultdict(list)
    for row in ctx.parsed.rows:
        grouped[row.scheme_code or f"line:{row.line_number}"].append(row)
    for rule in rules():
        scopes = {"file": []} if rule["scope"] == "file" else grouped
        if not scopes:
            scopes = {"file": []}
        for scope, rows_in_scope in scopes.items():
            if rule["scope"] == "file":
                passed, value, detail = _file_check(rule["check"], ctx)
            elif not rows_in_scope:
                passed, value, detail = None, None, "No scheme rows; file-level empty check covers this"
            else:
                outcomes = [_scheme_check(rule["check"], row, rows_in_scope, ctx) for row in rows_in_scope]
                failures = [o for o in outcomes if o[0] is False]
                applicable = [o for o in outcomes if o[0] is not None]
                passed, value, detail = (
                    failures[0] if failures else applicable[0] if applicable else outcomes[0]
                )
            results.append(
                {
                    "rule_id": rule["id"],
                    "scope": scope,
                    "status": "skipped" if passed is None else "pass" if passed else "fail",
                    "dimension": rule["dimension"],
                    "severity": rule["severity"],
                    "value": str(value) if value is not None else None,
                    "threshold": str(rule.get("threshold", "See rulebook/thresholds.yml")),
                    "detail": detail,
                }
            )
    return results


def trust_scores(results: list[dict], codes: set[str], settings: dict | None = None) -> list[dict]:
    settings = settings or thresholds()
    weights = settings["weights"]
    output = []
    by_scope = defaultdict(list)
    for result in results:
        by_scope[result["scope"]].append(result)
    for code in sorted(codes):
        applicable = by_scope.get("file", []) + by_scope.get(code, [])
        measured = [r for r in applicable if r["status"] != "skipped"]
        fractions = {}
        for dimension in weights:
            group = [r for r in measured if r["dimension"] == dimension]
            if group:
                fractions[dimension] = sum(r["status"] == "pass" for r in group) / len(group)
        denominator = sum(weights[d] for d in fractions)
        score = (
            round(100 * sum(weights[d] * p for d, p in fractions.items()) / denominator, 2)
            if denominator
            else None
        )
        band = (
            "Unmeasured"
            if score is None
            else "High"
            if score >= settings["trust_bands"]["high"]
            else "Medium"
            if score >= settings["trust_bands"]["medium"]
            else "Low"
        )
        output.append(
            {
                "scheme_code": code,
                "trust_score": score,
                "trust_band": band,
                "rule_coverage": len(measured) / max(len(applicable), 1),
                "dimension_coverage": len(fractions) / len(weights),
                "applicable_rules": len(measured),
                "skipped_rules": len(applicable) - len(measured),
            }
        )
    return output
