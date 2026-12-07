"""The unit printed beside claim 9 is the one the release states (audit finding L3-03, with L2-18, L7-08 and R1-M3).

Until 2026-11-30 the desk knew only "in millions" (or thousands, billions) in the table's rows down to its period row
or in the lines just above it, and called the figure "USD as shown" otherwise. On saved releases of 2026 the unit was
printed without "in" ("(millions, except per share amounts)", "($000, except ...)"), in a row of its own under the
period row, in a small table of its own above the statement, or in the sentence that introduces the table; claim 9
then read "27,067 (USD as shown)" for a figure in millions. A unit word counts only inside such a phrase, and a row's
own unit below the first row of figures is still that row's. Every company, table and amount here is made up.
"""
import contextlib
import io
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest

from desk_role_contracts import core_claims_table
from equity_research_desk import Desk, Filing


def t(rows):
    return "<table>" + "".join("<tr>" + "".join(f"<td>{cell}</td>" for cell in row) + "</tr>" for row in rows) + "</table>"


def p(*lines):
    return "".join(f"<p>{line}</p>" for line in lines)


THREE = [["", "Three Months Ended"], ["", "October 31, 2026", "November 1, 2025"]]
BODY = [["Net sales", "$", "1,000", "$", "900"], ["Diluted earnings per share", "$", "0.98", "$", "0.75"]]
NAME = p("MADE UP CORP", "CONSOLIDATED STATEMENTS OF EARNINGS (unaudited)")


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


def unit(body):
    q = quarter(body).quarter_results
    assert q["total_revenue"] == 1000.0, q["results"]   # the made-up statement was read
    return q["revenue_unit"]


class AUnitWithoutIn(unittest.TestCase):
    def test_the_forms_filers_print(self):
        for line, expected in (("(millions, except per share amounts)", "USD millions"), ("($ millions, except per share data)", "USD millions"),
                               ("(US$ thousands)", "USD thousands"), ("$ Millions, except per share amounts", "USD millions"),
                               ("($000, except stores and per share data)", "USD thousands"), ("(Dollars in thousands)", "USD thousands"),
                               ("(millions of dollars, except per share amounts)", "USD millions")):
            with self.subTest(line=line):
                self.assertEqual(unit(NAME + p(line) + t(THREE + BODY)), expected)

    def test_in_the_first_cell_of_the_period_row(self):
        rows = [["", "Three Months Ended"], ["(millions, except per share data) (unaudited)", "October 31, 2026", "November 1, 2025"]] + BODY
        self.assertEqual(unit(NAME + t(rows)), "USD millions")


class AUnitRowUnderThePeriodRow(unittest.TestCase):
    def test_a_row_of_its_own_before_the_first_figures(self):
        rows = THREE + [["(in millions, except per share amounts and percentages; unaudited)"]] + BODY
        self.assertEqual(unit(NAME + t(rows)), "USD millions")

    def test_a_rows_own_unit_after_the_first_figures_is_still_not_the_tables(self):
        rows = THREE + BODY + [["Weighted average diluted shares (in thousands)", "204,000", "200,000"]]
        self.assertEqual(unit(NAME + t(rows)), "USD as shown")


class ATitleTableAboveTheStatement(unittest.TestCase):
    def test_a_small_table_that_holds_the_title_and_the_unit(self):
        title = t([["MADE UP CORP"], ["CONSOLIDATED STATEMENTS OF EARNINGS (UNAUDITED)"], [""], ["(dollars in thousands, except per share data)"]])
        self.assertEqual(unit(p("Contact: Pat Example") + title + t(THREE + BODY)), "USD thousands")

    def test_a_table_of_figures_above_still_lends_no_unit(self):
        other = t([["(in thousands)"], ["Store count", "1,749"]])
        self.assertEqual(unit(other + t(THREE + BODY)), "USD as shown")

    def test_a_non_gaap_title_in_such_a_table_still_names_its_statement(self):
        title = t([["MADE UP CORP"], ["Reconciliation of GAAP to Non-GAAP Results"], ["(in millions)"]])
        gaap = NAME + p("(In millions, except per share data)") + t(THREE + BODY)
        adjusted = t(THREE + [["Net sales", "$", "1,100", "$", "950"], ["Diluted earnings per share", "$", "1.31", "$", "1.05"]])
        self.assertEqual(quarter(title + adjusted + gaap).quarter_results["total_revenue"], 1000.0)


class TheSentenceThatIntroducesTheTable(unittest.TestCase):
    def test_the_following_table_in_millions(self):
        lead = p("The following table summarizes our results for the quarters ended October 31, 2026 and November 1, 2025 "
                 "(in millions, except for per share information and percentages).")
        self.assertEqual(unit(p("Financial Highlights") + lead + t(THREE + BODY)), "USD millions")

    def test_a_sentence_that_states_no_unit_or_speaks_of_thousands_of_stores(self):
        for line in ("Thousands of new customers visited our stores this quarter.", "Results for the quarter follow."):
            with self.subTest(line=line):
                self.assertEqual(unit(p(line) + t(THREE + BODY)), "USD as shown")


class TheClaimsTablePrintsTheUnit(unittest.TestCase):
    def test_claim_9_carries_the_statements_unit(self):
        desk = quarter(NAME + p("(millions, except per share amounts)") + t(THREE + BODY))
        run = Path(tempfile.mkdtemp())
        (run / "facts.json").write_text(json.dumps({"facts": {}}), encoding="utf-8")
        (run / "calculated_facts.json").write_text(json.dumps({"metrics": desk.computed_metrics, "quarter_results": desk.quarter_results}), encoding="utf-8")
        self.assertIn("| 1,000 (USD millions), as the release table prints it |", core_claims_table(run))


if __name__ == "__main__":
    unittest.main()
