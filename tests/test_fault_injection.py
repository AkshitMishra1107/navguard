import unittest
from datetime import date, datetime, timedelta, timezone

from navguard.demo import sample
from navguard.parser import parse
from navguard.quality import Context, evaluate


class FileFaultTests(unittest.TestCase):
    def test_corrupted_source_files_trigger_expected_controls(self):
        day = date(2026, 11, 28)
        clean = sample(day, 1)
        parsed = parse(clean)
        first = parsed.rows[0]
        prior = {r.scheme_code: r.record() for r in parse(sample(day - timedelta(days=1))).rows}
        baseline = {(r.scheme_code, r.nav_date.isoformat()): r.record() for r in parsed.rows}
        header = clean.splitlines()[0]
        faults = {
            "missing_header": (clean.replace(header + "\n", "", 1), "R-STR-01"),
            "added_column": (clean.replace(header, header + ";Unexpected", 1), "R-STR-01"),
            "truncated_volume": (
                "\n".join(
                    line for line in clean.splitlines() if line not in {r.raw_line for r in parsed.rows[:4]}
                ),
                "R-STR-04",
            ),
            "duplicate": (clean + first.raw_line + "\n", "R-UNQ-01"),
            "bad_isin": (clean.replace(first.isin_payout_growth, "INVALID", 1), "R-VAL-03"),
            "negative_nav": (clean.replace(first.nav_raw, "-1.0000", 1), "R-VAL-01"),
            "future_date": (clean.replace(first.nav_date_raw, "31-Dec-2099", 1), "R-VAL-02"),
            "restatement": (clean.replace(first.nav_raw, "200.0000", 1), "R-ACC-01"),
        }
        at = datetime(2026, 11, 28, 18, tzinfo=timezone.utc)
        for fault, (body, expected) in faults.items():
            with self.subTest(fault=fault):
                ctx = Context(
                    parse(body), day, at, at, previous=prior, prior_navs=baseline, baseline_counts=[12] * 14
                )
                ctx.core_count = len(ctx.accepted_rows)
                failed = {r["rule_id"] for r in evaluate(ctx) if r["status"] == "fail"}
                self.assertIn(expected, failed)
                self.assertTrue(ctx.parsed.accounting_ok)
