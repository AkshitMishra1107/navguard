"""Stateful AMFI parser. Parsing never silently invents heading context."""

from __future__ import annotations

import hashlib
import re
from dataclasses import asdict, dataclass, field
from datetime import date
from decimal import Decimal, InvalidOperation
from functools import lru_cache

from navguard.config import contract, load_yaml

CATEGORY = re.compile(
    r"^(?P<kind>(?:Open Ended|Close Ended|Closed Ended|Interval).*?Schemes?)\s*\((?P<detail>.+)\)\s*$", re.I
)
MONTHS = {m: i for i, m in enumerate("Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split(), 1)}


def parse_date(value: str) -> date | None:
    try:
        day, month, year = value.strip().split("-")
        return date(int(year), MONTHS[month.title()], int(day))
    except (ValueError, KeyError):
        return None


def decimal_nav(value: str) -> Decimal | None:
    try:
        result = Decimal(value)
        return result if result.is_finite() and abs(result) < Decimal("100000000000000") else None
    except InvalidOperation:
        return None


@lru_cache(maxsize=1)
def name_mappings() -> dict:
    return load_yaml("rulebook/name_mappings.yml")


def infer_plan(name: str) -> str:
    mapping = name_mappings()
    return next(
        (label for label, pattern in mapping["plan_patterns"].items() if re.search(pattern, name, re.I)),
        mapping["unclassified"],
    )


def infer_option(name: str) -> str:
    mapping = name_mappings()
    return next(
        (label for label, pattern in mapping["option_patterns"].items() if re.search(pattern, name, re.I)),
        mapping["unclassified"],
    )


def base_name(name: str) -> str:
    mapping = name_mappings()
    value = re.sub(mapping["base_name_remove_notes"], "", name, flags=re.I)
    tokens = "|".join(re.escape(token) for token in mapping["base_name_remove_tokens"])
    value = re.sub(r"\b(?:" + tokens + r")\b", "", value, flags=re.I)
    return re.sub(r"\s+", " ", value).strip(" -").casefold()


@dataclass
class NavRow:
    line_number: int
    raw_line: str
    scheme_code: str
    isin_payout_growth: str | None
    isin_reinvestment: str | None
    scheme_name_raw: str
    plan_raw: str
    option_raw: str
    nav_raw: str
    nav_date_raw: str
    fund_house: str | None
    category_raw: str | None
    scheme_type: str = "Unknown"
    category_group: str = "Unknown"
    category: str = "Unknown"

    @property
    def nav(self) -> Decimal | None:
        return decimal_nav(self.nav_raw)

    @property
    def nav_date(self) -> date | None:
        return parse_date(self.nav_date_raw)

    @property
    def plan_type(self) -> str:
        return infer_plan(self.plan_raw) if self.plan_raw else infer_plan(self.scheme_name_raw)

    @property
    def option_type(self) -> str:
        return infer_option(self.option_raw) if self.option_raw else infer_option(self.scheme_name_raw)

    @property
    def typed_valid(self) -> bool:
        return bool(
            re.fullmatch(r"[0-9]+", self.scheme_code)
            and self.nav is not None
            and self.nav >= 0
            and self.nav_date
            and self.scheme_name_raw
            and self.fund_house
            and self.category_raw
            and self.nav.as_tuple().exponent >= -4
        )

    def record(self) -> dict:
        record = asdict(self)
        record.update(
            nav=str(self.nav) if self.nav is not None else None,
            nav_date=self.nav_date.isoformat() if self.nav_date else None,
            plan_type=self.plan_type,
            option_type=self.option_type,
            scheme_name_clean=" ".join(self.scheme_name_raw.split()),
            base_fund_name=base_name(self.scheme_name_raw),
            typed_valid=int(self.typed_valid),
        )
        return record


@dataclass
class ParseResult:
    rows: list[NavRow] = field(default_factory=list)
    rejected: list[dict] = field(default_factory=list)
    headings: list[str] = field(default_factory=list)
    categories: list[str] = field(default_factory=list)
    header: str | None = None
    layout: str | None = None
    header_lines: int = 0
    nonblank_lines: int = 0

    @property
    def accounting_ok(self) -> bool:
        return self.nonblank_lines == self.header_lines + len(self.headings) + len(self.rows) + len(
            self.rejected
        )

    @property
    def header_fingerprint(self) -> str:
        return hashlib.sha256((self.header or "").encode()).hexdigest()

    @property
    def category_fingerprint(self) -> str:
        return hashlib.sha256("\n".join(self.categories).encode()).hexdigest()


def parse(text: str) -> ParseResult:
    result = ParseResult()
    layouts = contract()["layouts"]
    category = fund_house = None
    header_seen = False
    expected_fields = 0
    for number, raw in enumerate(text.lstrip("\ufeff").splitlines(), 1):
        line = raw.strip()
        if not line:
            continue
        result.nonblank_lines += 1
        if ";" not in line:
            result.headings.append(line)
            if CATEGORY.match(line):
                category, fund_house = line, None
                result.categories.append(line)
            else:
                fund_house = line
            continue
        fields = [f.strip() for f in line.split(";")]
        if not header_seen:
            # The first delimited line must be a registered header. Never guess a layout from row length.
            header_seen = True
            for name, columns in layouts.items():
                if fields == columns:
                    result.layout, expected_fields = name, len(columns)
                    result.header, result.header_lines = line, 1
                    break
            if result.layout:
                continue
        reason = None
        if result.layout is None:
            reason = "R-STR-01"
        elif fields[0] == "Scheme Code":
            reason = "R-STR-01"
        elif len(fields) != expected_fields:
            reason = "R-STR-02"
        elif not category or not fund_house:
            reason = "R-STR-03"
        if reason:
            result.rejected.append({"line_number": number, "raw_line": raw, "reason": reason})
            continue
        code, payout, reinvestment, name = fields[:4]
        plan, option = fields[4:6] if expected_fields == 8 else ("", "")
        match = CATEGORY.match(category)
        detail = match["detail"]
        group, _, leaf = detail.partition(" - ")
        result.rows.append(
            NavRow(
                number,
                raw,
                code,
                None if payout in ("", "-") else payout,
                None if reinvestment in ("", "-") else reinvestment,
                name,
                plan,
                option,
                fields[-2],
                fields[-1],
                fund_house,
                category,
                match["kind"].strip(),
                group.strip(),
                (leaf or group).strip(),
            )
        )
    return result
