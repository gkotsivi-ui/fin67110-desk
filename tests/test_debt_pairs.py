"""Claim 7's debt: the balance sheet's two lines as one pair, never the total tag, never short-term borrowings.

The amounts are the ones Lowe's and Walmart filed in their latest 10-Ks (read from SEC company facts on
2026-11-20). docs/decision-log.md, entry 9, gives the rule; on 2026-11-20 the joined desk had lost it.
"""
import unittest

from equity_research_desk import DEBT_CURRENT_LINE, DEBT_TOTAL, Desk

END, PRIOR_END = "2026-01-30", "2025-01-31"
ACCN = "0000000000-26-000001"


def fact(value, end=END, accn=ACCN, start=None, fy=2025):
    row = {"val": value, "end": end, "accn": accn, "fy": fy, "fp": "FY", "form": "10-K", "filed": "2026-03-20"}
    if start:
        row["start"] = start
    return row


def company(**tags):
    """A company-facts payload with annual revenue, equity, and the given instant facts (tag=(current, prior))."""
    gaap = {"Revenues": {"units": {"USD": [fact(86e9, start="2025-02-01"), fact(83e9, PRIOR_END, start="2024-02-03", fy=2024)]}},
            "StockholdersEquity": {"units": {"USD": [fact(-9.917e9), fact(-14.231e9, PRIOR_END, fy=2024)]}}}
    for tag, (current, prior) in tags.items():
        rows = [fact(current)] + ([fact(prior, PRIOR_END, fy=2024)] if prior is not None else [])
        gaap[tag] = {"units": {"USD": rows}}
    return {"facts": {"us-gaap": gaap}}


def debt(payload):
    facts, _, _ = Desk.__new__(Desk).compile_facts(payload)
    return facts["long_term_debt"], facts["current_portion_of_long_term_debt"]


class DebtPairs(unittest.TestCase):
    def test_lowes_reads_its_balance_sheet_pair_not_the_total_tag(self):
        noncurrent, current = debt(company(LongTermDebt=(39_819e6, None),
                                           LongTermDebtAndCapitalLeaseObligations=(37_490e6, 32_901e6),
                                           LongTermDebtAndCapitalLeaseObligationsCurrent=(2_431e6, 2_586e6)))
        self.assertEqual((noncurrent["tag"], current["tag"]),
                         ("LongTermDebtAndCapitalLeaseObligations", "LongTermDebtAndCapitalLeaseObligationsCurrent"))
        self.assertEqual(noncurrent["value"] + current["value"], 39_921e6)
        self.assertEqual(noncurrent["debt_basis"], "pair")
        self.assertIn("excluding current maturities", noncurrent["label"])

    def test_walmart_reads_its_pair_and_never_adds_short_term_borrowings(self):
        noncurrent, current = debt(company(LongTermDebt=(38_166e6, 35_999e6), LongTermDebtNoncurrent=(34_624e6, 33_401e6),
                                           LongTermDebtCurrent=(3_542e6, 2_598e6), ShortTermBorrowings=(6_596e6, 3_068e6)))
        self.assertEqual((noncurrent["tag"], current["tag"]), ("LongTermDebtNoncurrent", "LongTermDebtCurrent"))
        self.assertEqual(noncurrent["value"] + current["value"], 38_166e6)

    def test_the_total_tag_shows_only_that_there_is_no_current_portion(self):
        noncurrent, current = debt(company(LongTermDebt=(5_000e6, None), LongTermDebtNoncurrent=(5_000e6, None)))
        self.assertEqual((noncurrent["debt_basis"], current["value"]), ("no current portion", None))
        self.assertIn(DEBT_TOTAL, noncurrent["note"])

    def test_a_total_tag_alone_establishes_nothing(self):
        noncurrent, current = debt(company(LongTermDebt=(39_819e6, None)))
        self.assertNotIn("debt_basis", noncurrent)
        self.assertIsNone(noncurrent["value"])

    def test_two_lines_from_different_pairs_are_not_a_pair(self):
        noncurrent, current = debt(company(LongTermDebtNoncurrent=(34_624e6, None),
                                           LongTermDebtAndCapitalLeaseObligationsCurrent=(2_431e6, None)))
        self.assertNotIn("debt_basis", noncurrent)

    def test_dells_debtcurrent_line_is_its_current_portion_because_it_adds_up_to_the_total(self):
        # Dell's 10-K for fiscal 2026 (SEC company facts, read 2026-11-22) files no LongTermDebtCurrent: its balance
        # sheet's current line is DebtCurrent, and LongTermDebt equals the two lines in both years. The 10-K says no
        # commercial paper was outstanding.
        noncurrent, current = debt(company(LongTermDebt=(31_503e6, 24_567e6), LongTermDebtNoncurrent=(23_513e6, 19_363e6),
                                           DebtCurrent=(7_990e6, 5_204e6)))
        self.assertEqual((noncurrent["tag"], current["tag"]), ("LongTermDebtNoncurrent", DEBT_CURRENT_LINE))
        self.assertEqual((noncurrent["debt_basis"], noncurrent["value"] + current["value"]), ("pair", 31_503e6))
        self.assertIn(DEBT_TOTAL, noncurrent["note"])
        self.assertNotRegex(noncurrent["note"], r"\d")

    def test_a_debtcurrent_line_that_does_not_add_up_to_the_total_is_not_read(self):
        # The difference can be short-term borrowings, which claim 7 leaves out.
        noncurrent, current = debt(company(LongTermDebt=(31_503e6, None), LongTermDebtNoncurrent=(23_513e6, None),
                                           DebtCurrent=(9_000e6, None)))
        self.assertNotIn("debt_basis", noncurrent)

    def test_a_debtcurrent_line_without_the_total_is_not_read(self):
        noncurrent, current = debt(company(LongTermDebtNoncurrent=(23_513e6, None), DebtCurrent=(7_990e6, None)))
        self.assertNotIn("debt_basis", noncurrent)

    def test_a_debtcurrent_line_from_another_filing_is_not_read(self):
        payload = company(LongTermDebt=(31_503e6, None), LongTermDebtNoncurrent=(23_513e6, None))
        payload["facts"]["us-gaap"]["DebtCurrent"] = {"units": {"USD": [fact(7_990e6, accn="0000000000-26-000002")]}}
        noncurrent, current = debt(payload)
        self.assertNotIn("debt_basis", noncurrent)

    def test_the_current_maturities_line_wins_over_debtcurrent(self):
        noncurrent, current = debt(company(LongTermDebt=(38_166e6, None), LongTermDebtNoncurrent=(34_624e6, None),
                                           LongTermDebtCurrent=(3_542e6, None), DebtCurrent=(10_138e6, None)))
        self.assertEqual(current["tag"], "LongTermDebtCurrent")
        self.assertNotIn("note", noncurrent)


