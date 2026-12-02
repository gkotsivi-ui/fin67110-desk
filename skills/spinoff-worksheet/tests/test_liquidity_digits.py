"""The worksheet's liquidity figures, digit for digit as the hook recomputes them.

On 2026-12-02 a practice run stopped in its worksheet: "Purchase fraction does not match its source or printed
inputs". The worksheet divided in binary arithmetic and printed fifteen digits; the hook divides in decimal arithmetic
and compares the printed figure at its last digit, and the fifteenth digit differed. Every close and volume here is
made up, from a fixed seed.
"""
import importlib.util
import math
import random
import sys
import unittest
from datetime import date, timedelta
from decimal import ROUND_CEILING, Decimal
from pathlib import Path
from statistics import median

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "hooks"))
from worksheet_numbers import amount, rounded_equal  # noqa: E402

P = Path(__file__).resolve().parents[1] / "scripts/worksheet.py"
spec = importlib.util.spec_from_file_location("worksheet_liquidity_tested", P)
w = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = w
spec.loader.exec_module(w)

SETTINGS = {"start": "2026-01-01", "end": "2026-12-31", "observations": 60, "currency": "USD", "purchase_size": 125000,
            "participation_rate": 0.1, "max_trading_days": 3}


def series(seed):
    """Sixty weekdays of made-up closes to the cent and whole-share volumes."""
    rng, day, rows = random.Random(seed), date(2026, 3, 2), []
    level = rng.uniform(5, 900)
    while len(rows) < 60:
        if day.weekday() < 5:
            level *= rng.uniform(0.97, 1.03)
            rows.append({"date": day.isoformat(), "close": round(level, 2), "volume": float(rng.randrange(20_000, 90_000_000)),
                         "currency": "USD", "source": "made up"})
        day += timedelta(days=1)
    return rows


def as_the_hook_computes(rows):
    """hooks/worksheet_format.py: the median of close * volume, the fraction, the capacity and the days, in decimals."""
    middle = median([amount(row["close"]) * amount(row["volume"]) for row in rows])
    purchase, rate = Decimal(125000), Decimal("0.1")
    return middle, purchase / middle, middle * rate, (purchase / (middle * rate)).to_integral_value(rounding=ROUND_CEILING)


class TheDigitsTheHookChecks(unittest.TestCase):
    def test_every_printed_figure_agrees_with_the_hooks_decimal_arithmetic(self):
        for seed in range(400):
            rows = series(seed)
            result = w.liquidity(rows, SETTINGS)
            middle, fraction, capacity, days = as_the_hook_computes(rows)
            with self.subTest(seed=seed):
                self.assertIsNone(result["reason"])
                self.assertTrue(rounded_equal(w.fmt(result["median_daily_dollar_volume"]), middle), "median")
                self.assertTrue(rounded_equal(w.fmt(result["purchase_fraction"]), fraction), "purchase fraction")
                self.assertTrue(rounded_equal(w.fmt(result["daily_capacity"]), capacity), "daily capacity")
                self.assertEqual(result["minimum_trading_days"], days)

    def test_the_seeds_hold_cases_that_binary_arithmetic_prints_differently(self):
        # Without such cases the test above would prove nothing: the old formula, purchase / median in floats.
        differ = 0
        for seed in range(400):
            rows = series(seed)
            old = 125000 / median([row["close"] * row["volume"] for row in rows])
            differ += not rounded_equal(w.fmt(old), as_the_hook_computes(rows)[1])
        self.assertGreater(differ, 10)

    def test_the_figures_stay_within_a_rounding_of_the_binary_ones(self):
        rows = series(7)
        result = w.liquidity(rows, SETTINGS)
        old = median([row["close"] * row["volume"] for row in rows])
        self.assertTrue(math.isclose(result["median_daily_dollar_volume"], old, rel_tol=1e-13))
        self.assertTrue(math.isclose(result["purchase_fraction"], 125000 / old, rel_tol=1e-13))
        self.assertEqual(result["observations"], 60)

    def test_a_close_written_with_a_comma_is_read_as_the_hook_reads_it(self):
        rows = series(3)
        rows[10]["close"], rows[10]["volume"] = "1,234.56", "2,000,000"
        result = w.liquidity(rows, SETTINGS)
        middle, fraction, _, _ = as_the_hook_computes(rows)
        self.assertTrue(rounded_equal(w.fmt(result["median_daily_dollar_volume"]), middle))
        self.assertTrue(rounded_equal(w.fmt(result["purchase_fraction"]), fraction))


if __name__ == "__main__":
    unittest.main()
