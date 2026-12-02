"""Cover pages that word their share count, or give one for each of two classes and no total.

On 2026-12-02 whole practice runs on the three companies of the live record each ended with the view "not computed".
For two of them the only missing input was the share count: one cover page prints it in words ("24.3 / billion."),
the other gives a count for each of two classes ("approximately / 210 / million shares of the registrant's Class A
common stock and / 47 / million shares of the registrant's Class B common stock outstanding.") and no total. The
reader now reads both, and the hook checks each against the saved text. Every count and date here is made up.
"""
import importlib.util
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "hooks"))
from worksheet_format import WorksheetFormat  # noqa: E402

spec = importlib.util.spec_from_file_location("statements_worded_counts", Path(__file__).resolve().parents[1] / "scripts/statements.py")
s = importlib.util.module_from_spec(spec)
spec.loader.exec_module(s)

WORDED = ["FORM 10-Q", "The number of shares of common stock, $0.001 par value, outstanding as of August 14, 2026, was", "18.7", "billion."]
CLASSES = ["FORM 10-Q", "As of November 13, 2026, there were approximately", "312",
           "million shares of the registrant’s Class A common stock and", "58", "million shares of the registrant", "’",
           "s Class B common stock outstanding."]


class WordedCounts(unittest.TestCase):
    def folder(self, lines, name="10-Q.txt"):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        run = Path(tmp.name)
        (run / name).write_text("\n".join(lines), encoding="utf-8")
        return run

    def hook(self, run, source):
        audit = WorksheetFormat(run, run, run / "w.md", "")
        audit.read_sources(1, source)
        return audit

    def test_a_count_in_words_is_read_as_the_cover_states_it(self):
        run = self.folder(WORDED)
        shares = s.shares_outstanding(run, "2026-12-02")
        self.assertEqual((shares["value"], shares["as_of"], shares["rounded"]), (18700000000.0, "2026-08-14", True))
        self.assertIn("stated count: 18.7 billion = 1.87e+10", shares["source"])
        audit = self.hook(run, shares["source"])
        self.assertEqual((audit.errors, [x["value"] for x in audit.sources.values()]), ({}, [18700000000]))

    def test_two_classes_are_added_and_the_sum_is_printed(self):
        run = self.folder(CLASSES)
        shares = s.shares_outstanding(run, "2026-12-02")
        self.assertEqual((shares["value"], shares["as_of"], shares["rounded"]), (370000000.0, "2026-11-13", True))
        self.assertIn("class counts: 312 million + 58 million = 3.7e+08", shares["source"])
        audit = self.hook(run, shares["source"])
        self.assertEqual((audit.errors, [x["value"] for x in audit.sources.values()]), ({}, [370000000]))

    def test_two_classes_with_exact_counts_are_not_called_rounded(self):
        lines = ["As of November 13, 2026, there were", "312,400,118", "shares of the registrant's Class A common stock and",
                 "58,000,907", "shares of the registrant's Class B common stock outstanding."]
        run = self.folder(lines)
        shares = s.shares_outstanding(run, "2026-12-02")
        self.assertEqual((shares["value"], shares["rounded"]), (370401025.0, False))
        self.assertEqual(self.hook(run, shares["source"]).errors, {})

    def test_two_classes_each_after_its_own_sentence_are_added(self):
        lines = ["As of August 14, 2026, the number of shares of the registrant’s Class A common stock outstanding was", "201,455,090",
                 "and the number of shares of the registrant’s Class B common stock outstanding was", "30,112,004", "."]
        run = self.folder(lines)
        shares = s.shares_outstanding(run, "2026-12-02")
        self.assertEqual((shares["value"], shares["rounded"]), (231567094.0, False))
        self.assertIn("class counts: 201,455,090 + 30,112,004 = 231567094", shares["source"])
        self.assertEqual(self.hook(run, shares["source"]).errors, {})
        self.assertTrue(self.hook(run, shares["source"].replace("30,112,004 = 231567094", "30,112,005 = 231567095")).errors)

    def test_the_hook_refuses_a_count_the_cover_does_not_state(self):
        for lines, good, wrong in (
                (WORDED, "stated count: 18.7 billion = 1.87e+10", ("stated count: 18.9 billion = 1.89e+10", "stated count: 18.7 billion = 1.88e+10",
                                                                    "stated count: 18.7 million = 1.87e+07")),
                (CLASSES, "class counts: 312 million + 58 million = 3.7e+08", ("class counts: 312 million + 85 million = 3.97e+08",
                                                                               "class counts: 312 million + 58 million = 3.12e+08",
                                                                               "class counts: 58 million + 312 million = 3.7e+08"))):
            run = self.folder(lines)
            source = s.shares_outstanding(run, "2026-12-02")["source"]
            self.assertIn(good, source)
            for other in wrong:
                with self.subTest(other=other):
                    self.assertTrue(self.hook(run, source.replace(good, other)).errors)
            self.assertTrue(self.hook(run, source.replace("as of 2026-", "as of 2025-")).errors)

    def test_a_third_class_or_a_market_value_is_not_read(self):
        third = CLASSES + ["Class C common stock"]
        self.assertIsNone(s.shares_outstanding(self.folder(third), "2026-12-02")["value"])
        run = self.folder(third)
        source = ("[10-Q.txt:L2] section Cover page; as of 2026-11-13; quote: As of November 13, 2026, there were approximately; "
                  "class counts: 312 million + 58 million = 3.7e+08")
        self.assertTrue(self.hook(run, source).errors)
        # A market value worded the same way is not a share count.
        value = ["The aggregate market value of the voting stock held by non-affiliates as of June 30, 2026 was", "18.7", "billion."]
        self.assertIsNone(s.shares_outstanding(self.folder(value), "2026-12-02")["value"])
        # A count in words on a cover that names a second class is one class's count, not the company's.
        second = WORDED + ["Class B common stock"]
        self.assertIsNone(s.shares_outstanding(self.folder(second), "2026-12-02")["value"])
        self.assertTrue(self.hook(self.folder(second), s.shares_outstanding(self.folder(WORDED), "2026-12-02")["source"]).errors)

    def test_an_exact_count_on_a_later_cover_is_preferred_by_its_date(self):
        run = self.folder(WORDED)
        (run / "10-K.txt").write_text("\n".join(["As of November 20, 2026, there were", "18,655,120,334",
                                                 "shares of the registrant’s common stock outstanding."]), encoding="utf-8")
        shares = s.shares_outstanding(run, "2026-12-02")
        self.assertEqual((shares["value"], shares.get("rounded")), (18655120334.0, None))

