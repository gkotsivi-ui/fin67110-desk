"""Offline tests of the order the page shows a final report in, on made-up reports.

A reader is shown the recommendation first, then the analysts' sections, then the supporting data in closed
blocks: the core claims, the worksheet, and the filings read with every claim the Verifier marked. Only the
order on the page changes. Every line of the saved report is shown once, and the saved file is not touched.
"""

from __future__ import annotations

import re
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import page  # noqa: E402

REPORT = """Filings read: a made-up filing

| Claim | Mark | Reason |
|---|---|---|
| 12 units [made-up.txt:L1] | correct | matches |
| 13 units [made-up.txt:L2] | correct | matches |

Run time: 2026-01-02T03:04:05-05:00

## Overview
Example Co sells made-up things.

### The 11 core claims, read and computed in code

| # | Claim | Value |
|---|---|---|
| 1 | Total revenue | 2,000 units |

### A note that stays with the overview

It is not a core claim.

## Valuation Insights
The price is 9 times earnings.

Insight: an analyst's closing line.

## Investment Recommendation
**Rating: Hold**

**Thesis.** The business is steady.

## Criteria

Thesis support: mixed.

## Deciding number

The deciding number is 7 stores.

## Worksheet view and evidence

Fact | Amount
---|---
stores | 7

## Something the worksheet adds

A last line.
"""


def lines_of(text: str) -> list[str]:
    return sorted(line for line in text.split("\n") if line.strip())


class DisplayOrderTests(unittest.TestCase):
    def test_the_recommendation_comes_first_and_the_evidence_last(self) -> None:
        self.assertEqual([kind for kind, _ in page.display_parts(REPORT)],
                         ["recommendation", "analysis", "core_claims", "worksheet", "verification"])

    def test_every_line_of_the_report_is_shown_exactly_once(self) -> None:
        self.assertEqual(lines_of("\n".join(text for _, text in page.display_parts(REPORT))), lines_of(REPORT))

    def test_each_part_holds_its_own_sections(self) -> None:
        parts = dict(page.display_parts(REPORT))
        self.assertTrue(parts["recommendation"].startswith("## Investment Recommendation"))
        for needle in ("**Rating: Hold**", "## Criteria", "## Deciding number", "The deciding number is 7 stores."):
            self.assertIn(needle, parts["recommendation"])
        for needle in ("## Overview", "### A note that stays with the overview", "It is not a core claim.", "## Valuation Insights"):
            self.assertIn(needle, parts["analysis"])
        self.assertNotIn("Total revenue", parts["analysis"])
        self.assertTrue(parts["core_claims"].startswith("### The 11 core claims"))
        self.assertIn("| 1 | Total revenue | 2,000 units |", parts["core_claims"])
        self.assertNotIn("A note that stays", parts["core_claims"])
        for needle in ("## Worksheet view and evidence", "stores | 7", "## Something the worksheet adds", "A last line."):
            self.assertIn(needle, parts["worksheet"])
        for needle in ("Filings read: a made-up filing", "| 13 units [made-up.txt:L2] | correct | matches |", "Run time:"):
            self.assertIn(needle, parts["verification"])

    def test_a_report_with_no_recommendation_keeps_its_order(self) -> None:
        text = "# An older report\n\n## Overview\nWords.\n\n## Worksheet view and evidence\nMore words.\n"
        self.assertEqual(page.display_parts(text), [("whole", text)])

    def test_a_part_the_report_does_not_have_is_left_out(self) -> None:
        self.assertEqual([kind for kind, _ in page.display_parts("## Investment Recommendation\nRating: Buy\n")], ["recommendation"])
        self.assertEqual([kind for kind, _ in page.display_parts("## Overview\nWords.\n\n## Investment Recommendation\nRating: Buy\n")],
                         ["recommendation", "analysis"])

    def test_a_heading_inside_a_code_fence_does_not_split_the_report(self) -> None:
        text = "## Overview\n```\n## Investment Recommendation\n```\nWords.\n"
        self.assertEqual(page.display_parts(text), [("whole", text)])

    def test_only_the_first_recommendation_heading_opens_the_part(self) -> None:
        text = "## Investment Recommendation\nRating: Buy\n\n## Investment Recommendation\nRating: Sell\n\n## Worksheet view and evidence\nWords.\n"
        parts = page.display_parts(text)
        self.assertEqual([kind for kind, _ in parts], ["recommendation", "worksheet"])
        self.assertEqual(lines_of("\n".join(part for _, part in parts)), lines_of(text))


