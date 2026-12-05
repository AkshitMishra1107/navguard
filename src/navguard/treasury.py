"""Bounded, auditable extraction of U.S. Treasury SLGS demand-deposit rates."""

from __future__ import annotations

import hashlib
import json
import math
import os
import time
import uuid
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Callable, Iterable, Iterator
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlparse
from urllib.request import Request, urlopen

SOURCE_ENDPOINT = (
    "https://api.fiscaldata.treasury.gov/services/api/fiscal_service/"
    "v1/accounting/od/slgs_demand_deposit_rates"
)
SOURCE_DOCUMENTATION = "https://fiscaldata.treasury.gov/datasets/slgs-daily-rate-table/"
API_DOCUMENTATION = "https://fiscaldata.treasury.gov/api-documentation/"
SOURCE_NAME = "U.S. Treasury Fiscal Data"
SOURCE_DATASET = "SLGS Daily Rate Table — Demand Deposit Rate"
SOURCE_SERIES = "annualized effective rate for demand-deposit securities"
MAX_WINDOW_DAYS = 90
MAX_SOURCE_AGE_DAYS = 7
MAX_PAGES = 5
MAX_PAGE_SIZE = 250
MAX_RESPONSE_BYTES = 1_048_576
REQUEST_TIMEOUT_SECONDS = 15
MAX_RUN_SECONDS = 90
FIELDS = "record_date,annualized_effective_rate,daily_factor,src_line_nbr"
TRANSIENT_HTTP_CODES = {429, 500, 502, 503, 504}


class TreasuryDataError(ValueError):
    """Safe, machine-readable extraction failure without server body details."""

    def __init__(
        self,
        code: str,
        *,
        raw_body: bytes | None = None,
        page_number: int | None = None,
        source_age_days: int | None = None,
    ) -> None:
        super().__init__(code)
        self.code = code
        self.raw_body = raw_body
        self.page_number = page_number
        self.source_age_days = source_age_days


@dataclass(frozen=True)
class RawPage:
    page_number: int
    url: str
    body: bytes
    rows: list[dict]
    page_count: int
    total_count: int
    total_pages: int
    next_link: str | None = None


@dataclass(frozen=True)
class NormalizedRecords:
    records: list[dict[str, str]]
    duplicate_count: int


def utcnow() -> datetime:
    """Return an aware UTC timestamp for receipts and freshness checks."""

    return datetime.now(timezone.utc)


def default_window(now: datetime | None = None, days: int = MAX_WINDOW_DAYS) -> tuple[date, date]:
    captured = _aware_utc(now or utcnow())
    if not 1 <= days <= MAX_WINDOW_DAYS:
        raise TreasuryDataError("invalid_window_days")
    end = captured.date()
    return end - timedelta(days=days - 1), end


def _aware_utc(value: datetime) -> datetime:
    if value.tzinfo is None or value.utcoffset() is None:
        raise TreasuryDataError("timezone_required")
    return value.astimezone(timezone.utc)


def _validate_window(start_date: date, end_date: date, today: date) -> None:
    if not isinstance(start_date, date) or not isinstance(end_date, date):
        raise TreasuryDataError("invalid_window_date")
    if start_date > end_date:
        raise TreasuryDataError("invalid_window_order")
    if (end_date - start_date).days + 1 > MAX_WINDOW_DAYS:
        raise TreasuryDataError("window_exceeds_90_days")
    if end_date > today:
        raise TreasuryDataError("future_window")


def _safe_int(value: object, *, minimum: int = 0) -> int:
    if isinstance(value, bool):
        raise ValueError
    if isinstance(value, int):
        parsed = value
    elif isinstance(value, str) and value.strip().isdigit():
        parsed = int(value.strip())
    else:
        raise ValueError
    if parsed < minimum:
        raise ValueError
    return parsed


def _request_url(start_date: date, end_date: date, page_number: int, page_size: int) -> str:
    filters = f"record_date:gte:{start_date.isoformat()},record_date:lte:{end_date.isoformat()}"
    query = urlencode([
        ("fields", FIELDS),
        ("filter", filters),
        ("sort", "record_date"),
        ("format", "json"),
        ("page[number]", str(page_number)),
        ("page[size]", str(page_size)),
    ])
    return f"{SOURCE_ENDPOINT}?{query}"


