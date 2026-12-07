"""Each core claim carries the filing's own printed line in the final report: core_claim_lines.py

The course's reader spot-checks one core claim of a report against the filing: it must carry a line the filing
contains. Until 2026-12-06 the desk's annual claims named an XBRL tag and no printed line, and its two release
claims named line numbers of a saved text file without the line (audit finding L7-06). Now the desk finds, in the
10-K text a run saved, the row that prints each fact: a label, then the two years' figures in the cells that
follow. It saves the rows, and the final report's core table prints each beside its claim's source. The
team's report, which the Verifier reads, is printed without them, and a run that saved no rows is composed as it
was. The company, its filings and every amount here are made up.
Run from the repository folder: python -m unittest discover -s tests
"""
from __future__ import annotations

import json
import tempfile
import types
import unittest
from pathlib import Path

import core_claim_lines as rows
from desk_hook import Hook, HookFailure
from desk_role_contracts import core_claims_table

FILING, END, PRIOR_END = "0000000001-26-000010", "2026-06-30", "2025-06-30"
# A 10-K as the desk saves it: one table cell on each line. Example Holdings reports in millions.
TEN_K = """Example Holdings makes made-up goods.
Our revenues grew because we sold more made-up goods to more customers than in any year before, in every region.
Fiscal Year Ended June 30,
2026
2025
Total revenues
$
9,216
$
8,143
Income from operations
1,358
1,104
Net income
$
1,012
$
873
Diluted net income per share
$
3.46
$
2.95
Long-term debt, less current portion
2,750
2,600
Current portion of long-term debt
500
250
Total stockholders' equity
6,231
5,874
Net cash provided by operating activities
$
1,640
$
1,402
Purchases of property and equipment
(
318
)
(
267
)
Net income
$
1,012
$
873
""".splitlines()
MILLION = 1_000_000
FACTS = {"revenue": (9_216 * MILLION, 8_143 * MILLION, "Revenues"),
         "operating_income": (1_358 * MILLION, 1_104 * MILLION, "OperatingIncomeLoss"),
         "net_income_attributable_to_parent": (1_012 * MILLION, 873 * MILLION, "NetIncomeLoss"),
         "diluted_eps": (3.46, 2.95, "EarningsPerShareDiluted"),
         "stockholders_equity": (6_231 * MILLION, 5_874 * MILLION, "StockholdersEquity"),
         "long_term_debt": (2_750 * MILLION, 2_600 * MILLION, "LongTermDebtNoncurrent"),
         "current_portion_of_long_term_debt": (500 * MILLION, 250 * MILLION, "LongTermDebtCurrent"),
         "cash_from_operations": (1_640 * MILLION, 1_402 * MILLION, "NetCashProvidedByUsedInOperatingActivities"),
         "additions_to_property_and_equipment": (318 * MILLION, 267 * MILLION, "PaymentsToAcquirePropertyPlantAndEquipment")}
METRICS = {"revenue_growth": {"value": 13.176962, "unit": "%", "formula": "(9216000000 - 8143000000) / 8143000000"},
           "operating_margin": {"value": 14.735243, "unit": "%", "formula": "1358000000 / 9216000000"},
           "return_on_average_equity": {"value": 16.72036, "unit": "%", "formula": "1012000000 / ((6231000000 + 5874000000) / 2)"},
           "debt_to_equity": {"value": 0.521586, "unit": "ratio", "formula": "(2750000000 + 500000000) / 6231000000"},
           "free_cash_flow": {"value": 1_322 * MILLION, "unit": "USD", "formula": "1640000000 - 318000000"},
           "quarter_revenue_growth": {"value": 12.5, "unit": "%", "formula": "(2430.0 - 2160.0) / 2160.0 * 100"}}
QUARTER = {"total_revenue": 2430.0, "total_revenue_printed": "2,430", "revenue_unit": "USD millions", "diluted_eps": 0.91,
           "revenue_source": 'earnings_release_Ex99-1.txt:L41-L42; quote: "Total revenues\\n2,430"',
           "prior_revenue_source": 'earnings_release_Ex99-1.txt:L41-L43; quote: "Total revenues\\n2,430\\n2,160"',
           "diluted_eps_source": 'earnings_release_Ex99-1.txt:L60-L62; quote: "Diluted net income per share\\n$\\n0.91"'}


def saved_fact(now: float, before: float, tag: str) -> dict:
    return {"value": now, "prior_value": before, "tag": tag, "period_end": END, "prior_period_end": PRIOR_END,
            "filing": FILING, "prior_filing": FILING}


def run_folder(text: list[str] | None = TEN_K, facts: dict | None = None) -> Path:
    """A run folder with the saved facts, the saved calculations and, unless text is None, the saved 10-K text."""
    run = Path(tempfile.mkdtemp())
    facts = FACTS if facts is None else facts
    (run / "facts.json").write_text(json.dumps({"facts": {name: saved_fact(*item) for name, item in facts.items()}}), encoding="utf-8")
    (run / "calculated_facts.json").write_text(json.dumps({"metrics": METRICS, "quarter_results": QUARTER}), encoding="utf-8")
    if text is not None:
        (run / "10-K.txt").write_text("\n".join(text) + "\n", encoding="utf-8")
    return run


def pair(now: float, before: float, per_share: bool = False) -> list[tuple[str, str]]:
    return rows.printed_pairs(now, before, per_share)


