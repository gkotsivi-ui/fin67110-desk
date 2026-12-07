"""Release income statements the quarter reader could not place (audit finding L2-03, with L3-07 and L7-07).

On a fresh-clone run of 2026-11-28 the release printed a "% Change" column after each period group and wrote the
change with a "%" on some rows only; every row without it held more amounts than periods and was skipped, so claims
9 to 11 were "not established by code". A sweep of saved releases (2025 and 2026) found more such layouts: the
period named only in the title above the table, quarter headers without "Ended" ("Second Quarter" beside
"Year-to-Date"), "Quarters Ended" in the plural, each column's end date inside its span cell, a row label in the
second cell, a revenue row labelled "Sales", diluted EPS in other words ("per diluted share", "assuming dilution",
a per-share row under a heading that says diluted), a block of paragraphs read as the table's title, and one percent
sign for two columns of shares of sales. Each layout is read now, and a row or a table the desk cannot place is still
not read: a missing claim costs nothing, a wrong one fails the audit. Every company, table and amount here is made up.
"""
import contextlib
import io
from types import SimpleNamespace
import unittest

from equity_research_desk import Desk, Filing, read_quarter_table


def t(rows):
    return "<table>" + "".join("<tr>" + "".join(f"<td>{cell}</td>" for cell in row) + "</tr>" for row in rows) + "</table>"


def p(*lines):
    return "".join(f"<p>{line}</p>" for line in lines)


TITLE = p("MADE UP CORP", "CONDENSED CONSOLIDATED STATEMENTS OF INCOME", "(In millions, except per share data)", "(Unaudited)")
CONTACT = p("Investor contact: Pat Example", "investors@madeup.example", "555-0100", "Tables follow")
THREE = [["", "Three Months Ended September 30,"], ["", "2026", "", "2025", ""]]
REVENUE = ["Revenue", "$", "1,000", "", "$", "900", ""]
EPS = ["Diluted earnings per share", "$", "0.98", "", "$", "0.75", ""]
RIGHT = (1000.0, 900.0, 0.98)
NOTHING = (None, None, None)


def money4(label, a, b, c, d):
    return [label, "$", a, "", "$", b, "", "$", c, "", "$", d, ""]


FOUR = [money4("Net revenue", "1,000", "900", "2,900", "2,600"), money4("Diluted earnings per share", "0.98", "0.75", "2.90", "2.30")]
FOUR_LONG_FIRST = [money4("Net revenue", "2,900", "2,600", "1,000", "900"), money4("Diluted earnings per share", "2.90", "2.30", "0.98", "0.75")]


def quarter(body):
    """What step 6 saves for a release with this body, with no network."""
    desk = Desk.__new__(Desk)
    desk.filings = {"8-K": Filing("8-K", "0000000000-26-000001", "2026-11-20", "x.htm", release_url="https://www.sec.gov/x.htm"),
                    "10-Q": Filing("10-Q", "0000000000-26-000002", "2026-11-01", "q.htm")}
    desk.get = lambda url: SimpleNamespace(content=f"<html><body>{body}</body></html>".encode("utf-8"))
    desk.facts, desk.computed_metrics, desk.quarter_results, desk.company_facts, desk.cik = {}, {}, {}, {"facts": {}}, "1"
    with contextlib.redirect_stdout(io.StringIO()):
        desk.step6()
    return desk.quarter_results


def figures(body):
    q = quarter(body)
    return q["total_revenue"], q["prior_year_total_revenue"], q["diluted_eps"]


