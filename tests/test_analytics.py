import math
import unittest
from datetime import date, timedelta
from statistics import stdev

from navguard.analytics import calculate


class AnalyticsTests(unittest.TestCase):
    def points(self, values, scores=None):
        return [
            {
                "date": date(2026, 1, 1) + timedelta(days=i),
                "nav": v,
                "trust_score": scores[i] if scores else 100,
            }
            for i, v in enumerate(values)
        ]

    def test_return_volatility_drawdown_hand_fixture(self):
        result = calculate(self.points([100, 110, 99, 108.9, 119.79, 107.811]), 5)
        self.assertAlmostEqual(result["period_return"], 0.07811)
        self.assertAlmostEqual(result["max_drawdown"], -0.10)
        self.assertAlmostEqual(
            result["annualized_volatility"], stdev([0.1, -0.1, 0.1, 0.1, -0.1]) * math.sqrt(252)
        )
        self.assertEqual(result["eligible"], 1)
        self.assertIsNone(result["cagr"])

    def test_incomplete_history_low_trust_and_zero_nav(self):
        self.assertEqual(calculate(self.points([100, 101]), 30)["eligible"], 0)
        self.assertEqual(calculate(self.points([100, 101], [70, 100]), 1)["eligible"], 0)
        self.assertEqual(calculate(self.points([0, 101]), 1)["eligible"], 0)

    def test_calendar_year_cagr(self):
        points = [
            {"date": date(2024, 1, 1), "nav": 100, "trust_score": 100},
            {"date": date(2026, 1, 1), "nav": 121, "trust_score": 100},
        ]
        result = calculate(points, 731)
        self.assertAlmostEqual(result["cagr"], 1.21 ** (365 / 731) - 1)
        self.assertIsNone(result["annualized_volatility"])
        self.assertEqual(result["eligible"], 0)  # sparse two-point history is not rankable


if __name__ == "__main__":
    unittest.main()
