"""The group desk's calculations (equity_research_desk.Desk.compile_facts and step5) on made-up company facts.

No network and no model: company facts are a made-up payload, the close is a stand-in.

On 2026-11-22 the audit changed each formula on purpose (operating margin to net income over revenue, average
equity to year-end equity, free cash flow to a sum, and more) and the 202 tests of the time still passed: the
tests of the formulas were tests of the base desk (lab02_desk.py), and no test ran the group desk's step 5. Each
test here fails on its own changed formula. As in a real 10-K, last year's amount stands twice in the facts: in
this year's filing, as its comparative column, and in last year's own filing.
"""
from __future__ import annotations

import contextlib
import io
import json
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

import desk_hook
import equity_research_desk
from desk_hook import HookFailure
from equity_research_desk import Desk

END, PRIOR_END, START, PRIOR_START = "2026-01-31", "2025-01-31", "2025-02-01", "2024-02-01"
ACCN, PRIOR_ACCN = "0000000000-26-000001", "0000000000-25-000001"


def row(value, end=END, start=None, fy=2025, accn=ACCN, form="10-K", filed="2026-03-20"):
    out = {"val": value, "end": end, "accn": accn, "fy": fy, "fp": "FY", "form": form, "filed": filed}
    if start:
        out["start"] = start
    return out


def year(current, prior, unit="USD"):
    return {"units": {unit: [row(current, start=START), row(prior, PRIOR_END, PRIOR_START),
                             row(prior, PRIOR_END, PRIOR_START, 2024, PRIOR_ACCN, filed="2025-03-20")]}}


def instant(current, prior):
    return {"units": {"USD": [row(current), row(prior, PRIOR_END), row(prior, PRIOR_END, None, 2024, PRIOR_ACCN, filed="2025-03-20")]}}


def company(**changes):
    """A made-up filer. A change of None removes the tag."""
    gaap = {
        "Revenues": year(1000, 800),
        "RevenueFromContractWithCustomerExcludingAssessedTax": year(950, 700),   # one part of revenue, never the total
        "OperatingIncomeLoss": year(150, 100),
        "ProfitLoss": year(100, 70),                                             # consolidated, with the minority's share
        "NetIncomeLoss": year(90, 60),                                           # the parent's
        "EarningsPerShareDiluted": year(4.0, 3.0, "USD/shares"),
        "EarningsPerShareBasic": year(5.0, 3.5, "USD/shares"),
        "StockholdersEquity": instant(500, 400),
        "LongTermDebtNoncurrent": instant(200, 180),
        "LongTermDebtCurrent": instant(50, 20),
        "NetCashProvidedByUsedInOperatingActivities": year(120, 110),
        "PaymentsToAcquirePropertyPlantAndEquipment": year(30, 25),
    }
    # The fourth quarter alone, in the same 10-K with the same period end: never an annual amount.
    gaap["Revenues"]["units"]["USD"].insert(0, row(300, start="2025-11-01"))
    for tag, value in changes.items():
        if value is None:
            gaap.pop(tag, None)
        else:
            gaap[tag] = value
    return {"facts": {"us-gaap": gaap}}


def step5(payload, price=50.0):
    """What step 5 saves for this payload: each metric with its formula, value and any note."""
    desk = Desk.__new__(Desk)
    desk.ticker, desk.company, desk.cik = "EXMP", "Example Co", "0000000000"
    desk.facts, desk.report_period, _ = desk.compile_facts(payload)
    desk.filings = {"10-K": object()}
    desk.market_evidence = {"effective_filed_eastern": "2026-03-20T16:05:00-04:00"}
    close = {"close": price, "source": "made-up close", "close_time": "2026-03-20T16:00:00-04:00"}
    with tempfile.TemporaryDirectory() as folder, \
            mock.patch.object(equity_research_desk, "last_close_before", return_value=close), \
            contextlib.redirect_stdout(io.StringIO()):
        desk.output_dir = Path(folder)
        desk.step5()
    return desk.computed_metrics


def metrics(payload, price=50.0):
    return {name: item["value"] for name, item in step5(payload, price).items()}


