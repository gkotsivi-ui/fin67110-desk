"""Offline tests of the page's report-at-a-glance figures, on made-up files.

The figures come only from files a run saved. A figure that is missing, not a number or not finite is left out,
and the page's script places every value as text, never as markup.
"""

from __future__ import annotations

import http.client
import json
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest
from http.server import ThreadingHTTPServer
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import page  # noqa: E402
import page_summary  # noqa: E402

REPORT = """# A made-up report

| Claim | Mark | Reason |
|---|---|---|
| 12 units [made-up.txt:L1] | correct | matches |
| 13 units [made-up.txt:L2] | **wrong** | differs |
| 14 units \\| quoted bar | unsupported | no source |
| 15 units | not checked | skipped |
| 16 units | correct | matches |

A line between tables.

| Line | Value |
|---|---|
| correct | 5 |

| # | Mark |
|---|---|
| 1 | correct |
"""


def made_up_run(root: Path, name: str = "EXM_made_up") -> Path:
    folder = root / "runs" / "practice" / name
    (folder / "timings").mkdir(parents=True)
    (folder / "final_report.md").write_text(REPORT, encoding="utf-8")
    (folder / "desk_run.json").write_text(json.dumps({
        "status": "complete", "final_report": "final_report.md", "ticker": "EXM",
        "started_at": "2026-01-02T03:04:05-05:00", "model": "made-up/model-1"}), encoding="utf-8")
    (folder / "facts.json").write_text(json.dumps({"ticker": "EXM", "company": "Example <b>Co</b>", "report_period": "2025-12-31", "facts": {
        "revenue": {"tag": "MadeUpRevenue", "value": 2000, "prior_value": 1600, "period_end": "2025-12-31", "prior_period_end": "2024-12-31"},
        "operating_income": {"tag": "MadeUpOperatingIncome", "value": -300, "prior_value": None},
        "net_income": {"tag": "MadeUpNetIncome", "value": "250", "prior_value": 100},
        "cash_from_operations": {"tag": "MadeUpCash", "value": True, "prior_value": 5},
        "diluted_eps": {"value": 1.25}}}), encoding="utf-8")
    (folder / "calculated_facts.json").write_text(json.dumps({"metrics": {
        "revenue_growth": {"formula": "(2000 - 1600) / 1600", "value": 25.0, "unit": "%"},
        "debt_to_equity": {"formula": "1 / 4", "value": 0.25, "unit": "ratio"},
        "free_cash_flow": {"formula": "9 - 4", "value": 5, "unit": "<script>"},
        "pe": {"formula": "1 / 0", "value": "NaN", "unit": "ratio"},
        "operating_margin": "not a metric"}}), encoding="utf-8")
    (folder / "view.json").write_text(json.dumps({"direction": "not computed", "filing_time": "2026-01-01T16:05:00-05:00"}), encoding="utf-8")
    for name, part, seconds in (("role_Made_Up_Analyst_2000000000000.json", "role Made Up Analyst", 40.04), ("role_Made_Up_Analyst_4000000000000.json", "role Made Up Analyst", 20),
                                ("hook_a_3000000000000.json", "hook (a)", 0.5), ("data_step_1_1000000000000.json", "data step 1", 2), ("reader_x_5000000000000.json", "reader x", 3),
                                ("bad_6000000000000.json", "role Negative", -1), ("bad_7000000000000.json", "", 4), ("bad_8000000000000.json", "role Text", "9")):
        (folder / "timings" / name).write_text(json.dumps({"part": part, "seconds": seconds}), encoding="utf-8")
    (folder / "timings" / "broken_9000000000000.json").write_text("{not json", encoding="utf-8")
    return folder


