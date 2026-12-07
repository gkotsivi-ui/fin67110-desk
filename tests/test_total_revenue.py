"""Total revenue is the filer's total, and not a part of it filed under the tag the desk reads first.

The desk reads the first revenue tag of its list that states the newest year, and `Revenues` is first. On
2026-12-06 a sweep of saved filings met a 10-K that files `Revenues` for one segment and its net revenues as
revenue from contracts with customers: the desk stated the segment's figure as total revenue, and computed growth
and operating margin from it. The filer's own arithmetic settles which is the total: gross profit plus cost of
revenue, from the same 10-K and the same year, is the revenue the gross profit is computed from, and a total is
never smaller than that. When the sum is larger than what the first tag states, and another revenue tag states
exactly the sum, the other tag is read. In every other case the first tag stands. The company, its filings and
every amount here are made up.
Run from the repository folder: python -m unittest discover -s tests
"""
import contextlib
import io
import unittest
from pathlib import Path
import tempfile

from desk_hook import in_evidence
from equity_research_desk import Desk, Filing

THIS_10K, LAST_10K, AMENDMENT = "0000000001-26-000010", "0000000001-25-000009", "0000000001-26-000044"
END, PRIOR_END = "2026-06-30", "2025-06-30"
CONTRACT, WITH_TAX = "RevenueFromContractWithCustomerExcludingAssessedTax", "RevenueFromContractWithCustomerIncludingAssessedTax"
MILLION = 1_000_000


def year(value, end=END, accn=THIS_10K):
    """One full fiscal year's amount, as SEC's company facts state it."""
    return {"val": value * MILLION, "end": end, "start": f"{int(end[:4]) - 1}-07-01", "accn": accn, "fy": int(end[:4]), "fp": "FY",
            "form": "10-K", "filed": "2025-08-15" if accn == LAST_10K else "2026-08-15"}


def company(**tags):
    """Company facts in which each tag states this year and, unless None, last year in the same 10-K: tag=(now, before)."""
    gaap = {}
    for tag, (now, before) in tags.items():
        gaap[tag] = {"units": {"USD": [year(now)] + ([year(before, PRIOR_END)] if before is not None else [])}}
    return {"facts": {"us-gaap": gaap}}


def revenue(payload):
    facts, end, _ = Desk.__new__(Desk).compile_facts(payload, END)
    assert end == END
    return facts["revenue"]


def stated(fact):
    return fact["tag"], fact["value"] / MILLION, None if fact["prior_value"] is None else fact["prior_value"] / MILLION


# A filer that files `Revenues` for one segment (6,200) and its net revenues (6,900) as revenue from contracts.
A_PART_UNDER_REVENUES = dict(Revenues=(6_200, 5_900), **{CONTRACT: (6_900, 6_500)}, GrossProfit=(4_800, 4_600), CostOfRevenue=(2_100, 1_900),
                             OperatingIncomeLoss=(1_700, 1_500))


class TheTotalIsProvenByTheFilersOwnGrossProfit(unittest.TestCase):
    def test_a_part_filed_under_the_first_tag_is_passed_over_for_the_total(self):
        fact = revenue(company(**A_PART_UNDER_REVENUES))
        self.assertEqual(stated(fact), (CONTRACT, 6_900, 6_500))            # 4,800 + 2,100 = 6,900, which the other tag states
        self.assertEqual((fact["period_end"], fact["filing"], fact["prior_period_end"], fact["prior_filing"]), (END, THIS_10K, PRIOR_END, THIS_10K))

    def test_either_cost_of_revenue_tag_proves_it(self):
        tags = {**A_PART_UNDER_REVENUES, "CostOfGoodsAndServicesSold": A_PART_UNDER_REVENUES["CostOfRevenue"]}
        del tags["CostOfRevenue"]
        self.assertEqual(stated(revenue(company(**tags))), (CONTRACT, 6_900, 6_500))

    def test_a_cost_tag_that_states_a_part_of_the_cost_proves_nothing_and_does_not_hide_the_whole(self):
        # One cost tag states the whole cost of revenue, the other the cost of one line: 4,800 + 300 is no revenue.
        tags = {**A_PART_UNDER_REVENUES, "CostOfGoodsAndServicesSold": (300, 280)}
        self.assertEqual(stated(revenue(company(**tags))), (CONTRACT, 6_900, 6_500))
        tags["CostOfRevenue"] = (300, 280)
        tags["CostOfGoodsAndServicesSold"] = (310, 290)
        self.assertEqual(stated(revenue(company(**tags))), ("Revenues", 6_200, 5_900))

    def test_the_prior_year_is_the_proven_tags_own_comparative(self):
        tags = {**A_PART_UNDER_REVENUES, CONTRACT: (6_900, None)}
        self.assertEqual(stated(revenue(company(**tags))), (CONTRACT, 6_900, None))   # no comparative: no prior year, no growth

    def test_growth_and_margin_are_computed_from_the_total(self):
        d = Desk.__new__(Desk)
        d.ticker, d.company, d.cik, d.price, d.price_source, d.market_evidence = "ZZZZ", "A made-up company", "1", None, "not available", {}
        d.filings = {"10-K": Filing("10-K", THIS_10K, "2026-08-15", "k.htm", report_date=END)}
        d.facts, d.computed_metrics, d.quarter_results, d.submissions, d.annual_problem = {}, {}, {}, {"sicDescription": ""}, ""
        with contextlib.redirect_stdout(io.StringIO()):
            d.print_facts(company(**A_PART_UNDER_REVENUES), "ZZZZ")
            d.output_dir = Path(tempfile.mkdtemp())
            d.step5()
        self.assertAlmostEqual(d.computed_metrics["revenue_growth"]["value"], (6_900 - 6_500) / 6_500 * 100)
        self.assertAlmostEqual(d.computed_metrics["operating_margin"]["value"], 1_700 / 6_900 * 100)

    def test_the_hook_finds_the_fact_in_secs_saved_company_facts(self):
        payload = company(**A_PART_UNDER_REVENUES)
        fact = revenue(payload)
        self.assertTrue(in_evidence([payload], fact["tag"], fact["period_end"], fact["filing"], fact["value"]))
        self.assertTrue(in_evidence([payload], fact["tag"], fact["prior_period_end"], fact["prior_filing"], fact["prior_value"]))