class AChangePrintedWithoutItsPercentSign(unittest.TestCase):
    """The fresh-clone run's layout: a "% Change" column after each group of periods, "%" on some rows only."""
    HEAD = [["", "Three Months Ended", "Nine Months Ended"],
            ["in millions, except per share data", "November 1, 2026", "November 2, 2025", "% Change",
             "November 1, 2026", "November 2, 2025", "% Change"]]

    def test_the_change_column_is_dropped_by_its_place_in_the_header(self):
        rows = self.HEAD + [["Net sales", "$", "1,000", "$", "900", "11.1", "%", "$", "2,900", "$", "2,600", "11.5", "%"],
                            ["Cost of sales", "600", "560", "7.1", "1,750", "1,600", "9.4"],
                            ["Diluted earnings per share", "$", "0.98", "$", "0.75", "30.7", "$", "2.90", "$", "2.30", "26.1"]]
        self.assertEqual(figures(TITLE + t(rows)), RIGHT)

    def test_the_audits_made_up_rows(self):
        rows = [[], ["Three Months Ended", "Nine Months Ended"],
                ["in millions, except per share data", "November 1, 2026", "November 2, 2025", "% Change",
                 "November 1, 2026", "November 2, 2025", "% Change"],
                ["Net sales", "$", "500", "$", "400", "25.0", "%", "$", "1,500", "$", "1,200", "25.0", "%"],
                ["Cost of sales", "300", "250", "20.0", "900", "750", "20.0"],
                ["Net earnings", "$", "50", "$", "40", "25.0", "%", "$", "150", "$", "120", "25.0", "%"],
                ["Diluted earnings per share", "$", "1.10", "$", "0.90", "22.2", "$", "3.30", "$", "2.70", "22.2"]]
        found = read_quarter_table(rows)
        self.assertEqual((found["revenue"], found["prior_revenue"], found["eps"]), ("500", "400", "1.10"))

    def test_a_row_whose_amounts_cannot_be_placed_is_still_not_read(self):
        # One change with its "%", one without: five amounts for four periods and two changes.
        rows = self.HEAD + [["Net sales", "1,000", "900", "11.1", "%", "2,900", "2,600", "11.5"],
                            ["Diluted earnings per share", "0.98", "0.75", "30.7", "2.90", "2.30", "26.1"]]
        self.assertEqual(figures(TITLE + t(rows)), NOTHING)


class ThePeriodNamedAboveTheTable(unittest.TestCase):
    """The statement's span is printed in its title, above a table whose columns are bare years, oldest first."""
    ABOVE = p("MADE UP CORP", "Unaudited Consolidated Statements of Operations", "For the Three Months Ended July 31, 2025 and 2026",
              "(Dollars in millions, except per share amounts)")
    ROWS = [["", "2025", "", "2026", "", "Change"], ["Net sales", "$", "900", "", "$", "1,000", "", "11%"],
            ["Earnings per share:"], ["Basic", "$", "0.77", "", "$", "1.02", "", "32%"], ["Diluted", "$", "0.75", "", "$", "0.98", "", "31%"]]

    def test_the_title_above_names_the_quarter(self):
        q = quarter(CONTACT + self.ABOVE + t(self.ROWS))
        self.assertEqual((q["total_revenue"], q["prior_year_total_revenue"], q["diluted_eps"], q["revenue_unit"]), (1000.0, 900.0, 0.98, "USD millions"))

    def test_a_title_that_names_another_period_or_two_is_not_enough(self):
        for span in ("For the Three and Nine Months Ended July 31, 2025 and 2026", "For the Three Months and Nine Months Ended July 31, 2025 and 2026",
                     "For the Years Ended July 31, 2025 and 2026", "Results of Operations"):
            with self.subTest(span=span):
                above = p("MADE UP CORP", "Unaudited Consolidated Statements of Operations", span, "(Dollars in millions, except per share amounts)")
                self.assertEqual(figures(CONTACT + above + t(self.ROWS)), NOTHING)

    def test_a_table_that_names_its_own_period_is_not_read_by_the_title_above(self):
        self.assertEqual(figures(CONTACT + self.ABOVE + t([["", "Year Ended"]] + self.ROWS)), NOTHING)


