"""A release's total revenue printed on a row labelled only "Total" (audit finding L7-01).

On 2026-11-29 a release printed its revenue section as "Net Sales and Revenues", then "Net sales", "Finance and
interest income", "Other income" and a row labelled "Total". Step 6 took "Net sales", the first row of the section,
as the quarter's revenue: the report published a part of revenue as claim 9, and its growth as claim 10, while claim
1, from XBRL, was the total. A row labelled "Total" that closes a section headed by revenues or sales is now the
quarter's revenue, before any row of one kind of revenue; a "Total" under any other heading never is. Since review
finding R-3 (2026-12-02), a named total of revenues in the same table comes before the section's total. Every
company, table and amount here is made up.
"""
import contextlib
import io
from types import SimpleNamespace
import unittest

from equity_research_desk import Desk, Filing, read_quarter_table


def t(rows):
    return "<table>" + "".join("<tr>" + "".join(f"<td>{cell}</td>" for cell in row) + "</tr>" for row in rows) + "</table>"


TITLE = "<p>MADE UP CORP</p><p>STATEMENTS OF CONSOLIDATED INCOME</p><p>(In millions of dollars, except per share amounts)</p>"
HEAD = [["", "Three Months Ended", "Years Ended"], ["", "2026", "2025", "2026", "2025"]]
PARTS = [["Net sales", "$", "1,000", "$", "900", "$", "3,900", "$", "3,600"], ["Finance and interest income", "150", "140", "560", "530"],
         ["Other income", "50", "60", "240", "270"]]
TOTAL = ["Total", "1,200", "1,100", "4,700", "4,400"]
COSTS = [["Costs and Expenses"], ["Cost of sales", "700", "650", "2,800", "2,600"], ["Interest expense", "100", "90", "380", "350"],
         ["Total", "800", "740", "3,180", "2,950"]]
PER_SHARE = [["Per Share Data"], ["Basic", "$", "1.02", "$", "0.77", "$", "3.90", "$", "3.20"],
             ["Diluted", "$", "0.98", "$", "0.75", "$", "3.85", "$", "3.15"]]


def quarter(body):
    """What step 6 saves for a release with this body, with no network."""
    desk = Desk.__new__(Desk)
    desk.filings = {"8-K": Filing("8-K", "0000000000-26-000001", "2026-11-20", "x.htm", release_url="https://www.sec.gov/x.htm"),
                    "10-Q": Filing("10-Q", "0000000000-26-000002", "2026-11-01", "q.htm")}
    desk.get = lambda url: SimpleNamespace(content=f"<html><body>{body}</body></html>".encode("utf-8"))
    desk.facts, desk.computed_metrics, desk.quarter_results, desk.company_facts, desk.cik = {}, {}, {}, {"facts": {}}, "1"
    with contextlib.redirect_stdout(io.StringIO()):
        desk.step6()
    return desk