class ARowWithOtherItems(unittest.TestCase):
    """A cash flow row that prints depreciation and amortization together with other items. Until 2026-12-02 it was
    not read. On the team's decision it is read under the filing's own label. A company can file the row in a tag of
    its own, which SEC's company facts leave out: then it is used only for a year whose capital-spending row, in the
    same statement, the facts hold. Every amount here is made up."""

    YEARS = ("2026-07-31", "2025-07-31", "2024-07-31")
    INCOME = ["CONSOLIDATED STATEMENTS OF OPERATIONS", "(in millions)", "Years Ended July 31, 2026", "July 31, 2025", "July 31, 2024",
              "Net income", "$", "900", "$", "800", "$", "700"]
    CASH = ["CONSOLIDATED STATEMENTS OF CASH FLOWS", "(in millions)", "Years Ended July 31, 2026", "July 31, 2025", "July 31, 2024",
            "Net income", "$", "900", "$", "800", "$", "700",
            "Depreciation, amortization, and other", "210", "220", "230", "Acquisition of property and equipment", "(90)", "(80)", "(70)"]

    def folder(self, spending=(90, 80, 70), with_facts=True):
        import json
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        run = Path(tmp.name)
        (run / "10-K.txt").write_text("\n".join(self.INCOME + self.CASH), encoding="utf-8")
        if with_facts:
            def rows(values):
                return {"units": {"USD": [{"start": f"{int(end[:4]) - 1}-08-01", "end": end, "val": value * 10 ** 6}
                                          for end, value in zip(self.YEARS, values)]}}
            facts = {"facts": {"us-gaap": {"NetIncomeLoss": rows((900, 800, 700)), "PaymentsToAcquirePropertyPlantAndEquipment": rows(spending)}}}
            (run / "sources/http").mkdir(parents=True)
            (run / "sources/http/facts.bin").write_text(json.dumps(facts), encoding="utf-8")
            (run / "sources.json").write_text(json.dumps({"responses": {"https://data.sec.gov/api/xbrl/companyfacts/CIK0000000001.json":
                                                                         {"path": "sources/http/facts.bin"}}}), encoding="utf-8")
        return run

    def test_the_row_is_read_under_its_own_label_when_the_spending_row_vouches_for_it(self):
        run = self.folder()
        latest, ocf = s.collect(run, 3, True)
        self.assertEqual(ocf["value"], ((900 + 210 - 90) + (800 + 220 - 80) + (700 + 230 - 70)) * 10 ** 6 / 3)
        row = latest["depreciation_and_amortization"]
        self.assertTrue(row["with_other"])
        self.assertIn("Depreciation, amortization, and other = 2.1e+08", row["source"])
        # The hook reads the same row of the saved statement under the same label.
        audit = WorksheetFormat(run, run, run / "w.md", "")
        audit.read_sources(1, row["source"])
        self.assertEqual((audit.errors, [x["value"] for x in audit.sources.values()]), ({}, [210000000]))

    def test_a_year_whose_spending_row_the_facts_do_not_hold_is_not_vouched_for(self):
        # The facts hold another amount for one year's spending: that year's statement columns are not confirmed.
        _, ocf = s.collect(self.folder(spending=(90, 81, 70)), 3, True)
        self.assertIsNone(ocf["value"])
        self.assertIn("left out", ocf["reason"])
        # With no year vouched for, the reason names the row.
        _, ocf = s.collect(self.folder(spending=(91, 81, 71)), 3, True)
        self.assertIn("in one row with other items", ocf["reason"])
        self.assertIsNone(__import__("re").search(r"\d", ocf["reason"]), "the hook refuses a digit it cannot trace")

    def test_the_row_is_not_plain_depreciation_and_is_marked_only_when_it_adds_other_items(self):
        run = self.folder()
        _, ocf = s.collect(run, 3, False)      # a method of depreciation alone does not take the row
        self.assertIsNone(ocf["value"])
        plain = "\n".join(self.INCOME + self.CASH).replace("Depreciation, amortization, and other", "Depreciation and amortization")
        (run / "10-K.txt").write_text(plain, encoding="utf-8")
        latest, _ = s.collect(self.folder(with_facts=False), 3, True)
        self.assertTrue(latest["depreciation_and_amortization"].get("with_other"))
        for key, item in s.parse(run / "10-K.txt", run):
            self.assertNotIn("with_other", item, key)


if __name__ == "__main__":
    unittest.main()