class SummaryTests(unittest.TestCase):
    def setUp(self) -> None:
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.folder = made_up_run(self.root)
        self.made = page_summary.summary(self.folder / "final_report.md")

    def test_the_head_comes_from_the_saved_run(self) -> None:
        self.assertEqual((self.made["ticker"], self.made["report_period"], self.made["status"], self.made["view"], self.made["model"]),
                         ("EXM", "2025-12-31", "complete", "not computed", "made-up/model-1"))
        self.assertEqual(self.made["company"], "Example <b>Co</b>")  # kept as text; the page's script never treats it as markup

    def test_a_tile_holds_a_saved_number_or_nothing(self) -> None:
        tiles = {tile["key"]: tile for tile in self.made["tiles"]}
        self.assertEqual([tile["key"] for tile in self.made["tiles"]], [key for key, _, _ in page_summary.TILES] + ["diluted_eps"])
        self.assertEqual((tiles["revenue_growth"]["value"], tiles["revenue_growth"]["unit"], tiles["revenue_growth"]["formula"]), (25.0, "%", "(2000 - 1600) / 1600"))
        self.assertEqual(tiles["debt_to_equity"]["value"], 0.25)
        self.assertEqual((tiles["free_cash_flow"]["value"], tiles["free_cash_flow"]["unit"]), (5, ""))  # an unknown unit is not passed on
        for key in ("pe", "operating_margin", "return_on_average_equity", "quarter_revenue_growth"):
            self.assertIsNone(tiles[key]["value"], key)  # text, a missing metric and a metric that is not a record give no figure
            self.assertEqual(tiles[key]["formula"], "", key)
        self.assertEqual(tiles["diluted_eps"]["value"], 1.25)

    def test_the_annual_rows_keep_only_reported_numbers(self) -> None:
        annual = self.made["annual"]
        self.assertEqual((annual["latest_period"], annual["prior_period"]), ("2025-12-31", "2024-12-31"))
        self.assertEqual(annual["rows"], [
            {"label": "Revenue", "latest": 2000, "prior": 1600, "tag": "MadeUpRevenue"},
            {"label": "Operating income", "latest": -300, "prior": None, "tag": "MadeUpOperatingIncome"}])  # "250" and True are not numbers

    def test_marks_are_counted_only_in_a_mark_column(self) -> None:
        # The second table has no Mark column, so its "correct" cell is not a mark; the third table's is.
        self.assertEqual(self.made["marks"], {"correct": 3, "wrong": 1, "unsupported": 1, "not checked": 1})

    def test_time_is_summed_by_part_in_run_order(self) -> None:
        self.assertEqual(self.made["timing"], [{"part": "Data steps", "seconds": 2.0}, {"part": "Made Up Analyst", "seconds": 60.0},
                                               {"part": "Code checks", "seconds": 0.5}, {"part": "Price reader", "seconds": 3.0}])

    def test_a_check_timed_inside_a_part_is_counted_once(self) -> None:
        folder = self.root / "runs" / "practice" / "NESTED"
        (folder / "timings").mkdir(parents=True)
        (folder / "final_report.md").write_text("# words\n", encoding="utf-8")
        second = 1_000_000_000
        for name, part, seconds in ((f"role_A_{100 * second}.json", "role A", 60), (f"hook_A_{90 * second}.json", "hook (A)", 10),
                                    (f"data_step_1_{200 * second}.json", "data step 1", 20), (f"reader_x_{195 * second}.json", "reader x", 8),
                                    (f"hook_after_{300 * second}.json", "hook (final report)", 2)):
            (folder / "timings" / name).write_text(json.dumps({"part": part, "seconds": seconds}), encoding="utf-8")
        made = {row["part"]: row["seconds"] for row in page_summary.summary(folder / "final_report.md")["timing"]}
        # The role's 60 seconds hold the check's 10, and the data step's 20 hold the reader's 8; the last check stands alone.
        self.assertEqual(made, {"A": 50.0, "Code checks": 12.0, "Data steps": 12.0, "Price reader": 8.0})
        self.assertEqual(sum(made.values()), 60 + 20 + 2)

    def test_damaged_files_do_not_stop_the_summary(self) -> None:
        huge = "1" + "0" * 400
        (self.folder / "facts.json").write_text('{"facts": {"revenue": {"value": ' + huge + '}, "diluted_eps": {"value": ' + huge + "}}}", encoding="utf-8")
        (self.folder / "calculated_facts.json").write_text('{"metrics": {"pe": {"value": ' + huge + ', "unit": "ratio"}}}', encoding="utf-8")
        timings = self.folder / "timings"
        (timings / "huge_900.json").write_text('{"part": "role Huge", "seconds": ' + huge + "}", encoding="utf-8")
        for name in ("big_910.json", "big_920.json"):
            (timings / name).write_text('{"part": "role Big", "seconds": 1e308}', encoding="utf-8")
        (timings / "odd_².json").write_text('{"part": "role Odd", "seconds": 1}', encoding="utf-8")
        made = page_summary.summary(self.folder / "final_report.md")
        json.dumps(made, allow_nan=False)  # what the page receives is JSON a browser can read
        self.assertIsNone(made["annual"])
        self.assertTrue(all(tile["value"] is None for tile in made["tiles"]))
        parts = {row["part"] for row in made["timing"]}
        self.assertIn("Odd", parts)
        self.assertFalse({"Huge", "Big"} & parts)

    def test_an_empty_first_cell_keeps_the_mark_in_its_column(self) -> None:
        report = self.folder / "final_report.md"
        report.write_text("| Claim | Mark | Reason |\n|---|---|---|\n|| correct | wrong |\n| | wrong | correct |\n| a | correct | r\n", encoding="utf-8")
        self.assertEqual(page_summary.marks(report), {"correct": 2, "wrong": 1, "unsupported": 0, "not checked": 0})

    def test_only_a_group_desk_final_report_is_said_to_leave_claims_out(self) -> None:
        self.assertIs(self.made["group_desk"], True)
        older = self.root / "runs" / "practice" / "OLDER"
        older.mkdir()
        (older / "verified_report.md").write_text(REPORT, encoding="utf-8")
        made = page_summary.summary(older / "verified_report.md")
        self.assertIs(made["group_desk"], False)
        self.assertEqual(made["marks"]["correct"], 3)

    def test_infinite_and_missing_values_are_left_out(self) -> None:
        self.assertIsNone(page_summary.number(float("inf")))
        self.assertIsNone(page_summary.number(float("nan")))
        self.assertIsNone(page_summary.number(True))
        self.assertEqual(page_summary.number(0), 0)

    def test_a_run_with_no_saved_figures_gives_empty_sections(self) -> None:
        bare = self.root / "runs" / "practice" / "BARE"
        bare.mkdir()
        (bare / "final_report.md").write_text("# Only words\n", encoding="utf-8")
        made = page_summary.summary(bare / "final_report.md")
        self.assertEqual((made["tiles"], made["annual"], made["marks"], made["timing"], made["company"]), ([], None, None, [], ""))

    def test_files_that_are_not_records_do_not_stop_the_summary(self) -> None:
        for name in ("facts.json", "calculated_facts.json", "view.json", "desk_run.json"):
            (self.folder / name).write_text("[1, 2, 3]", encoding="utf-8")
        made = page_summary.summary(self.folder / "final_report.md")
        self.assertEqual((made["tiles"], made["annual"], made["company"], made["view"]), ([], None, "", ""))
        (self.folder / "facts.json").write_text("{" * 100000, encoding="utf-8")
        self.assertIsNone(page_summary.summary(self.folder / "final_report.md")["annual"])

    def test_the_summary_is_json_with_no_text_longer_than_its_limit(self) -> None:
        (self.folder / "facts.json").write_text(json.dumps({"company": "x" * 5000, "facts": {}}), encoding="utf-8")
        made = page_summary.summary(self.folder / "final_report.md")
        self.assertEqual(len(made["company"]), page_summary.TEXT)
        json.dumps(made, allow_nan=False)


class SummaryRouteTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), page.Page)
        cls.server.daemon_threads = True
        cls.port = cls.server.server_address[1]
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls) -> None:
        cls.server.shutdown()
        cls.server.server_close()

    def ask(self, path: str, headers: dict[str, str] | None = None) -> tuple[int, str]:
        connection = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        connection.request("GET", path, headers={"Host": f"127.0.0.1:{self.port}", **(headers or {})})
        answer = connection.getresponse()
        text = answer.read().decode("utf-8")
        connection.close()
        return answer.status, text

    def test_the_route_serves_only_a_report_the_page_may_show(self) -> None:
        root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        folder = made_up_run(root)
        (folder / "report.md").write_text("# draft\n", encoding="utf-8")
        with mock.patch.object(page, "ROOT", root), mock.patch.object(page, "OUTPUT", root / "output"):
            status, text = self.ask("/summary?path=runs/practice/EXM_made_up/final_report.md")
            self.assertEqual(status, 200)
            self.assertEqual(json.loads(text)["marks"]["correct"], 3)
            for path in ("runs/practice/EXM_made_up/report.md", "runs/practice/EXM_made_up/facts.json", "../outside.md", "",
                         "//made-up-host.invalid/share/final_report.md"):
                self.assertEqual(self.ask("/summary?path=" + path)[0], 404, path)
            self.assertEqual(self.ask("/summary")[0], 404)
            # A run that is not complete has no report to show, so it has no summary either.
            (folder / "desk_run.json").write_text(json.dumps({"status": "stopped", "final_report": "final_report.md"}), encoding="utf-8")
            self.assertEqual(self.ask("/summary?path=runs/practice/EXM_made_up/final_report.md")[0], 404)

    def test_another_website_cannot_read_a_summary(self) -> None:
        status, _ = self.ask("/summary?path=x.md", {"Origin": "http://made-up-site.invalid"})
        self.assertEqual(status, 403)

    def test_the_page_has_the_glance_section_and_asks_for_no_other_host(self) -> None:
        status, text = self.ask("/")
        self.assertEqual(status, 200)
        for needle in ('id="glance"', 'id="glance-tiles"', 'id="chart-annual"', 'id="chart-marks"', 'id="chart-timing"', 'id="glance-numbers"'):
            self.assertIn(needle, text)
        # The page is one file: no script, style sheet, font or image comes from another host.
        for needle in ("src=", "@import", "url(", "<link", "https://", "//cdn"):
            self.assertNotIn(needle, text.replace("http://www.w3.org/2000/svg", ""), needle)


