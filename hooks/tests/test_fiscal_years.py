"""Which fiscal years the hook averages as consecutive: as the worksheet's reader counts them (audit finding S3-01).

The reader (skills/spinoff-worksheet/scripts/statements.py, collect) averages owner cash flow over fiscal years whose
ends are 350 to 380 days apart. Until 2026-12-01 the hook required the year numbers of the ends to differ by one, so
a 53-week year that ended on a Saturday in early January, after a year that ended on a Saturday in late December,
counted as a gap: the hook computed no owner cash flow, refused the reader's, and the worksheet part stopped after the
team part. The dates are made up; no company, no network.
"""
from decimal import Decimal
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from worksheet_format import WorksheetFormat


class FiscalYears(unittest.TestCase):
    def owner_cash_flow(self, ends):
        """The hook's owner cash flow from three printed years of 100 earnings, 20 depreciation and 30 spending."""
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        run = Path(tmp.name)
        audit = WorksheetFormat(run, run, run / 'w.md', '')
        audit.settings = {'years': Decimal(3), 'low': Decimal('0.1'), 'mid': Decimal('0.07')}
        audit.rows = {(key, end): Decimal(value) for end in ends
                      for key, value in (('after_tax_earnings', 100), ('depreciation_and_amortization', 20), ('capital_spending', 30))}
        audit.compute_inputs()
        return audit.ocf

    def test_a_fifty_three_week_year_that_ends_in_january(self):
        self.assertEqual(self.owner_cash_flow(['2026-01-03', '2024-12-28', '2023-12-30']), Decimal(90))

    def test_years_that_end_on_the_same_day(self):
        self.assertEqual(self.owner_cash_flow(['2026-08-30', '2025-08-31', '2024-09-01']), Decimal(90))

    def test_years_that_are_not_consecutive_are_not_averaged(self):
        for ends in (['2026-12-31', '2024-12-31', '2023-12-31'],   # a year is missing
                     ['2026-12-31', '2025-01-01', '2024-01-02']):  # one year number apart, two years of days
            with self.subTest(ends=ends):
                self.assertIsNone(self.owner_cash_flow(ends))


if __name__ == '__main__':
    unittest.main()
