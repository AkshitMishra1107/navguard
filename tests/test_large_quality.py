import copy
import unittest
from datetime import date, datetime, timezone

from navguard.demo import sample
from navguard.parser import parse
from navguard.quality import Context, evaluate, trust_scores


class LargeQualityTests(unittest.TestCase):
    def test_one_thousand_schemes_keep_missing_evidence_visible(self):
        parsed = parse(sample(date(2026, 11, 28)))
        template = parsed.rows[0]
        parsed.rows = []
        for index in range(1000):
            row = copy.copy(template)
            row.scheme_code, row.line_number = str(800000 + index), index + 10
            row.isin_payout_growth = row.isin_reinvestment = None
            row.raw_line = str(index)
            parsed.rows.append(row)
        at = datetime(2026, 11, 28, 18, tzinfo=timezone.utc)
        ctx = Context(parsed, at.date(), at, at, core_count=1000)
        results = evaluate(ctx)
        scores = trust_scores(results, {r.scheme_code for r in parsed.rows})
        self.assertEqual(len(scores), 1000)
        self.assertTrue(all(0 <= row["trust_score"] <= 100 and row["rule_coverage"] < 1 for row in scores))
        self.assertTrue(all(r["status"] == "skipped" for r in results if r["rule_id"] == "R-ACC-03"))