class RenderedOrderTests(unittest.TestCase):
    def render(self, text: str) -> str:
        with tempfile.TemporaryDirectory() as root:
            report = Path(root) / "final_report.md"
            report.write_bytes(text.encode("utf-8"))
            made = page.render(report)
            self.assertEqual(report.read_bytes(), text.encode("utf-8"))  # the saved report is only read
        return made

    def test_the_page_shows_recommendation_then_analysis_then_closed_evidence(self) -> None:
        made = self.render(REPORT)
        places = [made.index(needle) for needle in ("<h2>Investment Recommendation</h2>", "<h2>Deciding number</h2>", "<h2>Overview</h2>",
                                                    "<h2>Valuation Insights</h2>", 'class="appendix"', "The 11 core claims, read and computed in code</h3>",
                                                    "<h2>Worksheet view and evidence</h2>", "Filings read: a made-up filing")]
        self.assertEqual(places, sorted(places))
        self.assertEqual(made.count("<details>"), 3)
        self.assertNotIn("<details open", made)
        appendix = made[made.index('class="appendix"'):]
        for needle in ("Total revenue", "13 units", "A last line."):
            self.assertIn(needle, appendix)
            self.assertNotIn(needle, made[:made.index('class="appendix"')])

    def test_every_heading_and_every_table_row_is_on_the_page_once(self) -> None:
        made = self.render(REPORT)
        for heading in re.findall(r"(?m)^#{2,3} (.+)$", REPORT):
            self.assertEqual(len(re.findall(r"<h[23]>" + re.escape(heading) + r"</h[23]>", made)), 1, heading)
        for cell in ("12 units [made-up.txt:L1]", "13 units [made-up.txt:L2]", "2,000 units", "<td>7</td>", "The business is steady.",
                     "an analyst's closing line.", "It is not a core claim."):
            self.assertEqual(made.count(cell), 1, cell)

    def test_a_report_with_no_recommendation_is_shown_as_it_was_saved(self) -> None:
        made = self.render("# An older report\n\n## Overview\nWords.\n")
        self.assertNotIn("appendix", made)
        self.assertNotIn("<details", made)
        self.assertLess(made.index("An older report"), made.index("Overview"))

    def test_a_report_with_only_a_recommendation_has_no_evidence_block(self) -> None:
        made = self.render("## Investment Recommendation\nRating: Buy\n")
        self.assertIn("Rating: Buy", made)
        self.assertNotIn("appendix", made)

    def test_text_in_a_reordered_report_is_still_escaped(self) -> None:
        made = self.render("<script>alert(1)</script>\n\n## Investment Recommendation\n<b>Rating</b>: Buy\n")
        self.assertNotIn("<script>", made)
        self.assertNotIn("<b>", made)


class RunPlaceTests(unittest.TestCase):
    def test_the_run_form_and_progress_can_move_below_an_open_report(self) -> None:
        text = page.PAGE
        for needle in ('id="run-top"', 'id="run"', 'id="report-card"', 'href="#run"'):
            self.assertIn(needle, text)
        self.assertLess(text.index('id="run-top"'), text.index('id="run"'))
        self.assertLess(text.index('id="run"'), text.index('id="report-card"'))
        script = text.split("<script>", 1)[1].split("</script>", 1)[0]
        self.assertIn("function placeRun(", script)
        self.assertIn("placeRun(false)", script)  # a report is open: the recommendation leads the page
        self.assertIn("placeRun(true)", script)   # a run starts: the form and its progress lead again

    def test_each_id_is_used_once_so_a_run_disables_its_own_button(self) -> None:
        # Two elements had id="run": $('#run') found the panel, so the Run button stayed clickable during a run.
        ids = re.findall(r'\sid="([^"]+)"', page.PAGE)
        self.assertEqual(sorted({name for name in ids if ids.count(name) > 1}), [])
        self.assertIn('<button id="run-button" type="submit">', page.PAGE)
        script = page.PAGE.split("<script>", 1)[1].split("</script>", 1)[0]
        self.assertIn("$('#run-button').disabled = on", script)


if __name__ == "__main__":
    unittest.main()
