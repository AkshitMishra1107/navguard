"""Contract tests for the public Treasury daily-rate pipeline."""

from __future__ import annotations

import io
import json
import tempfile
import unittest
from datetime import date, datetime, timezone
from pathlib import Path
from unittest.mock import patch
from urllib.parse import parse_qs, urlparse

from navguard.treasury import (
    RawPage,
    TreasuryDataError,
    build_report,
    fetch_source_pages,
    normalize_records,
    run_pipeline,
)


def row(record_date: str, rate: str = "3.33", factor: str = "0.000089751", line: str = "1") -> dict:
    return {
        "record_date": record_date,
        "annualized_effective_rate": rate,
        "daily_factor": factor,
        "src_line_nbr": line,
    }


def page(rows: list[dict], *, number: int = 1, total_count: int | None = None,
         total_pages: int = 1, next_link: str | None = None) -> bytes:
    return json.dumps({
        "data": rows,
        "meta": {
            "count": len(rows),
            "total-count": len(rows) if total_count is None else total_count,
            "total-pages": total_pages,
        },
        "links": {"next": next_link},
    }, separators=(",", ":")).encode("utf-8")


class Response(io.BytesIO):
    status = 200

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        self.close()

    def geturl(self):
        return "https://api.fiscaldata.treasury.gov/response"