class GroupDeskFormulas(unittest.TestCase):
    def test_revenue_growth_is_over_last_years_revenue(self):
        self.assertAlmostEqual(metrics(company())["revenue_growth"], 25.0)           # (1000 - 800) / 800

    def test_operating_margin_is_operating_income_over_revenue(self):
        self.assertAlmostEqual(metrics(company())["operating_margin"], 15.0)         # 150 / 1000

    def test_return_on_equity_uses_the_parents_income_and_average_equity(self):
        self.assertAlmostEqual(metrics(company())["return_on_average_equity"], 20.0)  # 90 / ((500 + 400) / 2)

    def test_debt_to_equity_adds_the_current_portion_and_uses_year_end_equity(self):
        self.assertAlmostEqual(metrics(company())["debt_to_equity"], 0.5)            # (200 + 50) / 500

    def test_free_cash_flow_subtracts_capital_spending(self):
        self.assertAlmostEqual(metrics(company())["free_cash_flow"], 90)             # 120 - 30

    def test_free_cash_flow_is_left_out_when_only_combined_purchases_are_filed(self):
        # The course subtracts additions to property and equipment alone. A filer that tags only its purchases of
        # productive assets (property and equipment with intangibles) gives no such amount, so the claim is omitted
        # and says why. The Week 5 audit marked such a free cash flow unsupported (audits.md, claim 8).
        for combined in ("PaymentsToAcquireProductiveAssets", "PaymentsForProceedsFromProductiveAssets"):
            saved = step5(company(PaymentsToAcquirePropertyPlantAndEquipment=None, **{combined: year(30, 25)}))
            self.assertIsNone(saved["free_cash_flow"]["value"], combined)
            note = saved["free_cash_flow"]["note"]
            self.assertIn("property and equipment alone", note)
            self.assertNotRegex(note, r"\d")

    def test_the_property_and_equipment_tag_wins_over_combined_purchases(self):
        saved = step5(company(PaymentsToAcquireProductiveAssets=year(40, 35)))
        self.assertAlmostEqual(saved["free_cash_flow"]["value"], 90)                  # 120 - 30, not 120 - 40
        self.assertNotIn("note", saved["free_cash_flow"])

    def test_price_to_earnings_uses_diluted_earnings_per_share(self):
        self.assertAlmostEqual(metrics(company())["pe"], 12.5)                       # 50 / 4.0

    def test_noncurrent_debt_alone_gives_no_ratio(self):
        self.assertIsNone(metrics(company(LongTermDebtCurrent=None))["debt_to_equity"])

    def test_a_ratio_over_negative_equity_keeps_its_figure_and_says_what_its_sign_means(self):
        # Rubrik's 10-K for fiscal 2026: a loss over a stockholders' deficit gave +65.00%, which reads as a return.
        saved = step5(company(NetIncomeLoss=year(-90, -60), StockholdersEquity=instant(-500, -400)))
        roe, debt = saved["return_on_average_equity"], saved["debt_to_equity"]
        self.assertAlmostEqual(roe["value"], 20.0)                                   # -90 / ((-500 + -400) / 2)
        self.assertAlmostEqual(debt["value"], -0.5)                                  # (200 + 50) / -500
        self.assertEqual((roe["note"], debt["note"]), (equity_research_desk.NEGATIVE_EQUITY_ROE, equity_research_desk.NEGATIVE_EQUITY_DEBT))
        self.assertIn("a loss gives a positive figure", roe["note"])
        # Positive equity: no note. Equity that turns negative only at year end: the average decides for the return.
        self.assertFalse({"note"} & (set(step5(company())["return_on_average_equity"]) | set(step5(company())["debt_to_equity"])))
        mixed = step5(company(StockholdersEquity=instant(-100, 400)))
        self.assertNotIn("note", mixed["return_on_average_equity"])                  # average 150
        self.assertEqual(mixed["debt_to_equity"]["note"], equity_research_desk.NEGATIVE_EQUITY_DEBT)

    def test_a_debt_total_filed_as_zero_gives_a_ratio_of_zero(self):
        # American Eagle's 10-K for fiscal 2025 files LongTermDebt as zero and no line of debt (2026-11-30).
        computed = metrics(company(LongTermDebtNoncurrent=None, LongTermDebtCurrent=None, LongTermDebt=instant(0, 0)))
        self.assertEqual((computed["debt_to_equity"], computed["long_term_debt_with_current_portion"]), (0, 0))

    def test_a_pair_from_two_filings_gives_no_ratio(self):
        other = {"units": {"USD": [row(50, accn="0000000000-26-000009")]}}
        self.assertIsNone(metrics(company(LongTermDebtCurrent=other))["debt_to_equity"])

    def test_a_fact_missing_this_year_is_not_replaced_by_last_years(self):
        only_prior = {"units": {"USD": [row(110, PRIOR_END, PRIOR_START, 2024, PRIOR_ACCN, filed="2025-03-20")]}}
        self.assertIsNone(metrics(company(NetCashProvidedByUsedInOperatingActivities=only_prior))["free_cash_flow"])

    def test_a_quarterly_report_never_supplies_an_annual_fact(self):
        quarterly = {"units": {"USD": [row(999, form="10-Q"), row(400, PRIOR_END, None, 2024, PRIOR_ACCN, filed="2025-03-20")]}}
        self.assertIsNone(metrics(company(StockholdersEquity=quarterly))["debt_to_equity"])

    def test_the_parents_income_is_consolidated_less_the_minoritys_share(self):
        nci = year(10, 10)
        facts, _, _ = Desk.__new__(Desk).compile_facts(company(NetIncomeLoss=None, NetIncomeLossAttributableToNonredeemableNoncontrollingInterest=nci))
        self.assertEqual(facts["net_income_attributable_to_parent"]["value"], 90)   # 100 - 10

    def test_the_minoritys_share_under_its_plain_tag_is_read(self):
        # Bloom Energy's 10-K for 2025 files no parent figure and the minority's share only under the plain tag. Until
        # 2026-11-30 the desk did not read that tag and took the consolidated loss for the parent's (a practice run on BE).
        payload = bloom_like()
        facts, _, _ = Desk.__new__(Desk).compile_facts(payload)
        parent = facts["net_income_attributable_to_parent"]
        self.assertEqual((parent["value"], parent["prior_value"]), (90, 60))   # 100 - 10 and 70 - 10
        self.assertEqual([(x["tag"], x["sign"], x["value"]) for x in parent["inputs"]],
                         [("ProfitLoss", 1, 100), ("NetIncomeLossAttributableToNoncontrollingInterest", -1, 10)])
        self.assertAlmostEqual(metrics(payload)["return_on_average_equity"], 20.0)  # 90 / ((500 + 400) / 2)