class QuarterWordsWithoutEnded(unittest.TestCase):
    def test_an_ordinal_quarter_beside_a_longer_span(self):
        for first, second in (("SECOND QUARTER", "YEAR-TO-DATE"), ("Second Quarter", "First Two Quarters"),
                              ("Third Quarter of Fiscal", "First Three Quarters of Fiscal"), ("Fourth Quarter", "Full Year")):
            with self.subTest(header=first):
                rows = [["", first, "", second], ["", "2026", "", "2025", "", "2026", "", "2025", ""]] + FOUR
                self.assertEqual(figures(CONTACT + TITLE + t(rows)), RIGHT)

    def test_the_longer_span_first(self):
        rows = [["", "Year-to-Date", "Second Quarter"], ["", "2026", "2025", "2026", "2025"]] + FOUR_LONG_FIRST
        self.assertEqual(figures(CONTACT + TITLE + t(rows)), RIGHT)

    def test_quarters_ended_in_the_plural(self):
        rows = [["", "Quarters Ended September 30,", "Nine Months Ended September 30,"], ["", "2026", "2025", "2026", "2025"]] + FOUR
        self.assertEqual(figures(CONTACT + TITLE + t(rows)), RIGHT)

    def test_three_fiscal_quarters_are_not_one_quarter(self):
        rows = [["", "Three Fiscal Quarters Ended", "Fiscal Quarter Ended"],
                ["", "August 2, 2026", "August 3, 2025", "August 2, 2026", "August 3, 2025"]] + FOUR_LONG_FIRST
        self.assertEqual(figures(CONTACT + TITLE + t(rows)), RIGHT)

    def test_a_title_row_never_takes_the_place_of_a_header_that_says_ended(self):
        rows = [["Third Quarter Results"], ["", "Nine Months Ended", "Three Months Ended"], ["", "2026", "2025", "2026", "2025"]] + FOUR_LONG_FIRST
        self.assertEqual(figures(CONTACT + TITLE + t(rows)), RIGHT)


class EachColumnNamesItsSpanAndItsEnd(unittest.TestCase):
    def test_span_and_date_in_one_cell(self):
        rows = [["", "13 Weeks Ended August 1, 2026", "13 Weeks Ended August 2, 2025"], ["", "$", "% to Net sales", "$", "% to Net sales"],
                ["Net sales", "$", "950", "$", "860"], ["Other revenue", "50", "5.3", "%", "40", "4.7", "%"], ["Total revenue", "1,000", "900"],
                ["Diluted earnings per share", "$", "0.98", "$", "0.75"]]
        q = quarter(CONTACT + TITLE + t(rows))
        self.assertEqual((q["total_revenue"], q["prior_year_total_revenue"], q["diluted_eps"]), RIGHT)
        self.assertTrue(any("(13 weeks ended August 1, 2026, USD millions)" in line for line in q["results"]), q["results"])

    def test_a_row_of_years_under_such_cells_is_still_the_period_row(self):
        rows = [["", "Three Months Ended September 30, 2026", "Nine Months Ended September 30, 2026"], ["", "2026", "2025", "2026", "2025"]] + FOUR
        self.assertEqual(figures(CONTACT + TITLE + t(rows)), RIGHT)


class TheLabelInTheSecondCell(unittest.TestCase):
    def test_an_indented_label_in_a_cell_of_its_own(self):
        rows = THREE + [REVENUE, ["Net income per share:"], ["", "Basic", "$", "1.02", "", "$", "0.77", ""], ["", "Diluted", "$", "0.98", "", "$", "0.75", ""],
                        ["Weighted average shares outstanding:"], ["", "Basic", "196", "", "195", ""], ["", "Diluted", "204", "", "200", ""]]
        self.assertEqual(figures(CONTACT + TITLE + t(rows)), RIGHT)

    def test_a_count_of_shares_in_the_second_cell_is_still_not_eps(self):
        rows = THREE + [REVENUE, ["Weighted average shares outstanding:"], ["", "Basic", "196", "", "195", ""], ["", "Diluted", "204", "", "200", ""]]
        self.assertEqual(figures(CONTACT + TITLE + t(rows)), NOTHING)


class SalesIsARevenueRow(unittest.TestCase):
    def test_a_row_labelled_sales(self):
        self.assertEqual(figures(CONTACT + TITLE + t(THREE + [["SALES", "$", "1,000", "", "$", "900", ""], EPS])), RIGHT)

    def test_total_revenues_still_come_first(self):
        rows = THREE + [["Sales", "$", "950", "", "$", "860", ""], ["Other revenues", "50", "", "40", ""], ["Total revenues", "1,000", "", "900", ""], EPS]
        self.assertEqual(figures(CONTACT + TITLE + t(rows)), RIGHT)


