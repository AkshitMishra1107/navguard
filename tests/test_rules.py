"""Every rulebook check is exercised against evidence, including skip semantics."""

import copy
import unittest
from datetime import datetime, timedelta, timezone
from decimal import Decimal

from navguard.config import rules
from navguard.demo import sample, synthetic_isin
from navguard.parser import parse
from navguard.quality import Context, _file_check, _scheme_check, evaluate, isin_valid, trust_scores


def context():
    at = datetime(2026, 11, 27, 18, tzinfo=timezone.utc)
    parsed = parse(sample(at.date(), 1))
    previous = {r.scheme_code: r.record() for r in parse(sample(at.date() - timedelta(days=1))).rows}
    prior = {(r.scheme_code, r.nav_date.isoformat()): r.record() for r in parsed.rows}
    return Context(
        parsed,
        at.date(),
        at,
        at + timedelta(seconds=1),
        previous=previous,
        prior_navs=prior,
        baseline_counts=[12] * 14,
        previous_meta={"category_fingerprint": parsed.category_fingerprint},
        historical={(r.scheme_code, r.nav_date.isoformat()): r.nav for r in parsed.rows},
        spot_checks={(r.scheme_code, r.nav_date.isoformat()): r.nav for r in parsed.rows},
        expected_reference_schemes={r.scheme_code for r in parsed.rows},
        core_count=12,
    )


