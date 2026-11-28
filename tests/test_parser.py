import unittest
from datetime import date

from navguard.config import contract
from navguard.parser import decimal_nav, parse, parse_date

HEADER = ";".join(contract()["layouts"]["extended_v2"])
CATEGORY = "Open Ended Schemes(Equity Scheme - Flexi Cap Fund)"
ROW = "100001;-;-;Example Fund Direct Growth;Direct Plan;Growth;12.3456;27-Nov-2026"


class ParserTests(unittest.TestCase):
    def test_valid_extended_and_accounting(self):
        result = parse(f"\ufeff{HEADER}\n\n{CATEGORY}\nExample AMC\n{ROW}\n")
        self.assertEqual(len(result.rows), 1)
        self.assertTrue(result.accounting_ok)
        self.assertEqual(result.rows[0].category, "Flexi Cap Fund")
        self.assertTrue(result.rows[0].typed_valid)

    def test_context_is_reset_between_categories(self):
        result = parse(
            f"{HEADER}\n{CATEGORY}\nExample AMC\n{ROW}\nOpen Ended Schemes(Debt Scheme - Liquid Fund)\n{ROW}"
        )
        self.assertEqual(len(result.rows), 1)
        self.assertEqual(result.rejected[0]["reason"], "R-STR-03")
        self.assertTrue(result.accounting_ok)

    def test_unknown_missing_duplicate_header_and_changed_field_count(self):
        for body in (f"{CATEGORY}\nAMC\n{ROW}", f"{HEADER};New\n{CATEGORY}\nAMC\n{ROW}"):
            result = parse(body)
            self.assertIsNone(result.layout)
            self.assertTrue(result.accounting_ok)
        result = parse(f"{HEADER}\n{CATEGORY}\nAMC\n{ROW};extra\n{HEADER}")
        self.assertEqual([r["reason"] for r in result.rejected], ["R-STR-02", "R-STR-01"])
        self.assertTrue(result.accounting_ok)

    def test_legacy_layout_and_null_isins(self):
        header = ";".join(contract()["layouts"]["legacy_v1"])
        row = "100001;-;;Example Direct Growth;12.30;27-Nov-2026"
        result = parse(f"{header}\n{CATEGORY}\nAMC\n{row}")
        self.assertEqual(result.rows[0].plan_type, "Direct")
        self.assertEqual(result.rows[0].plan_raw, "")
        self.assertIsNone(result.rows[0].isin_payout_growth)

    def test_bad_types_remain_visible_in_staging(self):
        result = parse(f"{HEADER}\n{CATEGORY}\nAMC\n{ROW.replace('12.3456', 'NaN')}")
        self.assertFalse(result.rows[0].typed_valid)
        self.assertIsNone(decimal_nav("Infinity"))
        self.assertIsNone(parse_date("31-Feb-2026"))
        self.assertEqual(parse_date("27-Nov-2026"), date(2026, 11, 27))


if __name__ == "__main__":
    unittest.main()