class DilutedEpsInOtherWords(unittest.TestCase):
    def test_labels_that_say_diluted_another_way(self):
        for label in ("Net earnings per diluted share", "NET EARNINGS ATTRIBUTABLE TO MADE UP CORP. PER DILUTED COMMON\n SHARE",
                      "Net income attributable to Made Up Corp. stockholders per share, basic and diluted",
                      "Net income applicable to common shareholders per common share - Diluted",
                      "Net income per common share – assuming dilution"):
            with self.subTest(label=label):
                self.assertEqual(figures(CONTACT + TITLE + t(THREE + [REVENUE, [label, "$", "0.98", "", "$", "0.75", ""]])), RIGHT)

    def test_a_per_share_row_under_a_heading_that_says_diluted(self):
        rows = THREE + [REVENUE, ["Diluted income (loss) per share:"],
                        ["Net income per share from continuing operations", "$", "1.00", "", "$", "0.86", ""],
                        ["Net loss per share from discontinued operations", "(0.02", ")", "", "(0.11", ")", ""],
                        ["Net income per share", "$", "0.98", "", "$", "0.75", ""]]
        self.assertEqual(figures(CONTACT + TITLE + t(rows)), RIGHT)
        rows = THREE + [REVENUE, ["Per share - basic"], ["Net earnings attributable to Made Up Corp.", "$", "1.02", "", "$", "0.77", ""],
                        ["Per share - assuming dilution"], ["Net earnings attributable to Made Up Corp.", "$", "0.98", "", "$", "0.75", ""],
                        ["Weighted average shares outstanding - assuming dilution", "204", "", "200", ""]]
        self.assertEqual(figures(CONTACT + TITLE + t(rows)), RIGHT)

    def test_other_measures_counts_and_dollars_are_still_not_eps(self):
        for label in ("Adjusted earnings per share – assuming dilution", "Weighted-average shares outstanding – assuming dilution"):
            with self.subTest(label=label):
                self.assertEqual(figures(CONTACT + TITLE + t(THREE + [REVENUE, [label, "$", "1.31", "", "$", "1.05", ""]])), NOTHING)
        basic = THREE + [REVENUE, ["Basic income (loss) per share:"], ["Net income per share", "$", "1.02", "", "$", "0.77", ""]]
        self.assertEqual(figures(CONTACT + TITLE + t(basic)), NOTHING)
        # The dollars of a computation under a heading that says diluted are not a per-share amount.
        computation = THREE + [REVENUE, ["Computation of diluted earnings per share:"], ["Net income", "200", "", "150", ""],
                               ["Diluted shares", "204", "", "200", ""], EPS]
        self.assertEqual(figures(CONTACT + TITLE + t(computation)), RIGHT)


class AParagraphBlockIsNotATitle(unittest.TestCase):
    def test_a_block_of_paragraphs_above_the_title(self):
        prose = ("<div><p>This release contains non-GAAP financial measures. A reconciliation of each non-GAAP measure follows "
                 "the statements.</p><p>Contacts</p>Investor Relations: Pat Example, investors@madeup.example</div>")
        self.assertEqual(figures(prose + TITLE + t(THREE + [REVENUE, EPS])), RIGHT)

    def test_a_non_gaap_title_in_such_a_block_is_still_the_title(self):
        title = "<div><p>MADE UP CORP</p>Reconciliation of GAAP to Non-GAAP Results</div>"
        self.assertEqual(figures(CONTACT + title + t(THREE + [REVENUE, EPS])), NOTHING)


class OnePercentSignForTwoColumnsOfShares(unittest.TestCase):
    def test_a_share_of_sales_printed_without_its_percent_sign(self):
        rows = [["", "For the Quarter Ended"], ["", "July 31,", "% of Net", "August 1,", "% of Net"], ["", "2026", "Sales", "2025", "Sales"],
                ["Net sales", "$", "1,000", "100.00", "%", "$", "900", "100.00"], ["Gross profit", "320", "32.00", "290", "32.22"],
                ["Earnings per share:"], ["Diluted", "$", "0.98", "$", "0.75"]]
        self.assertEqual(figures(CONTACT + TITLE + t(rows)), RIGHT)


if __name__ == "__main__":
    unittest.main()