class TheRowThatPrintsAFact(unittest.TestCase):
    """row_of: a label, then the two years' figures, in one of the shapes statements use."""

    def test_a_row_in_millions_is_found_with_its_lines_counted_from_one(self) -> None:
        self.assertEqual(rows.row_of(TEN_K, pair(9_216 * MILLION, 8_143 * MILLION)), (6, 10, "Total revenues\n$\n9,216\n$\n8,143"))

    def test_a_row_without_currency_signs_is_found(self) -> None:
        self.assertEqual(rows.row_of(TEN_K, pair(1_358 * MILLION, 1_104 * MILLION)), (11, 13, "Income from operations\n1,358\n1,104"))

    def test_a_statement_in_thousands_and_one_in_dollars_are_found(self) -> None:
        thousands = ["Total revenues", "9,216,450", "8,143,120"]
        dollars = ["Total revenues", "$9,216,450,000", "$8,143,120,000"]
        self.assertEqual(rows.row_of(thousands, pair(9_216_450_000, 8_143_120_000)), (1, 3, "Total revenues\n9,216,450\n8,143,120"))
        self.assertEqual(rows.row_of(dollars, pair(9_216_450_000, 8_143_120_000)), (1, 3, "Total revenues\n$9,216,450,000\n$8,143,120,000"))

    def test_a_per_share_figure_is_found_to_the_cent(self) -> None:
        self.assertEqual(rows.row_of(TEN_K, pair(3.46, 2.95, per_share=True)), (19, 23, "Diluted net income per share\n$\n3.46\n$\n2.95"))
        # The data holds 7.8; the statement prints 7.80.
        self.assertEqual(rows.row_of(["Diluted", "$", "7.80", "$", "6.36"], pair(7.8, 6.36, per_share=True)), (1, 5, "Diluted\n$\n7.80\n$\n6.36"))

    def test_figures_in_brackets_are_found_and_the_last_bracket_is_kept(self) -> None:
        # A payment is printed in brackets; the filing may set each bracket in a cell of its own, or not.
        self.assertEqual(rows.row_of(TEN_K, pair(318 * MILLION, 267 * MILLION)),
                         (38, 44, "Purchases of property and equipment\n(\n318\n)\n(\n267\n)"))
        self.assertEqual(rows.row_of(["Purchases of property and equipment", "(318)", "(267)"], pair(318 * MILLION, 267 * MILLION)),
                         (1, 3, "Purchases of property and equipment\n(318)\n(267)"))
        self.assertEqual(rows.row_of(["Total deficit", "(318", ")", "(267", ")"], pair(-318 * MILLION, -267 * MILLION)),
                         (1, 5, "Total deficit\n(318\n)\n(267\n)"))

    def test_the_first_row_that_prints_the_pair_is_the_one(self) -> None:
        # Net income is printed twice in the made-up 10-K, at lines 14 and 45.
        self.assertEqual(rows.row_of(TEN_K, pair(1_012 * MILLION, 873 * MILLION))[:2], (14, 18))

    def test_no_row_unless_the_two_years_figures_stand_in_one_of_the_shapes(self) -> None:
        for text in (["Total revenues", "9,216"],                              # one column
                     ["Total revenues", "9,216", "7,777"],                     # another prior year
                     ["Total revenues", "9,216", "13.2", "1.1", "8,143"],      # two columns between the two
                     ["Total revenues", "9,216", "as restated", "8,143"],      # words between the two
                     ["Total revenues", "9,216", "7,777", "Total costs", "8,143"],
                     ["Total revenues", "8,143", "7,777", "9,216"],            # the older year first, a figure between
                     ["Total revenues", "8,143", "as restated", "9,216"],      # the older year first, words between
                     ["Total revenues", "7,502", "6,811", "8,143", "9,216"]):  # two more years ahead of the two
            with self.subTest(text=text):
                self.assertIsNone(rows.row_of(text, pair(9_216 * MILLION, 8_143 * MILLION)))

    def test_a_statement_that_prints_the_older_year_first_is_found(self) -> None:
        wanted = pair(9_216 * MILLION, 8_143 * MILLION)
        self.assertEqual(rows.row_of(["Total revenues", "8,143", "9,216"], wanted), (1, 3, "Total revenues\n8,143\n9,216"))
        # The columns after the two years, a change and its share here, are no part of the row quoted.
        self.assertEqual(rows.row_of(["Total revenues", "$", "8,143", "$", "9,216", "$", "1,073", "13", "%"], wanted),
                         (1, 5, "Total revenues\n$\n8,143\n$\n9,216"))
        # Three years, the oldest first: one more figure, the year before, stands ahead of the two.
        self.assertEqual(rows.row_of(["Total revenues", "$", "7,502", "$", "8,143", "$", "9,216"], wanted),
                         (1, 7, "Total revenues\n$\n7,502\n$\n8,143\n$\n9,216"))
        self.assertEqual(rows.row_of(["Purchases of property and equipment", "(", "241", ")", "(", "267", ")", "(", "318", ")"],
                                     pair(318 * MILLION, 267 * MILLION)),
                         (1, 10, "Purchases of property and equipment\n(\n241\n)\n(\n267\n)\n(\n318\n)"))

    def test_a_row_with_this_year_first_comes_before_one_with_the_older_year_first(self) -> None:
        wanted = pair(9_216 * MILLION, 8_143 * MILLION)
        text = ["Revenues, two years", "8,143", "9,216", "Total revenues", "9,216", "8,143"]
        self.assertEqual(rows.row_of(text, wanted), (4, 6, "Total revenues\n9,216\n8,143"))
        # A row with the older year first comes before one with a figure between the two.
        text = ["Total revenues", "9,216", "13.2", "8,143", "Revenues, two years", "8,143", "9,216"]
        self.assertEqual(rows.row_of(text, wanted), (5, 7, "Revenues, two years\n8,143\n9,216"))
        # Of two rows that print the older year first, the first.
        text = ["Consolidated revenues", "8,143", "9,216", "Revenues", "7,502", "8,143", "9,216"]
        self.assertEqual(rows.row_of(text, wanted), (1, 3, "Consolidated revenues\n8,143\n9,216"))

    def test_an_amount_that_a_statement_prints_with_one_decimal_is_found(self) -> None:
        wanted = pair(8_194_600_000, 5_767_300_000)
        self.assertEqual(rows.row_of(["Net revenue", "$", "8,194.6", "$", "5,767.3"], wanted), (1, 5, "Net revenue\n$\n8,194.6\n$\n5,767.3"))
        # A whole number of millions in a statement that prints one decimal.
        self.assertEqual(rows.row_of(["Net earnings", "453.8", "367.0"], pair(453_800_000, 367_000_000)), (1, 3, "Net earnings\n453.8\n367.0"))
        # Nothing is rounded: 8,194.64 million is not looked for as 8,194.6, and a table in billions is not read.
        self.assertIsNone(rows.row_of(["Net revenue", "8,194.6", "5,767.3"], pair(8_194_640_000, 5_767_300_000)))
        self.assertIsNone(rows.row_of(["Net revenue", "8.2", "5.8"], wanted))

    def test_a_note_in_brackets_between_the_label_and_the_figures_is_no_label(self) -> None:
        wanted = pair(5_266_292_000, 4_948_587_000)
        self.assertEqual(rows.row_of(["Net sales", "(in thousands)", "$", "5,266,292", "$", "4,948,587"], wanted),
                         (1, 6, "Net sales\n(in thousands)\n$\n5,266,292\n$\n4,948,587"))
        self.assertEqual(rows.row_of(["Net sales", "(a)", "5,266,292", "4,948,587"], wanted), (1, 4, "Net sales\n(a)\n5,266,292\n4,948,587"))
        for text in (["(in thousands)", "$", "5,266,292", "$", "4,948,587"],                        # no label before the note
                     ["2026", "(in thousands)", "5,266,292", "4,948,587"],                          # a year before the note
                     ["Net sales", "(in thousands)", "(unaudited)", "5,266,292", "4,948,587"]):     # two notes
            with self.subTest(text=text):
                self.assertIsNone(rows.row_of(text, wanted))
        # A label that begins and ends with a bracket is a label, not a note.
        self.assertEqual(rows.row_of(["(Loss) income from operations (GAAP)", "5,266,292", "4,948,587"], wanted),
                         (1, 3, "(Loss) income from operations (GAAP)\n5,266,292\n4,948,587"))

    def test_a_row_labelled_only_total_comes_after_every_row_that_says_more(self) -> None:
        wanted = pair(9_216 * MILLION, 8_143 * MILLION)
        # A table by segment ends in "Total"; the statement's own row, further on, names what it totals.
        text = ["Total", "$", "9,216", "$", "8,143", "Total revenues", "9,216", "13.2", "8,143"]
        self.assertEqual(rows.row_of(text, wanted), (6, 9, "Total revenues\n9,216\n13.2\n8,143"))
        for label in ("Total", "TOTAL", "Total:"):
            with self.subTest(label=label):
                self.assertEqual(rows.row_of([label, "9,216", "8,143", "Net sales", "8,143", "9,216"], wanted), (4, 6, "Net sales\n8,143\n9,216"))
                # Where no other row prints the two figures, the total's row is the one.
                self.assertEqual(rows.row_of([label, "9,216", "8,143"], wanted), (1, 3, label + "\n9,216\n8,143"))
        # "Total net sales" says what it totals.
        self.assertEqual(rows.row_of(["Total net sales", "9,216", "8,143", "Net sales", "9,216", "8,143"], wanted), (1, 3, "Total net sales\n9,216\n8,143"))

    def test_a_share_printed_with_a_percent_sign_is_never_one_of_the_two_amounts(self) -> None:
        wanted = pair(45 * MILLION, 43 * MILLION)
        self.assertEqual(rows.row_of(["Purchases of equipment", "45", "43"], wanted), (1, 3, "Purchases of equipment\n45\n43"))
        self.assertIsNone(rows.row_of(["Gross margin", "45%", "43%"], wanted))
        self.assertIsNone(rows.row_of(["Gross margin", "45", "%", "43", "%"], wanted))          # the sign in a cell of its own
        self.assertIsNone(rows.row_of(["Effective tax rate", "3.46%", "2.95%"], pair(3.46, 2.95, per_share=True)))
        # A share may stand between the two years' amounts, with its sign in its own cell or in the next.
        self.assertEqual(rows.row_of(["Income from operations", "1,358", "14.74%", "1,104", "13.56%"], pair(1_358 * MILLION, 1_104 * MILLION)),
                         (1, 4, "Income from operations\n1,358\n14.74%\n1,104"))

    def test_one_column_of_figures_may_stand_between_the_two_years(self) -> None:
        # A statement that prints each year's share of sales beside the year: 1,358 | 14.74 | 1,104 | 13.56.
        wanted = pair(1_358 * MILLION, 1_104 * MILLION)
        self.assertEqual(rows.row_of(["Income from operations", "1,358", "14.74", "1,104", "13.56"], wanted),
                         (1, 4, "Income from operations\n1,358\n14.74\n1,104"))
        self.assertEqual(rows.row_of(["Income from operations", "$", "1,358", "14.74", "%", "$", "1,104", "13.56", "%"], wanted),
                         (1, 7, "Income from operations\n$\n1,358\n14.74\n%\n$\n1,104"))
        self.assertEqual(rows.row_of(["Income from operations", "1,358", "—", "1,104"], wanted), (1, 4, "Income from operations\n1,358\n—\n1,104"))
        # The next cell is taken when it is the prior year's figure, whatever follows it.
        self.assertEqual(rows.row_of(["Income from operations", "1,358", "1,104", "1,104"], wanted), (1, 3, "Income from operations\n1,358\n1,104"))

    def test_a_row_with_the_two_figures_side_by_side_comes_before_one_with_a_figure_between(self) -> None:
        # A table of shares of sales is printed before the statement itself: the statement's row is the one quoted.
        wanted = pair(1_358 * MILLION, 1_104 * MILLION)
        text = ["Income from operations", "1,358", "14.74", "1,104", "13.56", "Operating income", "1,358", "1,104",
                "Income from operations", "1,358", "14.74", "1,104", "Operating income", "1,358", "1,104"]
        self.assertEqual(rows.row_of(text, wanted), (6, 8, "Operating income\n1,358\n1,104"))
        # Of two rows with a figure between, the first.
        self.assertEqual(rows.row_of(text[:5] + text[8:12], wanted), (1, 4, "Income from operations\n1,358\n14.74\n1,104"))

    def test_a_cell_that_prints_nothing_is_passed_over(self) -> None:
        # Some filings set a cell that holds only a zero-width space between two others.
        text = ["\u200b", "Net cash provided by operating activities", "\u200b", "$", "1,640", "\u200b", "$", "1,402", "\u200b"]
        self.assertEqual(rows.row_of(text, pair(1_640 * MILLION, 1_402 * MILLION)),
                         (2, 8, "Net cash provided by operating activities\n$\n1,640\n$\n1,402"))
        text = ["Purchases of property and equipment", "\u200b", "(", "318", ")", "\u200b", "(", "267", ")", "\u200b"]
        self.assertEqual(rows.row_of(text, pair(318 * MILLION, 267 * MILLION)),
                         (1, 9, "Purchases of property and equipment\n(\n318\n)\n(\n267\n)"))
        # A character that is not seen, inside a cell or beside it, is no part of what the cell prints.
        self.assertEqual(rows.row_of(["\ufeffTotal\u200b revenues\u00a0", "\u200b9,216", "8,143\u200b"], pair(9_216 * MILLION, 8_143 * MILLION)),
                         (1, 3, "Total revenues\n9,216\n8,143"))
        self.assertEqual([rows.seen(cell) for cell in ("\u200b", " \u2060\u200d ", "\u200b 9,216 \u200b", "")], ["", "", "9,216", ""])

    def test_a_cell_that_prints_nothing_is_not_a_label(self) -> None:
        self.assertIsNone(rows.row_of(["\u200b", "9,216", "8,143"], pair(9_216 * MILLION, 8_143 * MILLION)))

    def test_of_two_rows_with_the_same_figures_the_one_whose_label_holds_the_word_is_taken(self) -> None:
        # Basic and diluted earnings per share are equal, and the statement prints the basic row first.
        text = ["Basic", "$", "3.46", "$", "2.95", "Diluted", "$", "3.46", "$", "2.95"]
        wanted = pair(3.46, 2.95, per_share=True)
        self.assertEqual(rows.row_of(text, wanted), (1, 5, "Basic\n$\n3.46\n$\n2.95"))
        self.assertEqual(rows.row_of(text, wanted, ("dilut",)), (6, 10, "Diluted\n$\n3.46\n$\n2.95"))
        for label in ("Net income per share, assuming dilution", "DILUTED EARNINGS PER SHARE", "Basic and diluted"):
            with self.subTest(label=label):
                self.assertEqual(rows.row_of(["Basic", "3.46", "2.95", label, "3.46", "2.95"], wanted, ("dilut",)), (4, 6, label + "\n3.46\n2.95"))
        # No label holds the word: the first row that prints the two figures is the one, as it is without a word.
        self.assertEqual(rows.row_of(["Net income per share", "3.46", "2.95", "Net income per share", "3.46", "2.95"], wanted, ("dilut",)),
                         (1, 3, "Net income per share\n3.46\n2.95"))
        self.assertIsNone(rows.row_of(["Diluted", "3.46", "2.94"], wanted, ("dilut",)))   # the word finds no row by itself
        # The label counts for more than the place of the figures: a diluted row with a figure between its two years
        # comes before a basic row without one, and of two diluted rows the one with its figures side by side.
        self.assertEqual(rows.row_of(["Basic", "3.46", "2.95", "Diluted", "3.46", "17.3", "2.95"], wanted, ("dilut",)), (4, 7, "Diluted\n3.46\n17.3\n2.95"))
        self.assertEqual(rows.row_of(["Diluted", "3.46", "17.3", "2.95", "Basic", "3.46", "2.95", "Diluted", "3.46", "2.95"], wanted, ("dilut",)),
                         (8, 10, "Diluted\n3.46\n2.95"))

    def test_the_current_portion_of_debt_is_quoted_from_a_row_that_says_current(self) -> None:
        # The year's repayments of debt equal its current portion, and the cash flow statement is printed first.
        wanted, words = pair(4_219_000, 4_219_000), rows.LABEL_WORDS["current_portion_of_long_term_debt"]
        text = ["Repayments of long-term debt", "(", "4,219", ")", "(", "4,219", ")",
                "Current maturities of long-term debt", "(", "4,219", ")", "(", "4,219", ")"]
        self.assertEqual(rows.row_of(text, wanted), (1, 7, "Repayments of long-term debt\n(\n4,219\n)\n(\n4,219\n)"))
        self.assertEqual(rows.row_of(text, wanted, words), (8, 14, "Current maturities of long-term debt\n(\n4,219\n)\n(\n4,219\n)"))
        for label in ("Current portion of long-term debt", "Short-term debt", "Long-term debt due within one year", "Less current portion"):
            with self.subTest(label=label):
                self.assertEqual(rows.row_of(["Repayments of debt", "4,219", "4,219", label, "4,219", "4,219"], wanted, words),
                                 (4, 6, label + "\n4,219\n4,219"))
        # A row that says none of the words is still the one quoted when no other prints the two figures.
        self.assertEqual(rows.row_of(["Convertible senior notes, net", "4,219", "3,870"], pair(4_219_000, 3_870_000), words),
                         (1, 3, "Convertible senior notes, net\n4,219\n3,870"))

    def test_two_equal_years_are_found_side_by_side_and_not_behind_another_figure(self) -> None:
        wanted = pair(4_219_000, 4_219_000)
        self.assertEqual(rows.row_of(["Current maturities of long-term debt", "4,219", "4,219"], wanted),
                         (1, 3, "Current maturities of long-term debt\n4,219\n4,219"))
        # A table of payments by year prints a total, then each year: the equal pair is two columns of another row.
        self.assertIsNone(rows.row_of(["Long-term debt principal payment", "$", "73,828", "$", "4,219", "$", "4,219", "$", "65,390"], wanted))
        # Where the years differ, the same row would be read as three years with the oldest first.
        self.assertIsNotNone(rows.row_of(["Total revenues", "$", "73,828", "$", "4,219", "$", "4,871"], pair(4_871_000, 4_219_000)))
        # A share of sales may still stand between two equal years.
        self.assertEqual(rows.row_of(["Depreciation", "4,219", "1.2", "4,219"], wanted), (1, 4, "Depreciation\n4,219\n1.2\n4,219"))

    def test_no_row_without_a_label_of_words_just_before_the_figure(self) -> None:
        for text in (["9,216", "8,143"],                                       # no label at all
                     ["Total revenues", "10,004", "9,216", "8,143"],           # the pair sits in later columns of another row
                     ["2026", "9,216", "8,143"],                               # a year is not a label
                     ["—", "9,216", "8,143"],                             # nor is a dash
                     ["x" * 201, "9,216", "8,143"]):                           # nor is a sentence
            with self.subTest(text=text[0][:20]):
                self.assertIsNone(rows.row_of(text, pair(9_216 * MILLION, 8_143 * MILLION)))

    def test_a_figure_is_matched_as_printed_and_not_inside_another(self) -> None:
        # 2,026 and 2,025 (millions) are not the years 2026 and 2025 of a column heading, and 216 is not 9,216.
        self.assertIsNone(rows.row_of(["Fiscal Year Ended June 30,", "2026", "2025"], pair(2_026 * MILLION, 2_025 * MILLION)))
        self.assertIsNone(rows.row_of(["Total revenues", "9,216", "8,143"], pair(216 * MILLION, 143 * MILLION)))
        self.assertIsNone(rows.row_of(["Total revenues", "19,216", "8,143"], pair(9_216 * MILLION, 8_143 * MILLION)))

    def test_a_row_too_wide_to_be_one_row_is_not_quoted(self) -> None:
        wanted = pair(9_216 * MILLION, 8_143 * MILLION)
        self.assertIsNone(rows.row_of(["Total revenues", *["$"] * 10, "9,216", "8,143"], wanted))
        self.assertEqual(rows.row_of(["Total revenues", *["$"] * 9, "9,216", "8,143"], wanted)[:2], (1, 12))
        # The widest row a statement sets is quoted whole: a note, three years, each figure in brackets of its own.
        text = ["Total deficit", "(in millions)", "(", "7,502", ")", "(", "8,143", ")", "(", "9,216", ")"]
        self.assertEqual(rows.row_of(text, wanted), (1, 11, "\n".join(text)))