class InEveryOtherCaseTheFirstTagStands(unittest.TestCase):
    def assert_first_tag(self, expected=("Revenues", 6_200, 5_900), **tags):
        self.assertEqual(stated(revenue(company(**tags))), expected)

    def test_a_filer_whose_first_tag_is_its_total(self):
        # Total revenues 6,900 with 6,700 of it from contracts: gross profit plus cost is the total itself.
        self.assert_first_tag(("Revenues", 6_900, 6_500), Revenues=(6_900, 6_500), **{CONTRACT: (6_700, 6_300)},
                              GrossProfit=(4_800, 4_600), CostOfRevenue=(2_100, 1_900))

    def test_no_gross_profit_or_no_cost_of_revenue_is_no_proof(self):
        # A total can be smaller than its contract revenue (a loss on hedges counted in revenue), so a larger tag alone
        # proves nothing. A check whose own inputs are missing is skipped.
        part = {key: value for key, value in A_PART_UNDER_REVENUES.items()}
        for missing in ("GrossProfit", "CostOfRevenue"):
            with self.subTest(missing=missing):
                self.assert_first_tag(**{key: value for key, value in part.items() if key != missing})

    def test_a_sum_that_is_not_larger_than_the_first_tag_changes_nothing(self):
        # A retailer's total revenue holds other revenue, and its gross margin is computed from net sales: the sum is
        # the net sales, which the contracts tag states, and the total is still the total.
        self.assert_first_tag(("Revenues", 22_600, 23_000), Revenues=(22_600, 23_000), **{CONTRACT: (21_700, 22_200)},
                              GrossProfit=(8_200, 8_400), CostOfRevenue=(13_500, 13_800))

    def test_a_sum_that_no_revenue_tag_states_changes_nothing(self):
        self.assert_first_tag(**{**A_PART_UNDER_REVENUES, CONTRACT: (6_850, 6_500)})
        self.assert_first_tag(**{key: value for key, value in A_PART_UNDER_REVENUES.items() if key != CONTRACT})

    def test_the_sum_and_the_other_tag_must_be_this_filings_and_this_years(self):
        whole = company(**A_PART_UNDER_REVENUES)
        gaap = whole["facts"]["us-gaap"]
        for tag in ("GrossProfit", "CostOfRevenue", CONTRACT):
            with self.subTest(another_filing=tag):
                payload = company(**A_PART_UNDER_REVENUES)
                for item in payload["facts"]["us-gaap"][tag]["units"]["USD"]:
                    item["accn"] = AMENDMENT if tag != CONTRACT else LAST_10K
                    if tag == CONTRACT:
                        item["filed"] = "2025-08-15"
                self.assertEqual(stated(revenue(payload))[:2], ("Revenues", 6_200))
        with self.subTest("the other tag states the sum for last year only"):
            gaap[CONTRACT]["units"]["USD"] = [year(6_900, PRIOR_END)]
            self.assertEqual(stated(revenue(whole)), ("Revenues", 6_200, 5_900))

    def test_a_figure_that_includes_taxes_collected_is_not_taken_for_being_larger(self):
        # Sales with excise taxes 5,080, net sales 3,930; gross profit is computed from the net sales.
        self.assert_first_tag((CONTRACT, 3_930, 3_975), **{CONTRACT: (3_930, 3_975), WITH_TAX: (5_080, 5_330)},
                              GrossProfit=(2_380, 2_340), CostOfGoodsAndServicesSold=(1_550, 1_635))

    def test_two_values_of_gross_profit_for_the_year_are_no_proof(self):
        payload = company(**A_PART_UNDER_REVENUES)
        payload["facts"]["us-gaap"]["GrossProfit"]["units"]["USD"].append(year(4_750))
        self.assertEqual(stated(revenue(payload)), ("Revenues", 6_200, 5_900))

    def test_amounts_that_are_not_numbers_stop_nothing(self):
        payload = company(**A_PART_UNDER_REVENUES)
        payload["facts"]["us-gaap"]["GrossProfit"]["units"]["USD"][0]["val"] = "4,800"
        self.assertEqual(stated(revenue(payload)), ("Revenues", 6_200, 5_900))
        payload = company(**A_PART_UNDER_REVENUES)
        payload["facts"]["us-gaap"]["CostOfRevenue"]["units"]["USD"][0]["val"] = None
        self.assertEqual(stated(revenue(payload)), ("Revenues", 6_200, 5_900))


if __name__ == "__main__":
    unittest.main()