class RuleTests(unittest.TestCase):
    def test_every_registered_check_has_baseline_and_fault_behavior(self):
        seen = set()
        for rule in rules():
            with self.subTest(rule=rule["id"]):
                ctx = context()
                row = ctx.parsed.rows[0]
                check = rule["check"]
                if check == "isin_slots_distinct":
                    row.isin_reinvestment = synthetic_isin(1234)
                if rule["scope"] == "file":
                    baseline = _file_check(check, ctx)
                else:
                    baseline = _scheme_check(check, row, [row], ctx)
                self.assertIs(baseline[0], True)
                self.damage(check, ctx, row)
                if rule["scope"] == "file":
                    outcome = _file_check(check, ctx)
                else:
                    siblings = [row, copy.copy(row)] if check == "nav_unique" else [row]
                    outcome = _scheme_check(check, row, siblings, ctx)
                if check == "dormant_classification":
                    self.assertEqual(outcome[1], "Dormant")
                    self.assertIsNone(_scheme_check("active_freshness", row, [row], ctx)[0])
                else:
                    self.assertIs(outcome[0], False, outcome)
                seen.add(rule["id"])
        self.assertEqual(seen, {r["id"] for r in rules()})
        self.assertGreaterEqual(len(seen), 40)

    @staticmethod
    def damage(check, ctx, row):
        if check == "header":
            ctx.parsed.layout = None
        elif check in ("field_count", "heading_context"):
            ctx.parsed.rejected.append({"reason": "R-STR-02" if check == "field_count" else "R-STR-03"})
        elif check == "volume":
            ctx.baseline_counts = [100] * 14
        elif check == "accounting":
            ctx.parsed.nonblank_lines += 1
        elif check == "reject_rate":
            ctx.parsed.rejected += [{"reason": "R-STR-02"}] * 12
        elif check == "missing_labels":
            for item in ctx.parsed.rows:
                item.plan_raw = ""
        elif check == "dropped_schemes":
            ctx.previous["missing"] = row.record()
        elif check == "nonempty":
            ctx.parsed.rows.clear()
        elif check == "fund_house_coverage":
            ctx.previous["missing"] = dict(row.record(), fund_house="Missing fund house")
        elif check == "lines_unique":
            ctx.parsed.rows.append(copy.copy(row))
        elif check == "pipeline_age":
            ctx.processed_at += timedelta(days=3)
        elif check == "unchanged":
            ctx.previous_meta["unchanged_since"] = (ctx.fetched_at - timedelta(days=3)).isoformat()
        elif check == "chronological":
            ctx.processed_at = ctx.fetched_at - timedelta(seconds=1)
        elif check == "category_change":
            ctx.previous_meta["category_fingerprint"] = "changed"
        elif check == "core_reconciliation":
            ctx.core_count = 99
        elif check == "required":
            row.nav_raw = ""
        elif check == "name_present":
            row.scheme_name_raw = ""
        elif check == "nav":
            row.nav_raw = "-10"
        elif check == "date":
            row.nav_date_raw = "31-Dec-2099"
        elif check == "isin_format":
            row.isin_payout_growth = "INVALID"
        elif check == "isin_luhn":
            good = row.isin_payout_growth
            row.isin_payout_growth = good[:-1] + str((int(good[-1]) + 1) % 10)
        elif check == "scheme_code":
            row.scheme_code = "ABC"
        elif check == "plan_label":
            row.plan_raw = "Imaginary Plan"
        elif check == "option_label":
            row.option_raw = "Unknown Option"
        elif check == "nav_precision":
            row.nav_raw = "1.12345"
        elif check == "date_floor":
            row.nav_date_raw = "01-Jan-1900"
        elif check == "nav_unique":
            pass  # The caller supplies two sibling rows at the same grain.
        elif check == "isin_unique":
            ctx.parsed.rows[1].isin_payout_growth = row.isin_payout_growth
        elif check == "isin_slots_distinct":
            row.isin_reinvestment = row.isin_payout_growth
        elif check == "active_freshness":
            row.nav_date_raw = "01-Nov-2026"
        elif check == "dormant_classification":
            row.nav_date_raw = "01-Jan-2015"
        elif check == "name_labels":
            row.plan_raw = "Regular Plan"
        elif check == "classification_change":
            row.fund_house = "Changed Fund House"
        elif check == "canonical_whitespace":
            row.scheme_name_raw = "Example  Double Space Growth"
        elif check == "isin_change":
            row.isin_payout_growth = synthetic_isin(111)
        elif check == "plan_change":
            row.plan_raw = "Regular Plan"
        elif check == "revision":
            row.nav_raw = "120"
        elif check == "outlier":
            row.nav_raw = "500"
        elif check in ("cross_source", "spot_check"):
            target = ctx.spot_checks if check == "spot_check" else ctx.historical
            target[(row.scheme_code, row.nav_date.isoformat())] = Decimal("99")
        elif check == "reference_coverage":
            ctx.historical.clear()
        else:
            raise AssertionError(f"No injected fault for {check}")

    def test_missing_reference_is_skipped_and_reduces_coverage(self):
        ctx = context()
        ctx.historical.clear()
        ctx.spot_checks.clear()
        results = evaluate(ctx)
        relevant = [r for r in results if r["rule_id"] in ("R-ACC-03", "R-ACC-04")]
        self.assertTrue(all(r["status"] == "skipped" for r in relevant))
        score = trust_scores(results, {ctx.parsed.rows[0].scheme_code})[0]
        self.assertLess(score["rule_coverage"], 1)

    def test_weighted_score_renormalizes_measured_dimensions(self):
        results = [
            dict(rule_id="A", scope="file", dimension="validity", status="pass"),
            dict(rule_id="B", scope="file", dimension="completeness", status="fail"),
            dict(rule_id="C", scope="file", dimension="accuracy", status="skipped"),
        ]
        score = trust_scores(results, {"1"})[0]
        self.assertEqual(score["trust_score"], 50)
        self.assertAlmostEqual(score["dimension_coverage"], 2 / 6)

    def test_isin_check_digit_and_zero_exception(self):
        self.assertTrue(isin_valid(synthetic_isin(1234)))
        self.assertFalse(isin_valid("IN000000000X"))
        ctx = context()
        row = ctx.parsed.rows[0]
        row.nav_raw = "0"
        self.assertFalse(_scheme_check("nav", row, [row], ctx)[0])
        ctx.settings["zero_nav_allowlist"].append(row.scheme_code)
        self.assertTrue(_scheme_check("nav", row, [row], ctx)[0])


if __name__ == "__main__":
    unittest.main()