class TheFiguresToLookFor(unittest.TestCase):
    """printed_pairs: how a statement may print the two figures, and when they say too little to find a row by."""

    def test_an_amount_is_looked_for_in_each_unit_that_states_it_exactly(self) -> None:
        self.assertEqual(pair(9_216 * MILLION, 8_143 * MILLION),
                         [("9,216", "8,143"), ("9,216.0", "8,143.0"), ("9,216,000", "8,143,000"), ("9,216,000,000", "8,143,000,000")])
        self.assertEqual(pair(8_194_600_000, 5_767_300_000), [("8,194.6", "5,767.3"), ("8,194,600", "5,767,300"), ("8,194,600,000", "5,767,300,000")])
        self.assertEqual(pair(9_216_450_000, 8_143_120_000), [("9,216,450", "8,143,120"), ("9,216,450,000", "8,143,120,000")])
        self.assertEqual(pair(9_216_450_321, 8_143_120_654), [("9,216,450,321", "8,143,120,654")])
        # One decimal only where both years are stated to it: 8,194.6 million beside 5,767.34 million is not.
        self.assertEqual(pair(8_194_600_000, 5_767_340_000), [("8,194,600", "5,767,340"), ("8,194,600,000", "5,767,340,000")])

    def test_a_negative_amount_is_looked_for_by_its_digits(self) -> None:
        self.assertEqual(pair(-9_917 * MILLION, -14_231 * MILLION)[0], ("9,917", "14,231"))
        self.assertEqual(pair(-0.42, 1.37, per_share=True), [("0.42", "1.37")])

    def test_two_round_figures_are_not_looked_for(self) -> None:
        # "Thereafter 4,000 2,000" in a table of maturities is not the current portion of the debt.
        for now, before in ((4_000 * MILLION, 2_000 * MILLION), (500 * MILLION, 250 * MILLION), (100 * MILLION, 90 * MILLION)):
            with self.subTest(now=now):
                self.assertEqual(pair(now, before), [])
        self.assertEqual(pair(2.5, 2.0, per_share=True), [])
        self.assertNotEqual(pair(4_000 * MILLION, 3_875 * MILLION), [])        # one round figure beside a full one is enough

    def test_a_missing_a_zero_or_an_unreadable_value_is_not_looked_for(self) -> None:
        for now, before in ((None, 8_143 * MILLION), (9_216 * MILLION, None), (0, 8_143 * MILLION), (9_216 * MILLION, 0),
                            ("not a number", 1), (True, 8_143 * MILLION), (float("nan"), 1.0), (float("inf"), 1.0),
                            (10 ** 40 + 1, 8_143 * MILLION), ([], {})):        # too large for the arithmetic; no amount at all
            with self.subTest(now=now, before=before):
                self.assertEqual(pair(now, before), [])

    def test_a_dash_prints_no_figure_and_words_are_not_a_figure(self) -> None:
        self.assertEqual([rows.figure(cell) for cell in ("—", "-", "Total revenues", "$ 9,216", "(318)", "3.46", "12%", "9,216 million")],
                         ["", "", None, "9,216", "318", "3.46", "12%", None])
        # A share keeps its percent sign, so that it is never taken for an amount.
        self.assertEqual([rows.figure(cell) for cell in ("14.7%", "(2.5)%", "14.7 %", "14.7")], ["14.7%", "2.5%", "14.7%", "14.7"])