@unittest.skipUnless(shutil.which("node"), "Node is needed for the page-script test")
class SummaryScriptTests(unittest.TestCase):
    def test_the_script_formats_figures_and_never_writes_them_as_markup(self) -> None:
        script = page.PAGE.split("<script>", 1)[1].split("</script>", 1)[0].replace("__NODES__", "[]")
        part = script[script.index("// ----- Report at a glance"):script.index("async function saved()")]
        self.assertNotIn("innerHTML", part)
        self.assertNotIn("insertAdjacentHTML", part)
        harness = r"""
const assert = require('node:assert/strict');
const vm = require('node:vm');
const source = require('node:fs').readFileSync(0, 'utf8');
const context = vm.createContext({});
vm.runInContext(source.slice(source.indexOf('function fixed('), source.indexOf('function tipFor(')), context);
const run = (code) => vm.runInContext(code, context);
assert.equal(run("shown(25, '%')"), '25.0%');
assert.equal(run("shown(0.25, 'ratio')"), '0.25x');
assert.equal(run("shown(14402000000, 'USD')"), '$14.40 billion');
assert.equal(run("shown(123400000000, 'USD')"), '$123.4 billion');
assert.equal(run("shown(-623000000, 'USD')"), '-$623 million');
assert.equal(run("shown(4500000, 'USD')"), '$4.5 million');
assert.equal(run("shown(999, 'USD')"), '$999');
assert.equal(run("shown(7.8, 'USD per share')"), '$7.80');
assert.equal(run("shown(-0.5, 'USD per share')"), '-$0.50');
assert.equal(run("shown(null, '%')"), 'Not stated');
assert.equal(run("shown(NaN, 'ratio')"), 'Not stated');
assert.equal(run("shown('5', 'USD')"), 'Not stated');
assert.equal(run("shown(0, '%')"), '0.0%');
assert.equal(run("duration(9.25)"), '9.3 s');
assert.equal(run("duration(26)"), '26 s');
assert.equal(run("duration(236)"), '3 min 56 s');
// The unit and the decimals are chosen after rounding, and a value that rounds to zero has no minus sign.
assert.equal(run("shown(999600000, 'USD')"), '$1.00 billion');
assert.equal(run("shown(99960000, 'USD')"), '$100 million');
assert.equal(run("shown(999999.6, 'USD')"), '$1.0 million');
assert.equal(run("shown(-0.04, '%')"), '0.0%');
assert.equal(run("shown(-0.004, 'ratio')"), '0.00x');
assert.equal(run("shown(-0.004, 'USD per share')"), '$0.00');
assert.equal(run("shown(-0.4, 'USD')"), '$0');
assert.equal(run("money(3000000, true)"), '$3.0 mm');
assert.equal(run("money(-41500000000, true)"), '-$41.50 bn');
assert.equal(run("duration(59.6)"), '1 min 0 s');
assert.equal(run("duration(119.7)"), '2 min 0 s');
assert.equal(run("duration(9.96)"), '10 s');
// A share below 100 never reads 100, and a count above zero never reads 0.
assert.equal(run("share(1999, 2000)"), '99.9%');
assert.equal(run("share(4999, 5000)"), '99.9%');
assert.equal(run("share(1, 5000)"), 'under 0.1%');
assert.equal(run("share(1, 2000)"), 'under 0.1%');
assert.equal(run("share(4, 2000)"), '0.2%');
assert.equal(run("share(242, 242)"), '100%');
assert.equal(run("share(0, 242)"), '0%');
assert.equal(run("share(1, 2)"), '50%');
assert.equal(run("clip('A very long part name indeed', 66)").length, 10);
// Small segments keep a visible width, and the widths never pass the room they share.
vm.runInContext(source.slice(source.indexOf('function segments('), source.indexOf('function marksChart(')), context);
for (const counts of [[300, 1, 1, 0], [5000, 1, 0, 0], [1, 1, 1, 1], [7, 0, 0, 0], [250, 1, 1, 1], [2, 1, 5000, 3]]) {
  const present = counts.filter((c) => c > 0).length, room = 420 - 2 * (present - 1);
  const widths = run('segments(' + JSON.stringify(counts) + ', ' + room + ', 3)');
  assert.ok(Math.abs(widths.reduce((sum, w) => sum + w, 0) - room) < 1e-6, JSON.stringify([counts, widths]));
  counts.forEach((c, i) => assert.ok(c > 0 ? widths[i] >= 3 - 1e-9 : widths[i] === 0, JSON.stringify([counts, widths])));
}
"""
        done = subprocess.run(["node", "-e", harness], input=part, capture_output=True, text=True, encoding="utf-8", timeout=60)
        self.assertEqual(done.returncode, 0, done.stderr)


if __name__ == "__main__":
    unittest.main()
