"""Offline tests of the page's verdict card, on made-up reports.

The card repeats what a saved final report already says under "Investment Recommendation": the rating, the
thesis, the deciding number, the main risk and what would change the rating. Code finds them by heading and by
label. Nothing is rewritten by a model, and a part that is not found, or a rating that is in doubt, is None, so
the page says "Not stated".
"""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import page  # noqa: E402
import page_summary  # noqa: E402

BOLD = """Filings read: a made-up filing

| Claim | Mark |
|---|---|
| Rating: Sell | correct |

## Overview
**Main risk.** A risk named outside the recommendation is not the advisor's.

## Investment Recommendation
**Rating: Hold**

**Thesis.** Example Co earns steady cash of $12.5 million [made-up-10-K.txt:L10]. Its latest quarter was weaker, so the case is to hold.

**Thesis support: mixed.** This line is a criterion, not the thesis.

## Criteria

Some criteria.

## Deciding number

The deciding number is the change in quarterly cash flow, (29%) [made-up-release.txt:L28]. It carries the most weight because it tests both sides:
- one side
- the other side

**Main risk.** Demand may be slowing, with growth of 9% [made-up-release.txt:L5] against 14% [XBRL tag MadeUpGrowth, period end 2025-12-31, filing 0000000000-26-000001].

**What would change the rating.** I would move to **Buy** if cash flow of 3.2 times [saved calculated_facts.json#/metrics/made_up; computed; formula 32 / 10] rose next quarter.

Insight: a closing line.

## Worksheet view and evidence

Rating: Buy
Thesis: a line in the worksheet is not the advisor's thesis.
"""

PLAIN = """## Investment Recommendation
Rating: Sell.

Thesis: The business is shrinking.

Thesis support: unsupported. Not the thesis.

Deciding number: the margin of 4.5% [made-up-10-K.txt:L7]. It fell from the year before.

Main risk: a recovery would make this wrong.

What would change the rating: two quarters of growth.
"""

ALONE = """## Investment Recommendation
Thesis
I rate Example Co a Hold. The business is steady.

Criterion 1. Thesis support: MIXED

The deciding number is 7 stores [made-up-10-K.txt:L3]. More would help.
"""


def verdict(text: str) -> dict:
    with tempfile.TemporaryDirectory() as root:
        report = Path(root) / "final_report.md"
        report.write_text(text, encoding="utf-8")
        return page_summary.verdict(report)


class VerdictTests(unittest.TestCase):
    def test_bold_labels_under_the_heading_are_read(self) -> None:
        made = verdict(BOLD)
        self.assertTrue(made["found"])
        self.assertEqual(made["rating"], "Hold")
        self.assertEqual(made["thesis"]["text"], "Example Co earns steady cash of $12.5 million. Its latest quarter was weaker, so the case is to hold.")
        self.assertEqual(made["deciding_number"]["text"], "The deciding number is the change in quarterly cash flow, (29%).")
        self.assertEqual(made["main_risk"]["text"], "Demand may be slowing, with growth of 9% against 14%.")
        self.assertEqual(made["change"]["text"], "I would move to Buy if cash flow of 3.2 times rose next quarter.")

    def test_the_source_text_is_the_reports_own_words_with_every_citation(self) -> None:
        made = verdict(BOLD)
        self.assertIn("[made-up-10-K.txt:L10]", made["thesis"]["source"])
        self.assertIn("It carries the most weight", made["deciding_number"]["source"])
        self.assertIn("[XBRL tag MadeUpGrowth, period end 2025-12-31, filing 0000000000-26-000001]", made["main_risk"]["source"])
        self.assertIn("[saved calculated_facts.json#/metrics/made_up; computed; formula 32 / 10]", made["change"]["source"])
        for part in ("thesis", "deciding_number", "main_risk", "change"):
            self.assertIn(made[part]["source"], BOLD)

    def test_plain_labels_with_a_colon_are_read(self) -> None:
        made = verdict(PLAIN)
        self.assertEqual(made["rating"], "Sell")
        self.assertEqual(made["thesis"]["text"], "The business is shrinking.")
        self.assertEqual(made["deciding_number"]["text"], "the margin of 4.5%.")
        self.assertEqual(made["main_risk"]["text"], "a recovery would make this wrong.")
        self.assertEqual(made["change"]["text"], "two quarters of growth.")

    def test_a_label_alone_on_its_line_takes_the_paragraph_below(self) -> None:
        made = verdict(ALONE)
        self.assertEqual(made["thesis"]["text"], "I rate Example Co a Hold. The business is steady.")
        self.assertEqual(made["deciding_number"]["text"], "The deciding number is 7 stores.")

    def test_a_rating_is_never_taken_from_a_sentence(self) -> None:
        made = verdict(ALONE)
        self.assertIsNone(made["rating"])
        self.assertIsNone(made["main_risk"])
        self.assertIsNone(made["change"])

    def test_thesis_support_is_not_the_thesis(self) -> None:
        made = verdict("## Investment Recommendation\n**Thesis support: mixed.** A criterion.\n")
        self.assertTrue(made["found"])
        self.assertIsNone(made["thesis"])

    def test_a_rating_must_be_one_of_three_words(self) -> None:
        for line, want in (("Rating: Buy", "Buy"), ("**Rating:** sell", "Sell"), ("**Rating: HOLD.**", "Hold"),
                           ("Rating: Hold, leaning Buy", None), ("Rating: Strong Buy", None), ("Rating: Outperform", None),
                           ("Rating:", None)):
            with self.subTest(line=line):
                self.assertEqual(verdict("## Investment Recommendation\n" + line + "\n")["rating"], want)

    def test_two_ratings_that_differ_give_none(self) -> None:
        self.assertIsNone(verdict("## Investment Recommendation\nRating: Buy\n\nRating: Hold\n")["rating"])
        self.assertEqual(verdict("## Investment Recommendation\nRating: Buy\n\n**Rating: Buy**\n")["rating"], "Buy")
        self.assertIsNone(verdict("## Investment Recommendation\nRating: Buy\n\nRating: maybe\n")["rating"])

    def test_nothing_is_read_outside_the_recommendation(self) -> None:
        made = verdict(BOLD)
        self.assertEqual(made["rating"], "Hold")  # not the table's Sell, not the worksheet's Buy
        self.assertNotIn("outside", made["main_risk"]["text"])
        self.assertNotIn("worksheet", made["thesis"]["text"])

    def test_a_report_with_no_recommendation_states_nothing(self) -> None:
        made = verdict("# Only words\n\nRating: Buy\n\nThesis: none of this is under the heading.\n")
        self.assertEqual(made, {"found": False, "rating": None, "thesis": None, "deciding_number": None,
                                "main_risk": None, "change": None})

    def test_a_missing_or_unreadable_report_states_nothing(self) -> None:
        with tempfile.TemporaryDirectory() as root:
            self.assertFalse(page_summary.verdict(Path(root) / "final_report.md")["found"])
            damaged = Path(root) / "damaged.md"
            damaged.write_bytes(b"## Investment Recommendation\nRating: Buy\n\xff\xfe\xff")
            self.assertFalse(page_summary.verdict(damaged)["found"])

    def test_a_table_row_or_a_heading_is_not_a_paragraph(self) -> None:
        made = verdict("## Investment Recommendation\nThesis\n\n| Thesis | Mark |\n|---|---|\n\nMain risk:\n## Criteria\nWords.\n")
        self.assertIsNone(made["thesis"])
        self.assertIsNone(made["main_risk"])

    def test_long_text_is_cut_at_the_limit(self) -> None:
        made = verdict("## Investment Recommendation\nThesis: " + "word " * 5000 + "\n")
        self.assertLessEqual(len(made["thesis"]["text"]), page_summary.PART)
        self.assertLessEqual(len(made["thesis"]["source"]), page_summary.PART)