class TheSavedLines(unittest.TestCase):
    """find, save, saved and check: what a run saves, and what the hook refuses."""

    def test_every_fact_with_a_printed_row_is_found_and_a_round_pair_is_not(self) -> None:
        found = rows.find(run_folder())
        self.assertEqual(found["file"], "10-K.txt")
        self.assertEqual(sorted(found["lines"]), sorted(set(FACTS) - {"current_portion_of_long_term_debt"}))
        self.assertEqual(found["lines"]["revenue"], {"first_line": 6, "last_line": 10, "quote": "Total revenues\n$\n9,216\n$\n8,143"})
        self.assertEqual(found["lines"]["stockholders_equity"]["quote"], "Total stockholders' equity\n6,231\n5,874")

    def test_each_saved_line_is_the_saved_texts_own(self) -> None:
        run = run_folder()
        for name, row in rows.find(run)["lines"].items():
            with self.subTest(name=name):
                self.assertEqual("\n".join(TEN_K[row["first_line"] - 1:row["last_line"]]), row["quote"])

    def test_diluted_earnings_per_share_are_quoted_from_the_row_that_names_dilution(self) -> None:
        # Basic and diluted are equal in both years, and the basic row is printed first.
        text = [*TEN_K[:18], "Basic net income per share", "$", "3.46", "$", "2.95", *TEN_K[18:]]
        found = rows.find(run_folder(text=text))["lines"]
        self.assertEqual(found["diluted_eps"], {"first_line": 24, "last_line": 28, "quote": "Diluted net income per share\n$\n3.46\n$\n2.95"})
        # Every other fact is found by its figures alone: the same rows, five lines further down after the new row.
        plain = rows.find(run_folder())["lines"]
        self.assertEqual({name: row["quote"] for name, row in found.items()}, {name: row["quote"] for name, row in plain.items()})
        self.assertEqual(found["revenue"], plain["revenue"])
        self.assertEqual(found["stockholders_equity"]["first_line"], plain["stockholders_equity"]["first_line"] + 5)

    def test_the_current_portion_is_quoted_from_the_row_that_says_current(self) -> None:
        # The year's repayments equal the current portion in both years, and the cash flow row is printed first.
        facts = {**FACTS, "current_portion_of_long_term_debt": (412 * MILLION, 287 * MILLION, "LongTermDebtCurrent")}
        text = ["Repayments of long-term debt", "(412)", "(287)", *TEN_K[:26], "Current portion of long-term debt", "412", "287", *TEN_K[29:]]
        found = rows.find(run_folder(text=text, facts=facts))["lines"]
        self.assertEqual(found["current_portion_of_long_term_debt"],
                         {"first_line": 30, "last_line": 32, "quote": "Current portion of long-term debt\n412\n287"})
        self.assertEqual(sorted(found), sorted(FACTS))

    def test_rows_set_with_cells_that_print_nothing_are_found_and_quoted_without_them(self) -> None:
        text = [cell for line in TEN_K for cell in (line, "\u200b")]
        found = rows.find(run_folder(text=text))["lines"]
        plain = rows.find(run_folder())["lines"]
        self.assertEqual(sorted(found), sorted(plain))
        self.assertEqual({name: row["quote"] for name, row in found.items()}, {name: row["quote"] for name, row in plain.items()})
        self.assertEqual((found["revenue"]["first_line"], found["revenue"]["last_line"]), (11, 19))

    def test_a_run_without_a_10k_text_or_without_facts_finds_nothing_and_does_not_stop(self) -> None:
        empty = {"file": "10-K.txt", "lines": {}}
        self.assertEqual(rows.find(run_folder(text=None)), empty)
        self.assertEqual(rows.find(tempfile.mkdtemp()), empty)
        broken = run_folder()
        (broken / "facts.json").write_text("{not json", encoding="utf-8")
        self.assertEqual(rows.find(broken), empty)
        odd = run_folder(facts={})
        (odd / "facts.json").write_text(json.dumps({"facts": {"revenue": "not a fact", "diluted_eps": {"value": "x", "prior_value": []}}}), encoding="utf-8")
        self.assertEqual(rows.find(odd), empty)

    def test_a_run_that_saved_no_lines_has_none(self) -> None:
        run = run_folder()
        self.assertIsNone(rows.saved(run))
        self.assertEqual(rows.save(run), rows.saved(run))
        (run / rows.NAME).write_text("[1, 2]", encoding="utf-8")
        self.assertIsNone(rows.saved(run))

    def test_a_saved_file_of_another_form_prints_no_line_and_raises_nothing(self) -> None:
        # The hook refuses such a file (the saved lines differ from the rows found); printing it must not fail first.
        for data in (None, {}, {"lines": [1, 2]}, {"lines": "revenue"}, {"lines": {"revenue": "L6"}}, {"lines": {"revenue": {"first_line": 6}}}):
            with self.subTest(data=data):
                self.assertEqual(rows.shown(data, "revenue"), "")
        self.assertEqual(rows.shown({"lines": {"revenue": {"quote": "Total revenues\n9,216\n8,143"}}}, "revenue"),
                         '10-K.txt:LNone-LNone: "Total revenues 9,216 8,143"')
        run = run_folder()
        data = rows.save(run)
        for edited in ({"lines": [1, 2]}, {"file": "10-K.txt", "lines": {"revenue": {"quote": "Total revenues\n9,216\n8,143"}}}):
            with self.subTest(edited=edited), self.assertRaises(ValueError):
                rows.check(run, edited)
        rows.check(run, data)

    def test_the_saved_lines_pass_the_check_and_any_edit_is_refused(self) -> None:
        run = run_folder()
        data = rows.save(run)
        rows.check(run, rows.saved(run))
        for change in (lambda d: d["lines"]["revenue"].update(quote="Total revenues\n$\n9,999\n$\n8,143"),   # another figure
                       lambda d: d["lines"]["revenue"].update(first_line=7),                                  # another place
                       lambda d: d["lines"].pop("operating_income"),                                          # a row taken out
                       lambda d: d["lines"].update(current_portion_of_long_term_debt={"first_line": 27, "last_line": 29, "quote": "Current portion of long-term debt\n500\n250"}),
                       lambda d: d.update(file="10-Q.txt")):
            edited = json.loads(json.dumps(data))
            change(edited)
            with self.subTest(edited=edited), self.assertRaisesRegex(ValueError, "differ from the rows the saved 10-K text prints"):
                rows.check(run, edited)

    def test_lines_that_a_changed_filing_text_no_longer_holds_are_refused(self) -> None:
        run = run_folder()
        data = rows.save(run)
        (run / "10-K.txt").write_text("\n".join(TEN_K).replace("9,216", "9,217") + "\n", encoding="utf-8")
        with self.assertRaises(ValueError):
            rows.check(run, data)

    def test_the_hook_checks_the_saved_file_by_its_name(self) -> None:
        run = run_folder()
        rows.save(run)
        # The hook also checks the saved facts against SEC's saved company facts, so the stand-in holds them.
        observations: dict = {}
        for now, before, tag in FACTS.values():
            unit = "USD/shares" if tag.startswith("EarningsPerShare") else "USD"
            observations[tag] = {"units": {unit: [{"end": END, "accn": FILING, "val": now}, {"end": PRIOR_END, "accn": FILING, "val": before}]}}
        (run / "companyfacts.json").write_text(json.dumps({"facts": {"us-gaap": observations}}), encoding="utf-8")
        sources = types.SimpleNamespace(verify=lambda: None, data={"responses": {"https://data.sec.gov/api/xbrl/companyfacts/CIK0000000001.json": {"path": "companyfacts.json"}}})
        self.assertEqual(Hook(run, sources).check("final report", [run / rows.NAME])["status"], "PASS")
        edited = rows.saved(run)
        edited["lines"]["revenue"]["quote"] = "Total revenues\n$\n9,999\n$\n8,143"
        (run / rows.NAME).write_text(json.dumps(edited), encoding="utf-8")
        with self.assertRaisesRegex(HookFailure, "Saved core claim lines differ"):
            Hook(run, sources).check("final report", [run / rows.NAME])


