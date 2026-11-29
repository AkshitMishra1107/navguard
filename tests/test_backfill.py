import unittest
from datetime import date

from navguard.backfill import parse_historical, windows


class BackfillTests(unittest.TestCase):
    def test_ninety_day_windows_are_inclusive_without_gaps(self):
        chunks = list(windows(date(2026, 1, 1), date(2026, 7, 1)))
        self.assertTrue(all((b - a).days <= 89 for a, b in chunks))
        self.assertEqual(sum((b - a).days + 1 for a, b in chunks), 182)

    def test_strict_historical_parse(self):
        text = "Scheme Code;Scheme Name;ISIN Div Payout/ ISIN Growth;ISIN Div Reinvestment;Net Asset Value;Date\n900001;Example;-;-;100.00;27-Nov-2026"
        rows = parse_historical(text.encode())
        self.assertEqual(rows[0]["nav_date"], "2026-11-27")
        with self.assertRaises(ValueError):
            parse_historical(text.replace("100.00", "invalid").encode())
        with self.assertRaises(ValueError):
            parse_historical(text.replace("Net Asset Value", "Unknown").encode())
