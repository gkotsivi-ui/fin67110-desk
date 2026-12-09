"""Offline tests of the numbered sources the page shows in a final report, on made-up text.

The desk prints a figure's whole source in brackets after it. On the page, in the recommendation and the
analysts' sections, each source becomes a numbered mark, and the sources are listed in full, as printed, in a
closed block. The same source has one number. No figure changes, the evidence blocks keep their sources in
place, and the saved report is only read.
"""

from __future__ import annotations

import html
import re
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import page  # noqa: E402
import page_summary  # noqa: E402

A = "[made-up-10-K.txt:L10]"
B = "[XBRL tag MadeUpRevenue, period end 2025-12-31, filing 0000000000-26-000001]"
C = "[saved calculated_facts.json#/metrics/made_up; computed; formula 32 / 10]"
TEXT = f"Revenue was $12.5 million {B}, up 4.5% {A}. Cash cover was 3.2 times {C}; revenue of $12.5 million {B} again [a note the writer made]."

REPORT = f"""Filings read: a made-up filing

| Claim | Mark |
|---|---|
| $12.5 million {B} | correct |

## Overview
Stores numbered 7 {A} and sales were 2,000 units [made-up-release.txt:L3].

### The 11 core claims, read and computed in code

| # | Claim | Value | Source |
|---|---|---|---|
| 1 | Total revenue | $12.5 million | {B} |

## Investment Recommendation
**Rating: Hold**

**Thesis.** Revenue was **$12.5 million {B}**, up 4.5% {A}.

## Worksheet view and evidence

stores | 7 {A}
---|---
"""

MARK = re.compile("\ue000(\\d+)\ue001")


class NumberedSourceTests(unittest.TestCase):
    def test_each_source_becomes_a_mark_and_the_same_source_has_one_number(self) -> None:
        (marked,), sources = page.numbered_sources([TEXT])
        self.assertEqual(sources, [B, A, C])
        self.assertEqual(MARK.findall(marked), ["1", "2", "3", "1"])

    def test_no_figure_and_no_other_word_changes(self) -> None:
        (marked,), _ = page.numbered_sources([TEXT])
        self.assertEqual(MARK.sub("", marked), "Revenue was $12.5 million, up 4.5%. Cash cover was 3.2 times; revenue of $12.5 million again [a note the writer made].")
        self.assertEqual(MARK.sub("", marked), page_summary.SOURCE.sub("", TEXT))

    def test_every_source_is_listed_as_printed(self) -> None:
        _, sources = page.numbered_sources([TEXT])
        for source in re.findall(r"\[[^\[\]]*\]", TEXT):
            if source != "[a note the writer made]":
                self.assertIn(source, sources)
        self.assertNotIn("[a note the writer made]", sources)

    def test_numbers_run_on_across_parts_in_the_order_shown(self) -> None:
        marked, sources = page.numbered_sources([f"First {A}.", f"Second {C} and {A}."])
        self.assertEqual(sources, [A, C])
        self.assertEqual([MARK.findall(text) for text in marked], [["1"], ["2", "1"]])

    def test_text_with_no_source_is_returned_as_it_was(self) -> None:
        self.assertEqual(page.numbered_sources(["Words [a note] only.\n\nMore."]), (["Words [a note] only.\n\nMore."], []))

    def test_a_source_does_not_run_over_a_line_end(self) -> None:
        text = "An open bracket [left open\nand a later line:L5 with a close] stays."
        self.assertEqual(page.numbered_sources([text]), ([text], []))

    def test_text_that_already_holds_the_marks_characters_is_left_alone(self) -> None:
        text = f"Odd \ue0001\ue001 text {A}."
        self.assertEqual(page.numbered_sources([text]), ([text], []))


class RenderedSourceTests(unittest.TestCase):
    def render(self, text: str) -> str:
        with tempfile.TemporaryDirectory() as root:
            report = Path(root) / "final_report.md"
            report.write_bytes(text.encode("utf-8"))
            made = page.render(report)
            self.assertEqual(report.read_bytes(), text.encode("utf-8"))
        return made

    def test_the_report_text_carries_marks_and_the_block_lists_the_sources(self) -> None:
        made = self.render(REPORT)
        body, appendix = made.split('class="appendix"', 1)
        read = re.sub(r' title="[^"]*"', "", body)  # a mark's title names its source; the text a reader sees does not
        self.assertNotIn("[XBRL tag", read)
        self.assertNotIn("made-up-10-K.txt:L10]", read)
        self.assertNotIn("\ue000", made)
        # Recommendation first: its sources are 1 and 2; the overview then reuses 2 and adds 3.
        self.assertEqual(re.findall(r'<sup class="src"><a href="#source-(\d+)"', body), ["1", "2", "2", "3"])
        self.assertIn("<strong>$12.5 million<sup", body)
        listed = re.findall(r'<li id="source-(\d+)">(.*?)</li>', appendix)
        self.assertEqual(listed, [("1", B), ("2", A), ("3", "[made-up-release.txt:L3]")])
        self.assertIn('<details id="sources">', appendix)

    def test_a_mark_names_its_source_when_pointed_at(self) -> None:
        made = self.render(REPORT)
        self.assertIn(f'<a href="#source-1" title="{B}">[1]</a>', made)

    def test_the_evidence_blocks_keep_their_sources_in_place(self) -> None:
        appendix = self.render(REPORT).split('class="appendix"', 1)[1]
        self.assertIn(f"<td>$12.5 million {B}</td>", appendix)   # the Verifier's table
        self.assertIn(f"<td>{B}</td>", appendix)                  # the core claims
        self.assertIn(f"7 {A}", appendix)                         # the worksheet
        self.assertNotIn("<sup", appendix)

    def test_a_source_is_escaped_where_it_is_listed_and_where_it_is_a_title(self) -> None:
        source = '[made-up.txt:L1 "quoted" <b>&]'
        made = self.render(f"## Investment Recommendation\nSales of 5 units {source}.\n")
        self.assertIn('title="[made-up.txt:L1 &quot;quoted&quot; &lt;b&gt;&amp;]"', made)
        self.assertIn(f'<li id="source-1">{html.escape(source, quote=False)}</li>', made)
        self.assertNotIn("<b>", made)

    def test_a_report_with_no_recommendation_keeps_its_sources_in_the_text(self) -> None:
        made = self.render(f"# An older report\n\nSales of 5 units {A}.\n")
        self.assertIn(f"5 units {A}.", made)
        self.assertNotIn("<sup", made)

    def test_a_report_with_no_sources_has_no_sources_block(self) -> None:
        made = self.render("## Investment Recommendation\nRating: Buy\n")
        self.assertNotIn("sources", made)
        self.assertNotIn("<sup", made)

    def test_the_page_opens_the_sources_block_when_a_mark_is_chosen(self) -> None:
        script = page.PAGE.split("<script>", 1)[1].split("</script>", 1)[0]
        self.assertIn("sup.src a", script)
        self.assertIn("#sources", script)


if __name__ == "__main__":
    unittest.main()