class TheTotalOfTheRevenueSection(unittest.TestCase):
    def test_the_total_row_is_the_quarters_revenue(self):
        desk = quarter(TITLE + t(HEAD + [["Net Sales and Revenues"]] + PARTS + [TOTAL] + COSTS + PER_SHARE))
        q = desk.quarter_results
        self.assertEqual((q["total_revenue"], q["prior_year_total_revenue"], q["diluted_eps"]), (1200.0, 1100.0, 0.98))
        self.assertAlmostEqual(desk.computed_metrics["quarter_revenue_growth"]["value"], 100 / 1100 * 100)
        self.assertIn("Reported revenue, Net Sales and Revenues: Total (three months ended 2026, USD millions): 1,200", q["results"])
        # The cited lines run from the row's own label to the amount.
        self.assertIn('quote: "Total', q["revenue_source"])
        self.assertIn('1,200"', q["revenue_source"])

    def test_a_section_headed_revenues_with_kinds_of_revenue(self):
        rows = HEAD + [["Revenues:"], ["Product", "700", "640", "2,700", "2,500"], ["Services", "500", "460", "2,000", "1,900"], TOTAL,
                       ["Cost of revenues:"], ["Product", "400", "380", "1,600", "1,500"], ["Services", "300", "280", "1,200", "1,100"],
                       ["Total", "700", "660", "2,800", "2,600"]] + PER_SHARE
        found = read_quarter_table(rows)
        self.assertEqual((found["revenue"], found["prior_revenue"], found["revenue_label"]), ("1,200", "1,100", "Revenues: Total"))

    def test_a_total_under_another_heading_is_never_revenue(self):
        # Costs, and the cost of revenues, have their totals too. With no total of revenues the table's own net
        # sales row stands, as before; a total of costs never takes its place.
        q = quarter(TITLE + t(HEAD + [["Net Sales and Revenues"]] + PARTS + COSTS + PER_SHARE)).quarter_results
        self.assertEqual((q["total_revenue"], q["prior_year_total_revenue"]), (1000.0, 900.0))
        rows = HEAD + [["Cost of revenues:"], ["Product", "400", "380", "1,600", "1,500"], ["Total", "700", "660", "2,800", "2,600"],
                       ["Net sales", "1,000", "900", "3,900", "3,600"]] + PER_SHARE
        self.assertEqual(read_quarter_table(rows)["revenue"], "1,000")

    def test_a_named_total_of_revenues_still_comes_first(self):
        rows = HEAD + [["Revenues:"], ["Product", "700", "640", "2,700", "2,500"], ["Total revenues", "1,200", "1,100", "4,700", "4,400"]] + PER_SHARE
        self.assertEqual(read_quarter_table(rows)["revenue_label"], "Total revenues")


class ASectionThatIsAPartOfTotalRevenues(unittest.TestCase):
    """Review finding R-3 (2026-12-02). A section's "Total" came before every named row, "Total revenues" included.
    In this table the section "Net sales" (equipment and parts) is a part: other revenue follows it, then "Total
    revenues". Claims 9 and 10 were the section's 1,000 and 900. The section's total now ranks after a named total of
    revenues and before every other row of revenue."""

    ROWS = HEAD + [["Revenues:"], ["Net sales:"], ["Equipment", "$", "600", "$", "550", "$", "2,300", "$", "2,100"],
                   ["Parts", "400", "350", "1,600", "1,500"], ["Total", "1,000", "900", "3,900", "3,600"],
                   ["Financial services revenues", "200", "180", "800", "720"],
                   ["Total revenues", "1,200", "1,080", "4,700", "4,320"]] + PER_SHARE

    def test_total_revenues_is_the_quarters_revenue(self):
        found = read_quarter_table(self.ROWS)
        self.assertEqual((found["revenue"], found["prior_revenue"], found["revenue_label"]), ("1,200", "1,080", "Total revenues"))
        desk = quarter(TITLE + t(self.ROWS))
        q = desk.quarter_results
        self.assertEqual((q["total_revenue"], q["prior_year_total_revenue"], q["diluted_eps"]), (1200.0, 1080.0, 0.98))
        self.assertAlmostEqual(desk.computed_metrics["quarter_revenue_growth"]["value"], 120 / 1080 * 100)
        self.assertIn('quote: "Total revenues', q["revenue_source"])

    def test_the_section_total_still_comes_before_every_other_row_of_revenue(self):
        # A row of each tier after the first opens the section; the section's total is still the quarter's revenue.
        for label in ("Net revenues", "Net sales", "Total service revenues and vehicle sales", "Sales"):
            with self.subTest(label=label):
                rows = HEAD + [["Net Sales and Revenues"], [label, "1,000", "900", "3,900", "3,600"],
                               ["Finance and interest income", "200", "200", "800", "800"], TOTAL] + PER_SHARE
                found = read_quarter_table(rows)
                self.assertEqual((found["revenue"], found["prior_revenue"], found["revenue_label"]),
                                 ("1,200", "1,100", "Net Sales and Revenues: Total"))


if __name__ == "__main__":
    unittest.main()