def _fetch_page(url: str, page_number: int, timeout: float) -> tuple[bytes, dict]:
    request = Request(
        url,
        headers={
            "Accept": "application/json",
            "User-Agent": "NAVGuard/0.2 (public Treasury Fiscal Data; bounded daily extraction)",
        },
        method="GET",
    )
    try:
        with urlopen(request, timeout=timeout) as response:
            status = getattr(response, "status", 200)
            final_url = response.geturl()
            body = response.read(MAX_RESPONSE_BYTES + 1)
    except HTTPError as exc:
        if exc.code in TRANSIENT_HTTP_CODES:
            time.sleep(min(1.0, 0.25 * (2 ** (page_number % 3))))
            try:
                with urlopen(request, timeout=timeout) as response:
                    status = getattr(response, "status", 200)
                    final_url = response.geturl()
                    body = response.read(MAX_RESPONSE_BYTES + 1)
            except Exception as retry_error:  # noqa: BLE001 - redact transport details
                raise TreasuryDataError("http_retry_failed", page_number=page_number) from retry_error
        else:
            raise TreasuryDataError(f"http_{exc.code}", page_number=page_number) from exc
    except (URLError, TimeoutError, OSError) as exc:
        raise TreasuryDataError("network_error", page_number=page_number) from exc

    if status != 200:
        raise TreasuryDataError(f"http_{status}", raw_body=body, page_number=page_number)
    if urlparse(final_url).hostname != "api.fiscaldata.treasury.gov":
        raise TreasuryDataError("unexpected_redirect_host", raw_body=body, page_number=page_number)
    if not body:
        raise TreasuryDataError("empty_response", page_number=page_number)
    if len(body) > MAX_RESPONSE_BYTES:
        raise TreasuryDataError("response_too_large", raw_body=body, page_number=page_number)
    try:
        payload = json.loads(body.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise TreasuryDataError("invalid_json", raw_body=body, page_number=page_number) from exc
    if not isinstance(payload, dict):
        raise TreasuryDataError("invalid_payload", raw_body=body, page_number=page_number)
    return body, payload


def fetch_source_pages(
    start_date: date,
    end_date: date,
    *,
    page_size: int = 100,
    max_pages: int = MAX_PAGES,
    timeout: float = REQUEST_TIMEOUT_SECONDS,
) -> Iterator[RawPage]:
    """Yield byte-preserved pages and fail closed on incomplete pagination."""

    if not 1 <= page_size <= MAX_PAGE_SIZE or not 1 <= max_pages <= MAX_PAGES:
        raise TreasuryDataError("pagination_bounds_invalid")
    _validate_window(start_date, end_date, date.max)
    started = time.monotonic()
    expected_total: int | None = None
    expected_pages: int | None = None
    rows_seen = 0

    for page_number in range(1, max_pages + 1):
        if time.monotonic() - started >= MAX_RUN_SECONDS:
            raise TreasuryDataError("run_timeout", page_number=page_number)
        url = _request_url(start_date, end_date, page_number, page_size)
        body, payload = _fetch_page(url, page_number, timeout)
        data = payload.get("data")
        metadata = payload.get("meta")
        links = payload.get("links")
        if not isinstance(data, list) or not all(isinstance(row, dict) for row in data):
            raise TreasuryDataError("invalid_data_rows", raw_body=body, page_number=page_number)
        if not isinstance(metadata, dict) or not isinstance(links, dict):
            raise TreasuryDataError("pagination_metadata_missing", raw_body=body, page_number=page_number)
        try:
            page_count = _safe_int(metadata.get("count"))
            total_count = _safe_int(metadata.get("total-count"))
            total_pages = _safe_int(metadata.get("total-pages"), minimum=1)
        except ValueError as exc:
            raise TreasuryDataError("pagination_metadata_invalid", raw_body=body,
                                    page_number=page_number) from exc
        raw_page = RawPage(page_number, url, body, data, page_count, total_count, total_pages,
                           links.get("next"))
        # Yield before cross-page checks so the caller archives every successful HTTP body,
        # including the page that reveals a changed/truncated pagination response.
        yield raw_page

        if page_count != len(data) or page_count > page_size:
            raise TreasuryDataError("page_count_mismatch", page_number=page_number)
        if expected_total is None:
            expected_total, expected_pages = total_count, total_pages
            calculated_pages = max(1, math.ceil(total_count / page_size))
            if total_count == 0:
                raise TreasuryDataError("empty_source_window", page_number=page_number)
            if total_pages != calculated_pages:
                raise TreasuryDataError("total_pages_mismatch", page_number=page_number)
            if total_pages > max_pages:
                raise TreasuryDataError("page_limit_exceeded", page_number=page_number)
        elif total_count != expected_total or total_pages != expected_pages:
            raise TreasuryDataError("pagination_changed", page_number=page_number)

        expected_page_rows = min(page_size, total_count - rows_seen)
        if page_count != expected_page_rows:
            raise TreasuryDataError("page_truncated_or_misaligned", page_number=page_number)
        rows_seen += page_count
        expected_next = page_number < total_pages
        if bool(raw_page.next_link) != expected_next:
            raise TreasuryDataError("pagination_link_mismatch", page_number=page_number)
        if not expected_next:
            if rows_seen != total_count:
                raise TreasuryDataError("total_count_mismatch", page_number=page_number)
            return
    raise TreasuryDataError("page_limit_exceeded", page_number=max_pages)


def _canonical_decimal(raw: object, *, maximum: Decimal) -> str:
    if not isinstance(raw, str) or not raw.strip() or raw.strip().lower() == "null":
        raise TreasuryDataError("required_numeric_field_missing")
    if len(raw) > 64:
        raise TreasuryDataError("numeric_precision_invalid")
    try:
        value = Decimal(raw.strip())
    except (InvalidOperation, ValueError) as exc:
        raise TreasuryDataError("numeric_field_invalid") from exc
    if not value.is_finite() or value < 0 or value > maximum:
        raise TreasuryDataError("numeric_field_out_of_range")
    parts = value.as_tuple()
    if len(parts.digits) > 24 or not -18 <= parts.exponent <= 6:
        raise TreasuryDataError("numeric_precision_invalid")
    text = format(value, "f")
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    return text or "0"


def normalize_records(rows: Iterable[dict], start_date: date, end_date: date) -> NormalizedRecords:
    """Validate and canonicalize required Treasury fields, resolving only exact repeats."""

    unique: dict[str, dict[str, str]] = {}
    duplicate_count = 0
    for row_value in rows:
        if not isinstance(row_value, dict):
            raise TreasuryDataError("record_not_object")
        raw_date = row_value.get("record_date")
        if not isinstance(raw_date, str):
            raise TreasuryDataError("record_date_missing")
        try:
            record_date = date.fromisoformat(raw_date)
        except ValueError as exc:
            raise TreasuryDataError("record_date_invalid") from exc
        if record_date.isoformat() != raw_date or not start_date <= record_date <= end_date:
            raise TreasuryDataError("record_date_outside_window")
        line = row_value.get("src_line_nbr")
        try:
            _safe_int(line, minimum=1)
        except ValueError as exc:
            raise TreasuryDataError("source_line_invalid") from exc
        rate = _canonical_decimal(row_value.get("annualized_effective_rate"), maximum=Decimal("100"))
        factor = _canonical_decimal(row_value.get("daily_factor"), maximum=Decimal("1"))
        record = {
            "record_date": record_date.isoformat(),
            "annualized_effective_rate_percent": rate,
            "daily_factor": factor,
        }
        prior = unique.get(record["record_date"])
        if prior is not None:
            if prior != record:
                raise TreasuryDataError("conflicting_duplicate_date")
            duplicate_count += 1
            continue
        unique[record["record_date"]] = record
    records = [unique[key] for key in sorted(unique)]
    if not records:
        raise TreasuryDataError("no_valid_records")
    return NormalizedRecords(records, duplicate_count)


def _load_previous_report(value: dict | Path | str | None) -> dict | None:
    if value is None:
        return None
    if isinstance(value, (str, Path)):
        path = Path(value)
        if not path.exists():
            return None
        try:
            value = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise TreasuryDataError("previous_report_unreadable") from exc
    if not isinstance(value, dict) or not isinstance(value.get("rates"), list):
        raise TreasuryDataError("previous_report_invalid")
    return value


def build_report(
    records: list[dict[str, str]],
    start_date: date,
    end_date: date,
    *,
    previous_report: dict | Path | str | None = None,
    duplicate_count: int = 0,
    source_age_days: int | None = None,
) -> dict:
    """Build deterministic, normalized JSON data and count source corrections."""

    prior = _load_previous_report(previous_report)
    current = {record["record_date"]: record for record in records}
    previous: dict[str, dict[str, str]] = {}
    if prior is not None:
        for record in prior["rates"]:
            if not isinstance(record, dict):
                raise TreasuryDataError("previous_report_invalid")
            record_date = record.get("record_date")
            if not isinstance(record_date, str):
                raise TreasuryDataError("previous_report_invalid")
            try:
                parsed_date = date.fromisoformat(record_date)
            except ValueError as exc:
                raise TreasuryDataError("previous_report_invalid") from exc
            if not start_date <= parsed_date <= end_date:
                continue
            old_rate = record.get("annualized_effective_rate_percent")
            old_factor = record.get("daily_factor")
            if not isinstance(old_rate, str) or not isinstance(old_factor, str):
                raise TreasuryDataError("previous_report_invalid")
            previous[record_date] = {
                "record_date": record_date,
                "annualized_effective_rate_percent": _canonical_decimal(
                    old_rate, maximum=Decimal("100")
                ),
                "daily_factor": _canonical_decimal(old_factor, maximum=Decimal("1")),
            }

    corrected_dates = sorted(
        record_date for record_date, record in current.items()
        if record_date in previous and previous[record_date] != record
    )
    new_count = len(set(current) - set(previous)) if prior is not None else 0
    removed_count = len(set(previous) - set(current)) if prior is not None else 0
    ordered = [current[key] for key in sorted(current)]
    rates = [Decimal(record["annualized_effective_rate_percent"]) for record in ordered]
    latest = ordered[-1]
    summary = {
        "record_count": len(ordered),
        "duplicate_count": duplicate_count,
        "latest_record_date": latest["record_date"],
        "latest_rate_percent": latest["annualized_effective_rate_percent"],
        "latest_daily_factor": latest["daily_factor"],
        "min_rate_percent": _canonical_decimal(str(min(rates)), maximum=Decimal("100")),
        "max_rate_percent": _canonical_decimal(str(max(rates)), maximum=Decimal("100")),
        "source_age_days": source_age_days,
        "comparison_available": prior is not None,
        "new_record_count": new_count,
        "corrected_record_count": len(corrected_dates),
        "removed_record_count": removed_count,
        "corrected_record_dates": corrected_dates,
    }
    return {
        "schema_version": 1,
        "source": {
            "name": SOURCE_NAME,
            "dataset": SOURCE_DATASET,
            "endpoint": SOURCE_ENDPOINT,
            "documentation_url": SOURCE_DOCUMENTATION,
            "series": SOURCE_SERIES,
            "data_scope": "SLGS demand-deposit security rates; not a Treasury benchmark yield or a mutual-fund NAV.",
        },
        "window": {"start_date": start_date.isoformat(), "end_date": end_date.isoformat()},
        "summary": summary,
        "rates": ordered,
    }


def _write_json_atomic(path: Path, value: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f".{path.name}.{uuid.uuid4().hex}.tmp")
    try:
        with temporary.open("x", encoding="utf-8", newline="\n") as handle:
            json.dump(value, handle, ensure_ascii=False, indent=2, sort_keys=True)
            handle.write("\n")
        os.replace(temporary, path)
    finally:
        if temporary.exists():
            temporary.unlink()


def _write_raw_page(directory: Path, page: RawPage) -> dict:
    digest = hashlib.sha256(page.body).hexdigest()
    relative = f"page-{page.page_number:04d}-{digest}.json"
    target = directory / relative
    directory.mkdir(parents=True, exist_ok=True)
    with target.open("xb") as handle:
        handle.write(page.body)
    return {
        "page_number": page.page_number,
        "path": f"{directory.name}/{relative}",
        "sha256": digest,
        "bytes": len(page.body),
    }


def run_pipeline(
    *,
    raw_root: Path,
    artifacts_dir: Path,
    start_date: date | None = None,
    end_date: date | None = None,
    days: int = MAX_WINDOW_DAYS,
    now: datetime | None = None,
    previous_report: dict | Path | str | None = None,
    page_size: int = 100,
    max_pages: int = MAX_PAGES,
    timeout: float = REQUEST_TIMEOUT_SECONDS,
    fetcher: Callable[..., Iterable[RawPage]] | None = None,
) -> tuple[dict, dict]:
    """Extract, archive and validate a 90-day window; write artifacts only when fresh."""

    captured = _aware_utc(now or utcnow())
    if (start_date is None) != (end_date is None):
        raise TreasuryDataError("both_window_dates_required")
    if start_date is None:
        start_date, end_date = default_window(captured, days)
    assert end_date is not None
    _validate_window(start_date, end_date, captured.date())
    artifacts_dir.mkdir(parents=True, exist_ok=True)
    run_id = captured.strftime("%Y%m%dT%H%M%S.%fZ") + "-" + uuid.uuid4().hex[:8]
    raw_directory = raw_root / run_id
    raw_pages: list[dict] = []
    source_rows: list[dict] = []
    receipt: dict = {
        "status": "failed",
        "fetched_at": captured.isoformat(),
        "stale": False,
        "source_age_days": None,
        "pages": 0,
        "row_count": 0,
        "window": {"start_date": start_date.isoformat(), "end_date": end_date.isoformat()},
        "latest_record_date": None,
        "raw_pages": raw_pages,
    }

    try:
        load_pages = fetcher or fetch_source_pages
        for page in load_pages(start_date, end_date, page_size=page_size, max_pages=max_pages,
                               timeout=timeout):
            raw_pages.append(_write_raw_page(raw_directory, page))
            receipt["pages"] += 1
            receipt["row_count"] += len(page.rows)
            source_rows.extend(page.rows)

        normalized = normalize_records(source_rows, start_date, end_date)
        latest_date = date.fromisoformat(normalized.records[-1]["record_date"])
        age_days = (captured.date() - latest_date).days
        receipt["latest_record_date"] = latest_date.isoformat()
        receipt["source_age_days"] = age_days
        if age_days < 0:
            raise TreasuryDataError("future_source_date", source_age_days=age_days)
        if age_days > MAX_SOURCE_AGE_DAYS:
            receipt["stale"] = True
            raise TreasuryDataError("stale_source_data", source_age_days=age_days)

        report = build_report(
            normalized.records,
            start_date,
            end_date,
            previous_report=previous_report,
            duplicate_count=normalized.duplicate_count,
            source_age_days=age_days,
        )
        receipt["status"] = "success"
        _write_json_atomic(artifacts_dir / "daily_rates.json", report)
        _write_json_atomic(artifacts_dir / "extraction_receipt.json", receipt)
        return report, receipt
    except TreasuryDataError as exc:
        if exc.raw_body is not None and exc.page_number is not None:
            digest = hashlib.sha256(exc.raw_body).hexdigest()
            error_page = RawPage(exc.page_number, SOURCE_ENDPOINT, exc.raw_body, [], 0, 0, 0)
            try:
                raw_pages.append(_write_raw_page(raw_directory, error_page))
                receipt["pages"] += 1
            except FileExistsError:
                pass
            receipt["error_page_sha256"] = digest
            receipt["error_page_bytes"] = len(exc.raw_body)
        if exc.source_age_days is not None:
            receipt["source_age_days"] = exc.source_age_days
        if exc.code == "stale_source_data":
            receipt["stale"] = True
        receipt["error_code"] = exc.code
        _write_json_atomic(artifacts_dir / "extraction_receipt.json", receipt)
        raise
    except Exception as exc:  # noqa: BLE001 - receipt contains only a sanitized error class
        receipt["error_code"] = "pipeline_error"
        _write_json_atomic(artifacts_dir / "extraction_receipt.json", receipt)
        raise TreasuryDataError("pipeline_error") from exc