def bloom_like():
    """A filer like Bloom Energy in 2025: consolidated net income and the minority's share, no parent figure."""
    return company(NetIncomeLoss=None, NetIncomeLossAttributableToNoncontrollingInterest=year(10, 10))


class ParentIncomeHookCheck(unittest.TestCase):
    """The hook's check of facts.json against SEC's saved company facts (desk_hook.check_facts), when the parent's net
    income is no filed fact of its own. Until 2026-11-30 such a figure stopped the run: the hook looked its descriptive
    tag ("computed from ..." or "... (no NCI income fact reported)") up as an XBRL tag."""

    def check(self, payload, change=None):
        facts, _, _ = Desk.__new__(Desk).compile_facts(payload)
        if change:
            change(facts["net_income_attributable_to_parent"])
        with tempfile.TemporaryDirectory() as folder:
            run = Path(folder)
            (run / "sources/http").mkdir(parents=True)
            (run / "sources/http/facts.bin").write_text(json.dumps(payload), encoding="utf-8")
            (run / "facts.json").write_text(json.dumps({"facts": facts, "peers": {}}), encoding="utf-8")
            saved = {"https://data.sec.gov/api/xbrl/companyfacts/CIK0000000000.json": {"path": "sources/http/facts.bin"}}
            desk_hook.check_facts(run, types.SimpleNamespace(data={"responses": saved}))

    def refused(self, change, which="value"):
        with self.assertRaisesRegex(HookFailure, rf"net_income_attributable_to_parent\.{which} does not match"):
            self.check(bloom_like(), change)

    def test_consolidated_less_the_minoritys_share_passes(self):
        self.check(bloom_like())

    def test_consolidated_income_with_no_minority_share_filed_passes(self):
        self.check(company(NetIncomeLoss=None))   # tag "ProfitLoss (no NCI income fact reported)"

    def test_a_filed_parent_figure_is_checked_as_before(self):
        self.check(company())                     # NetIncomeLoss, no inputs

    def test_the_debt_proofs_of_2026_11_30_pass_too(self):
        # The debt facts these proofs save are filed facts as they stand, so the hook finds each one.
        for changes in ({"LongTermDebtNoncurrent": None, "LongTermDebtCurrent": None, "LongTermDebt": instant(0, 0)},
                        {"LongTermDebtNoncurrent": None, "LongTermDebtCurrent": None,
                         "ConvertibleDebtNoncurrent": instant(0, 0), "ConvertibleDebtCurrent": instant(350, 0)}):
            with self.subTest(changes=sorted(changes)):
                self.check(company(**changes))

    def test_a_value_that_is_not_the_sum_of_its_inputs_is_refused(self):
        self.refused(lambda p: p.update(value=91))

    def test_last_years_value_is_checked_too(self):
        self.refused(lambda p: p.update(prior_value=61), "prior_value")

    def test_an_input_sec_does_not_hold_is_refused(self):
        def change(p):                            # a sum that adds up, of a share SEC does not hold
            p["inputs"][1]["value"], p["value"] = 11, 89
        self.refused(change)

    def test_an_input_of_another_year_is_refused(self):
        # Last year's share stands in this filing too, and the sum still adds up; it is not this year's.
        self.refused(lambda p: p["inputs"][1].update(period_end=PRIOR_END))

    def test_an_input_from_a_filing_the_fact_does_not_cite_is_refused(self):
        self.refused(lambda p: p.update(filing=PRIOR_ACCN))

    def test_a_sign_that_is_not_plus_or_minus_one_is_refused(self):
        # JSON's true is Python's True, which equals 1: the sum still adds up to 90, and only the sign's type refuses it.
        self.refused(lambda p: p["inputs"][0].update(sign=True))

    def test_a_descriptive_tag_with_no_inputs_is_refused_as_before(self):
        self.refused(lambda p: p.pop("inputs"))


if __name__ == "__main__":
    unittest.main()