class TheCoreTable(unittest.TestCase):
    """core_claims_table: unchanged without lines; with them, each source carries the filing's line."""

    def test_without_lines_the_table_is_what_it_was_whatever_the_run_saved(self) -> None:
        run = run_folder()
        before = core_claims_table(run)
        rows.save(run)
        self.assertEqual(core_claims_table(run), before)
        for absent in ("filing line", "release line", ': "', "quote:"):
            self.assertNotIn(absent, before)
        self.assertIn("| 9 | Latest quarter's revenue | 2,430 (USD millions), as the release table prints it | earnings_release_Ex99-1.txt:L41-L42 |", before)

    def test_with_lines_each_annual_fact_carries_its_printed_row(self) -> None:
        run = run_folder()
        table = core_claims_table(run, rows.find(run))
        for row in (f'| 1 | Total revenue, fiscal year ended {END} | $9.216 billion | XBRL tag Revenues, period end {END}, filing {FILING}; filing line 10-K.txt:L6-L10: "Total revenues $ 9,216 $ 8,143" |',
                    f'| 3 | Operating income | $1.358 billion | XBRL tag OperatingIncomeLoss, period end {END}, filing {FILING}; filing line 10-K.txt:L11-L13: "Income from operations 1,358 1,104" |',
                    f'| 4 | Net income attributable to the company | $1.012 billion | XBRL tag NetIncomeLoss, period end {END}, filing {FILING}; filing line 10-K.txt:L14-L18: "Net income $ 1,012 $ 873" |',
                    f'| 5 | Diluted EPS, GAAP | $3.46 | XBRL tag EarningsPerShareDiluted, period end {END}, filing {FILING}; filing line 10-K.txt:L19-L23: "Diluted net income per share $ 3.46 $ 2.95" |'):
            self.assertIn(row, table.splitlines())

    def test_with_lines_each_computed_claim_carries_the_rows_of_its_inputs(self) -> None:
        run = run_folder()
        table = core_claims_table(run, rows.find(run))
        revenue, income = '10-K.txt:L6-L10: "Total revenues $ 9,216 $ 8,143"', '10-K.txt:L11-L13: "Income from operations 1,358 1,104"'
        net, equity = '10-K.txt:L14-L18: "Net income $ 1,012 $ 873"', '10-K.txt:L30-L32: "Total stockholders\' equity 6,231 5,874"'
        debt = '10-K.txt:L24-L26: "Long-term debt, less current portion 2,750 2,600"'
        cash, spending = '10-K.txt:L33-L37: "Net cash provided by operating activities $ 1,640 $ 1,402"', '10-K.txt:L38-L44: "Purchases of property and equipment ( 318 ) ( 267 )"'
        for row in (f"| 2 | Revenue growth versus the prior year | 13.18% | computed in code: (9216000000 - 8143000000) / 8143000000; filing line {revenue} |",
                    f"| 3 | Operating margin (operating income / total revenue) | 14.74% | computed in code: 1358000000 / 9216000000; filing lines {income}; {revenue} |",
                    f"| 6 | Return on average equity | 16.72% | computed in code: 1012000000 / ((6231000000 + 5874000000) / 2); filing lines {net}; {equity} |",
                    # The current portion's two figures are round, so its row is not quoted; the other two inputs' rows are.
                    f"| 7 | Debt to equity (long-term debt with its current portion) | 0.522 | computed in code: (2750000000 + 500000000) / 6231000000; filing lines {debt}; {equity} |",
                    f"| 8 | Free cash flow (cash from operations - additions to property and equipment) | $1.322 billion | computed in code: 1640000000 - 318000000; filing lines {cash}; {spending} |"):
            self.assertIn(row, table.splitlines())

    def test_with_lines_the_release_claims_carry_the_quoted_line_itself(self) -> None:
        run = run_folder()
        table = core_claims_table(run, rows.find(run))
        for row in ('| 9 | Latest quarter\'s revenue | 2,430 (USD millions), as the release table prints it | earnings_release_Ex99-1.txt:L41-L42: "Total revenues 2,430" |',
                    '| 10 | Quarter growth versus the same quarter last year | 12.50% | computed in code: (2430.0 - 2160.0) / 2160.0 * 100; release line earnings_release_Ex99-1.txt:L41-L43: "Total revenues 2,430 2,160" |',
                    '| 11 | Latest quarter\'s diluted EPS, GAAP | $0.91 | earnings_release_Ex99-1.txt:L60-L62: "Diluted net income per share $ 0.91" |'):
            self.assertIn(row, table.splitlines())

    def test_a_fact_whose_row_was_not_found_keeps_its_claim_and_its_source(self) -> None:
        run = run_folder(text=["A 10-K that prints no table."])
        found = rows.find(run)
        self.assertEqual(found["lines"], {})
        table, plain = core_claims_table(run, found), core_claims_table(run)
        # The annual rows are the plain table's own: every claim is stated, with the value and the source it had.
        self.assertEqual(table.splitlines()[:13], plain.splitlines()[:13])
        self.assertNotIn("filing line", table)
        self.assertIn(': "Total revenues 2,430"', table)   # the release lines do not depend on the 10-K

    def test_every_value_is_the_same_with_and_without_lines(self) -> None:
        run = run_folder()
        values = lambda table: [line.split(" | ")[:3] for line in table.splitlines() if line.startswith("| ")]
        self.assertEqual(values(core_claims_table(run, rows.find(run))), values(core_claims_table(run)))

    def test_a_release_source_without_a_quote_is_printed_as_it_is(self) -> None:
        self.assertEqual(rows.release_line("earnings_release_Ex99-1.txt:L41-L42"), "earnings_release_Ex99-1.txt:L41-L42")
        self.assertEqual(rows.release_line(None), "")
        self.assertEqual(rows.release_line('a.txt:L1-L2; quote: "Net sales\\n$\\n22,756"'), 'a.txt:L1-L2: "Net sales $ 22,756"')
        # A release may set a cell that holds only a zero-width space; the saved quote has it, the printed line does not.
        unseen = json.dumps("Net sales\n" + chr(0x200B) + "\n$\n22,756")
        self.assertEqual(rows.release_line("a.txt:L1-L4; quote: " + unseen), 'a.txt:L1-L4: "Net sales $ 22,756"')
        self.assertEqual(rows.release_line("a.txt:L1-L4; quote: " + json.dumps("Net sales\n" + chr(0x200B) + "\n$\n22,756", ensure_ascii=False)),
                         'a.txt:L1-L4: "Net sales $ 22,756"')