class ProofsFromTheSweepOf20261130(unittest.TestCase):
    """On 2026-11-30 the data steps ran, with no model, on the 34 U.S. companies reporting that week, and claim 7 was
    not stated for 22 of them. Each proof here comes from the same 10-K at the same date, as the pairs above do, and
    none reads a missing line as zero. The amounts are the ones the companies filed (SEC company facts, read
    2026-11-30)."""

    def test_marvells_short_term_debt_line_is_its_current_portion_because_it_adds_up_to_the_total(self):
        noncurrent, current = debt(company(LongTermDebt=(4_470_600_000, None), LongTermDebtNoncurrent=(3_970_800_000, None),
                                           ShortTermBorrowings=(499_800_000, None)))
        self.assertEqual((noncurrent["tag"], current["tag"], noncurrent["debt_basis"]), ("LongTermDebtNoncurrent", "ShortTermBorrowings", "pair"))
        self.assertEqual(noncurrent["value"] + current["value"], 4_470_600_000)
        self.assertIn(DEBT_TOTAL, noncurrent["note"])

    def test_short_term_borrowings_that_do_not_add_up_to_the_total_stay_out(self):
        noncurrent, _ = debt(company(LongTermDebt=(4_470_600_000, None), LongTermDebtNoncurrent=(3_970_800_000, None),
                                     ShortTermBorrowings=(600_000_000, None)))
        self.assertNotIn("debt_basis", noncurrent)

    def test_oktas_convertible_notes_are_read_as_a_pair(self):
        noncurrent, current = debt(company(ConvertibleDebtNoncurrent=(0, None), ConvertibleDebtCurrent=(350_000_000, None)))
        self.assertEqual((noncurrent["tag"], current["tag"], noncurrent["debt_basis"]),
                         ("ConvertibleDebtNoncurrent", "ConvertibleDebtCurrent", "pair"))
        self.assertEqual(noncurrent["value"] + current["value"], 350_000_000)
        self.assertIn("convertible", noncurrent["note"])

    def test_convertible_notes_beside_another_line_of_debt_are_not_read(self):
        # Term loans on one line and convertible notes on another: the pair alone would understate the debt.
        for other in ({"LongTermDebtNoncurrent": (2_000_000_000, None)}, {"SeniorLongTermNotes": (500_000_000, None)},
                      {"DebtCurrent": (40_000_000, None)}):
            with self.subTest(other=other):
                noncurrent, _ = debt(company(ConvertibleDebtNoncurrent=(1_000_000_000, None), ConvertibleDebtCurrent=(0, None), **other))
                self.assertNotIn("debt_basis", noncurrent)

    def test_convertible_notes_that_disagree_with_the_total_are_not_read(self):
        noncurrent, _ = debt(company(ConvertibleDebtNoncurrent=(1_000_000_000, None), ConvertibleDebtCurrent=(0, None),
                                     LongTermDebt=(1_300_000_000, None)))
        self.assertNotIn("debt_basis", noncurrent)

    def test_one_line_of_convertible_notes_proves_no_current_portion(self):
        # Rubrik's 10-K for fiscal 2026 files ConvertibleLongTermNotesPayable alone. Its balance sheet has no current
        # line of debt, but its facts do not say so: claim 7 stays unstated.
        noncurrent, _ = debt(company(ConvertibleLongTermNotesPayable=(1_130_721_000, None)))
        self.assertNotIn("debt_basis", noncurrent)
        self.assertIsNone(noncurrent["value"])

    def test_macys_debt_line_stands_alone_when_debtcurrent_is_filed_as_zero(self):
        noncurrent, current = debt(company(LongTermDebtAndCapitalLeaseObligations=(2_432_000_000, None), DebtCurrent=(0, None)))
        self.assertEqual((noncurrent["tag"], noncurrent["debt_basis"], noncurrent["value"], current["value"]),
                         ("LongTermDebtAndCapitalLeaseObligations", "no current portion", 2_432_000_000, None))
        self.assertIn(DEBT_CURRENT_LINE, noncurrent["note"])

    def test_a_zero_current_line_beside_another_line_of_debt_proves_nothing(self):
        noncurrent, _ = debt(company(LongTermDebtAndCapitalLeaseObligations=(2_432_000_000, None), DebtCurrent=(0, None),
                                     ConvertibleNotesPayable=(500_000_000, None)))
        self.assertNotIn("debt_basis", noncurrent)

    def test_a_total_filed_as_zero_is_no_long_term_debt(self):
        # American Eagle's and ServiceTitan's 10-Ks for fiscal 2025 file LongTermDebt as zero.
        noncurrent, current = debt(company(LongTermDebt=(0, None), ShortTermBorrowings=(0, None)))
        self.assertEqual((noncurrent["tag"], noncurrent["value"], noncurrent["debt_basis"], current["value"]),
                         (DEBT_TOTAL, 0, "no current portion", None))

    def test_a_zero_total_beside_a_line_of_debt_proves_nothing(self):
        noncurrent, _ = debt(company(LongTermDebt=(0, None), SeniorLongTermNotes=(678_094_000, None)))
        self.assertNotIn("debt_basis", noncurrent)

    # 2026-12-02: a debt note that ends at the noncurrent line. The amounts are made up.
    def test_a_note_that_reconciles_to_the_noncurrent_line_proves_no_current_portion(self):
        noncurrent, current = debt(company(LongTermDebtNoncurrent=(4_481_000_000, 4_476_000_000),
                                           DebtInstrumentCarryingAmount=(4_500_000_000, 4_500_000_000),
                                           DebtInstrumentUnamortizedDiscountPremiumAndDebtIssuanceCostsNet=(19_000_000, 24_000_000)))
        self.assertEqual((noncurrent["tag"], noncurrent["debt_basis"], noncurrent["value"], current["value"]),
                         ("LongTermDebtNoncurrent", "no current portion", 4_481_000_000, None))
        self.assertIn("DebtInstrumentCarryingAmount", noncurrent["note"])

    def test_a_note_that_does_not_reconcile_proves_nothing(self):
        # Part of the principal is somewhere else: a current portion on a line the company tags in its own way.
        noncurrent, _ = debt(company(LongTermDebtNoncurrent=(3_481_000_000, None), DebtInstrumentCarryingAmount=(4_500_000_000, None),
                                     DebtInstrumentUnamortizedDiscountPremiumAndDebtIssuanceCostsNet=(19_000_000, None)))
        self.assertNotIn("debt_basis", noncurrent)

    def test_a_reconciling_note_without_its_costs_or_beside_another_line_proves_nothing(self):
        noncurrent, _ = debt(company(LongTermDebtNoncurrent=(4_500_000_000, None), DebtInstrumentCarryingAmount=(4_500_000_000, None)))
        self.assertNotIn("debt_basis", noncurrent)
        noncurrent, _ = debt(company(LongTermDebtNoncurrent=(4_481_000_000, None), DebtInstrumentCarryingAmount=(4_500_000_000, None),
                                     DebtInstrumentUnamortizedDiscountPremiumAndDebtIssuanceCostsNet=(19_000_000, None),
                                     ConvertibleNotesPayable=(500_000_000, None)))
        self.assertNotIn("debt_basis", noncurrent)

    def test_a_reconciling_note_that_disagrees_with_the_total_proves_nothing(self):
        noncurrent, _ = debt(company(LongTermDebtNoncurrent=(4_481_000_000, None), DebtInstrumentCarryingAmount=(4_500_000_000, None),
                                     DebtInstrumentUnamortizedDiscountPremiumAndDebtIssuanceCostsNet=(19_000_000, None),
                                     LongTermDebt=(4_981_000_000, None)))
        self.assertNotIn("debt_basis", noncurrent)

    def test_no_line_at_all_is_still_not_zero(self):
        # Eleven of the 22 companies file no line of debt at all; a missing line is never read as zero.
        noncurrent, _ = debt(company())
        self.assertNotIn("debt_basis", noncurrent)
        self.assertIsNone(noncurrent["value"])


if __name__ == "__main__":
    unittest.main()