class TreasuryPipelineTests(unittest.TestCase):
    def test_extreme_decimal_exponents_are_rejected_before_expansion(self):
        for value in ("1e-999999999", "0e999999999", "0." + "1" * 100):
            with self.subTest(value=value[:20]), self.assertRaises(TreasuryDataError):
                normalize_records([row("2026-12-04", rate=value)], date(2026, 12, 1), date(2026, 12, 4))

    def test_fetches_every_page_with_bounded_query_and_checks_page_metadata(self):
        first = page([row("2026-12-02", line="1"), row("2026-12-03", line="2")],
                     total_count=3, total_pages=2, next_link="?page[number]=2&page[size]=2")
        second = page([row("2026-12-04", line="3")], total_count=3, total_pages=2)
        with patch("navguard.treasury.urlopen", side_effect=[Response(first), Response(second)]) as opener:
            fetched = list(fetch_source_pages(
                date(2026, 12, 1), date(2026, 12, 4), page_size=2, max_pages=3
            ))

        self.assertEqual([item.page_number for item in fetched], [1, 2])
        self.assertEqual([len(item.rows) for item in fetched], [2, 1])
        self.assertEqual([item.body for item in fetched], [first, second])
        self.assertEqual(opener.call_count, 2)
        query = parse_qs(urlparse(opener.call_args_list[1].args[0].full_url).query)
        self.assertEqual(query["filter"], ["record_date:gte:2026-12-01,record_date:lte:2026-12-04"])
        self.assertEqual(query["page[number]"], ["2"])
        self.assertEqual(query["page[size]"], ["2"])

    def test_rejects_response_count_and_pagination_metadata_mismatch(self):
        malformed = json.dumps({
            "data": [row("2026-12-04")],
            "meta": {"count": 2, "total-count": 2, "total-pages": 1},
            "links": {"next": None},
        }).encode()
        with patch("navguard.treasury.urlopen", return_value=Response(malformed)):
            with self.assertRaises(TreasuryDataError):
                list(fetch_source_pages(date(2026, 12, 1), date(2026, 12, 4)))

        oversized_pagination = page([row("2026-12-04")], total_count=1000, total_pages=20)
        with patch("navguard.treasury.urlopen", return_value=Response(oversized_pagination)):
            with self.assertRaises(TreasuryDataError):
                list(fetch_source_pages(date(2026, 12, 1), date(2026, 12, 4), max_pages=5))

    def test_rejects_oversize_api_page(self):
        with patch("navguard.treasury.MAX_RESPONSE_BYTES", 8), patch(
            "navguard.treasury.urlopen", return_value=Response(b"{" + b"x" * 30)
        ):
            with self.assertRaises(TreasuryDataError):
                list(fetch_source_pages(date(2026, 12, 1), date(2026, 12, 4)))

    def test_normalizes_identical_duplicate_dates_but_rejects_conflicting_duplicates(self):
        duplicate_rows = [row("2026-12-04", line="1"), row("2026-12-04", line="2")]
        normalized = normalize_records(duplicate_rows, date(2026, 12, 1), date(2026, 12, 4))
        self.assertEqual(normalized.records, [{
            "record_date": "2026-12-04",
            "annualized_effective_rate_percent": "3.33",
            "daily_factor": "0.000089751",
        }])
        self.assertEqual(normalized.duplicate_count, 1)

        conflicting = [row("2026-12-04", "3.33"), row("2026-12-04", "3.34")]
        with self.assertRaises(TreasuryDataError):
            normalize_records(conflicting, date(2026, 12, 1), date(2026, 12, 4))

    def test_rejects_bad_dates_nonfinite_rates_and_records_outside_requested_range(self):
        for bad in [
            row("12/04/2026"),
            row("2026-12-04", "NaN"),
            row("2026-12-04", "Infinity"),
            row("2026-12-05"),
        ]:
            with self.subTest(record=bad):
                with self.assertRaises(TreasuryDataError):
                    normalize_records([bad], date(2026, 12, 1), date(2026, 12, 4))

    def test_report_is_deterministic_and_compares_new_corrected_and_removed_dates(self):
        start, end = date(2026, 12, 2), date(2026, 12, 4)
        rows = normalize_records(
            [row("2026-12-03", "3.33"), row("2026-12-04", "3.34")], start, end
        ).records
        previous = {
            "rates": [
                {"record_date": "2026-12-02", "annualized_effective_rate_percent": "3.32",
                 "daily_factor": "0.000089400"},
                {"record_date": "2026-12-03", "annualized_effective_rate_percent": "3.30",
                 "daily_factor": "0.000089000"},
            ]
        }
        report = build_report(rows, start, end, previous_report=previous)
        self.assertEqual(report["summary"]["latest_record_date"], "2026-12-04")
        self.assertEqual(report["summary"]["latest_rate_percent"], "3.34")
        self.assertEqual(report["summary"]["new_record_count"], 1)
        self.assertEqual(report["summary"]["corrected_record_count"], 1)
        self.assertEqual(report["summary"]["removed_record_count"], 1)
        self.assertEqual(report["summary"]["corrected_record_dates"], ["2026-12-03"])
        self.assertNotIn("fetched_at", report)
        self.assertEqual(report, build_report(rows, start, end, previous_report=previous))

    def test_missing_previous_is_a_first_run_but_malformed_previous_fails(self):
        start, end = date(2026, 12, 1), date(2026, 12, 4)
        rows = normalize_records([row("2026-12-04")], start, end).records
        with tempfile.TemporaryDirectory() as folder:
            previous_path = Path(folder) / "previous.json"
            first = build_report(rows, start, end, previous_report=previous_path)
            self.assertFalse(first["summary"]["comparison_available"])
            self.assertEqual(first["summary"]["new_record_count"], 0)
            previous_path.write_text("not-json", encoding="utf-8")
            with self.assertRaises(TreasuryDataError):
                build_report(rows, start, end, previous_report=previous_path)

    def test_run_writes_hash_receipt_raw_pages_and_success_report(self):
        captured = datetime(2026, 12, 5, 3, 4, 5, tzinfo=timezone.utc)
        body = page([row("2026-12-04")])
        raw_page = RawPage(
            page_number=1,
            url="https://api.fiscaldata.treasury.gov/test",
            body=body,
            rows=[row("2026-12-04")],
            page_count=1,
            total_count=1,
            total_pages=1,
        )
        work = Path(__file__).resolve().parents[1] / ".work"
        work.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=work) as folder:
            root = Path(folder)
            report, receipt = run_pipeline(
                raw_root=root / "data" / "treasury",
                artifacts_dir=root / "artifacts" / "treasury",
                start_date=date(2026, 12, 1),
                end_date=date(2026, 12, 5),
                now=captured,
                fetcher=lambda *_args, **_kwargs: [raw_page],
            )

            self.assertEqual(receipt["status"], "success")
            self.assertEqual(receipt["fetched_at"], captured.isoformat())
            self.assertEqual(receipt["source_age_days"], 1)
            self.assertFalse(receipt["stale"])
            self.assertEqual(receipt["pages"], 1)
            raw = receipt["raw_pages"][0]
            raw_path = root / "data" / "treasury" / raw["path"]
            self.assertEqual(raw_path.read_bytes(), body)
            self.assertEqual(raw["bytes"], len(body))
            self.assertEqual(report["summary"]["latest_rate_percent"], "3.33")
            self.assertTrue((root / "artifacts" / "treasury" / "daily_rates.json").exists())
            self.assertTrue((root / "artifacts" / "treasury" / "extraction_receipt.json").exists())

    def test_weekend_gap_is_allowed_but_stale_or_future_latest_date_fails_closed(self):
        rows = normalize_records([row("2026-12-04")], date(2026, 12, 1), date(2026, 12, 6)).records
        weekend_report = build_report(rows, date(2026, 12, 1), date(2026, 12, 6))
        self.assertEqual(weekend_report["summary"]["latest_record_date"], "2026-12-04")

        stale_page = RawPage(1, "https://api.fiscaldata.treasury.gov/test", page([row("2026-11-20")]),
                             [row("2026-11-20")], 1, 1, 1)
        future_page = RawPage(1, "https://api.fiscaldata.treasury.gov/test", page([row("2026-12-07")]),
                              [row("2026-12-07")], 1, 1, 1)
        now = datetime(2026, 12, 6, 3, tzinfo=timezone.utc)
        work = Path(__file__).resolve().parents[1] / ".work"
        work.mkdir(parents=True, exist_ok=True)
        for bad_page in (stale_page, future_page):
            with self.subTest(record=bad_page.rows[0]["record_date"]), tempfile.TemporaryDirectory(
                dir=work
            ) as folder:
                root = Path(folder)
                with self.assertRaises(TreasuryDataError):
                    run_pipeline(
                        raw_root=root / "data" / "treasury",
                        artifacts_dir=root / "artifacts" / "treasury",
                        start_date=date(2026, 11, 8),
                        end_date=date(2026, 12, 6),
                        now=now,
                        fetcher=lambda *_args, page_value=bad_page, **_kwargs: [page_value],
                    )
                receipt_path = root / "artifacts" / "treasury" / "extraction_receipt.json"
                self.assertTrue(receipt_path.exists())
                self.assertEqual(json.loads(receipt_path.read_text())["status"], "failed")
                self.assertFalse((root / "artifacts" / "treasury" / "daily_rates.json").exists())


if __name__ == "__main__":
    unittest.main()