class PlainTextTests(unittest.TestCase):
    def test_sources_are_taken_out_and_other_brackets_stay(self) -> None:
        self.assertEqual(page_summary.plain("Sales of 5 units [made-up.txt:L4], then 6 [a note the writer made] and **more**."),
                         "Sales of 5 units, then 6 [a note the writer made] and more.")
        self.assertEqual(page_summary.plain("An open bracket [made-up.txt:L4 stays."), "An open bracket [made-up.txt:L4 stays.")

    def test_no_figure_changes_when_sources_are_taken_out(self) -> None:
        text = "Margin was 20.06% [saved calculated_facts.json#/metrics/m; formula 8331 / 41525] and cash was $14.402 billion [XBRL tag MadeUp, period end 2026-01-31]."
        self.assertEqual(page_summary.plain(text), "Margin was 20.06% and cash was $14.402 billion.")

    def test_the_first_sentence_does_not_end_inside_a_number_or_a_short_form(self) -> None:
        first = page_summary.first_sentence
        self.assertEqual(first("Cash was $14.402 billion. It rose."), "Cash was $14.402 billion.")
        self.assertEqual(first("Sales in the U.S. Midwest fell vs. Plan by 3.5%. Then they rose."), "Sales in the U.S. Midwest fell vs. Plan by 3.5%.")
        self.assertEqual(first("Example Inc. Holdings grew. More."), "Example Inc. Holdings grew.")
        self.assertEqual(first("One sentence only"), "One sentence only")
        self.assertEqual(first(""), "")


class VerdictOnThePageTests(unittest.TestCase):
    def test_the_summary_carries_the_verdict_as_json(self) -> None:
        with tempfile.TemporaryDirectory() as root:
            report = Path(root) / "final_report.md"
            report.write_text(BOLD, encoding="utf-8")
            made = page_summary.summary(report)
        self.assertEqual(made["verdict"]["rating"], "Hold")
        json.dumps(made, allow_nan=False)

    def test_the_card_is_above_the_figures_and_the_report(self) -> None:
        text = page.PAGE
        for needle in ('id="verdict"', 'id="verdict-rating"', 'id="verdict-thesis"', 'id="verdict-deciding"',
                       'id="verdict-risk"', 'id="verdict-change"', 'id="verdict-sources"'):
            self.assertIn(needle, text)
        self.assertLess(text.index('id="verdict"'), text.index('id="glance"'))
        self.assertLess(text.index('id="verdict"'), text.index('id="report"'))

    def test_the_script_places_the_verdict_as_text_never_as_markup(self) -> None:
        script = page.PAGE.split("<script>", 1)[1].split("</script>", 1)[0]
        part = script[script.index("// ----- The verdict card"):script.index("// ----- Report at a glance")]
        self.assertIn("Not stated", part)
        self.assertNotIn("innerHTML", part)
        self.assertNotIn("insertAdjacentHTML", part)


if __name__ == "__main__":
    unittest.main()