class TheFinalReport(unittest.TestCase):
    """Hook.compose: the final report's core table carries the lines; the team's report does not."""

    def composed(self, with_lines: bool) -> tuple[Path, str, str]:
        run = run_folder()
        table = core_claims_table(run)
        verified = "\n".join(["Filings read: 10-K " + FILING, "", "| Claim | Mark |", "|---|---|", "", "## Overview", "Example Holdings makes made-up goods.",
                              "", table, "", "## Investment Recommendation", "Hold."]) + "\n"
        (run / "verified_report.md").write_text(verified, encoding="utf-8")
        (run / "worksheet.md").write_text("View on the release: not computed\n", encoding="utf-8")
        if with_lines:
            rows.save(run)
        return run, verified, Hook(run, None).compose(run / "verified_report.md", run / "worksheet.md")

    def test_a_run_that_saved_no_lines_is_composed_as_it_was(self) -> None:
        run, verified, final = self.composed(with_lines=False)
        self.assertEqual(final, verified.rstrip() + "\n\n## Worksheet view and evidence\n\nView on the release: not computed\n")
        self.assertIn(core_claims_table(run), final)

    def test_a_run_that_saved_lines_prints_them_in_the_final_reports_table_only(self) -> None:
        run, verified, final = self.composed(with_lines=True)
        plain, lined = core_claims_table(run), core_claims_table(run, rows.saved(run))
        self.assertNotEqual(plain, lined)
        # The final report is the verified report with that one table replaced, then the worksheet.
        self.assertEqual(final, verified.rstrip().replace(plain, lined) + "\n\n## Worksheet view and evidence\n\nView on the release: not computed\n")
        self.assertIn('filing line 10-K.txt:L6-L10: "Total revenues $ 9,216 $ 8,143"', final)
        self.assertEqual(final.count("### The 11 core claims, read and computed in code"), 1)
        # The team's report, which the Verifier read, is the file it was.
        self.assertEqual((run / "verified_report.md").read_text(encoding="utf-8"), verified)
        self.assertNotIn("filing line", verified)

    def test_a_verified_report_without_the_table_is_composed_without_it(self) -> None:
        run = run_folder()
        rows.save(run)
        (run / "verified_report.md").write_text("Filings read: 10-K " + FILING + "\n\n## Overview\nNo table here.\n", encoding="utf-8")
        (run / "worksheet.md").write_text("View on the release: not computed\n", encoding="utf-8")
        final = Hook(run, None).compose(run / "verified_report.md", run / "worksheet.md")
        self.assertNotIn("filing line", final)
        self.assertIn("No table here.", final)


if __name__ == "__main__":
    unittest.main()
