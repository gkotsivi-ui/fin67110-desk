"""Offline tests of what the page tells a reader when a run stops, on made-up output.

A stopped run is explained in three plain sentences: what happened, what is kept, and what to do next. The
explanation is chosen by the part the desk names and the error text it prints. The desk's own lines stay
available as technical details. Nothing here changes when or whether a run stops.
"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import page  # noqa: E402
import stop_messages  # noqa: E402

SAVED = "Saved run: /made/up/place/runs/practice/EXM_2026-01-02_03-04-05.000001"


def stopped(part: str, error: str, saved: bool = True, extra: tuple[str, ...] = ()) -> list[str]:
    """The lines the desk prints when a part fails."""
    return ["Part starting: inputs", "Part inputs: 0.100 seconds", f"Part starting: {part}", f"Error: Part {part} failed: {error}",
            f"Part {part}: 1.000 seconds", *extra, *([SAVED] if saved else []), f"Error: {error}"]


# One row for each stop the page explains: the part, the error text as the desk prints it, the stop's key.
STOPS = (
    ("team", "Error code: 400 - {'type': 'error', 'error': {'type': 'invalid_request_error', 'message': 'Your credit balance is too low to access the API.'}}", "credit"),
    ("team", "Error code: 429 - You exceeded your current quota, please check your plan. insufficient_quota", "credit"),
    ("team", "Error code: 401 - {'type': 'error', 'error': {'type': 'authentication_error', 'message': 'invalid x-api-key'}}", "key"),
    ("team", "Error code: 529 - {'type': 'error', 'error': {'type': 'overloaded_error', 'message': 'Overloaded'}}", "busy"),
    ("team", "Error code: 429 - rate_limit_error", "busy"),
    ("inputs", "403 Client Error: Forbidden for url: https://www.sec.gov/made-up", "sec"),
    ("team", "Connection error.", "connection"),
    ("inputs", "The read operation timed out", "connection"),
    ("team", "nodes/Verifier_1/output.json:1: Verifier rejected a claim: 99.6 [made-up.txt:L5]", "verifier"),
    ("team", "calculated_facts.json:1: Calculated fact differs from its input arithmetic: made_up_metric", "arithmetic"),
    ("team", "Role claims still fail after repairs: - c34: value must be a complete amount and unit copied from the cited line.", "role"),
    ("team", "nodes/Strategy_Manager_1/output.json:1: Overview must select the latest saved draft of Research Analyst", "role"),
    ("worksheet", "Spinoff worksheet, EXM.md:21: Number has no supported source or calculation: 0.1", "worksheet_source"),
    ("worksheet", "Spinoff worksheet, EXM.md:48: Purchase fraction does not match its source or printed inputs", "worksheet_source"),
    ("worksheet", "worksheet judgment failed: Extra data: line 5 column 1 (char 1847)", "part"),
    ("seeker", "The latest seeker report has no ranked ticker", "no_pick"),
    ("pick", "Selected ticker is invalid", "ticker"),
    ("final report", "something this page has no rule for", "part"),
)


class StopMessageTests(unittest.TestCase):
    def test_each_known_stop_has_its_own_explanation(self) -> None:
        for part, error, key in STOPS:
            with self.subTest(error=error[:60]):
                self.assertEqual(stop_messages.explain(stopped(part, error), 1)["key"], key)

    def test_an_explanation_has_three_plain_sentences_and_no_code(self) -> None:
        cases = [(stopped(part, error), 1) for part, error, _ in STOPS]
        cases += [(["Traceback (most recent call last):", '  File "made_up.py", line 1, in <module>', "KeyError: 'made_up'"], 1),
                  (["Stopped in part team.", SAVED, "Stopped."], 130), (["Part starting: inputs"], 0), ([], None)]
        for lines, code in cases:
            made = stop_messages.explain(lines, code)
            with self.subTest(key=made["key"], lines=lines[-1:] if lines else ""):
                for field in ("title", "what", "kept", "next"):
                    self.assertTrue(made[field].strip(), field)
                    for word in ("exit code", "Traceback", "Error:", "Exception", "KeyError", "ValueError", ".json", ".py", "{", "nodes/", "c34"):
                        self.assertNotIn(word, made[field], field)
                for field in ("what", "kept", "next"):
                    self.assertTrue(made[field].endswith("."), made[field])

    def test_the_desks_own_lines_stay_in_the_technical_details(self) -> None:
        lines = stopped("team", "nodes/Verifier_1/output.json:1: Verifier rejected a claim: 99.6 [made-up.txt:L5]")
        made = stop_messages.explain(lines, 1)
        self.assertIn("Exit code 1", made["detail"])
        self.assertIn("Error: Part team failed: nodes/Verifier_1/output.json:1: Verifier rejected a claim: 99.6 [made-up.txt:L5]", made["detail"])

    def test_the_part_is_named_in_words_a_reader_knows(self) -> None:
        self.assertIn("the analyst team", stop_messages.explain(stopped("team", "no rule for this"), 1)["what"])
        self.assertIn("the worksheet", stop_messages.explain(stopped("worksheet", "no rule for this"), 1)["what"])
        self.assertIn("a part named mystery", stop_messages.explain(stopped("mystery", "no rule for this"), 1)["what"])

    def test_what_is_kept_names_the_run_folder_and_never_the_path_above_it(self) -> None:
        kept = stop_messages.explain(stopped("team", "Connection error."), 1)["kept"]
        self.assertIn("runs/practice/EXM_2026-01-02_03-04-05.000001", kept)
        self.assertNotIn("/made/up/place", kept)
        windows = stop_messages.explain(["Saved run: C:\\made\\up\\runs\\live\\EXM_1", "Error: Connection error."], 1)["kept"]
        self.assertIn("runs/live/EXM_1", windows)
        self.assertNotIn("C:", windows)
        self.assertIn("did not report", stop_messages.explain(stopped("pick", "Selected ticker is invalid", saved=False), 1)["kept"])

    def test_a_run_that_can_be_finished_without_the_team_says_so(self) -> None:
        resume = "The team report is finished and checked. To finish this run without running the team again: python desk.py --resume runs/practice/EXM_1"
        made = stop_messages.explain(stopped("worksheet", "worksheet judgment failed: Extra data", extra=(resume,)), 1)
        self.assertIn("without running the team again", made["next"])
        self.assertIn("python desk.py --resume runs/practice/EXM_1", made["detail"])
        self.assertNotIn("without running the team again", stop_messages.explain(stopped("team", "Connection error."), 1)["next"])

    def test_a_run_a_person_stopped_is_not_called_a_failure(self) -> None:
        for lines, code in ((["Part starting: team", "Stopped in part team.", SAVED, "Stopped."], 130), (["Stopped."], 130), (["Part starting: team"], -15)):
            with self.subTest(code=code):
                made = stop_messages.explain(lines, code)
                self.assertEqual(made["key"], "stopped" if code == 130 else "unknown")
        self.assertEqual(stop_messages.explain(["Stopped."], 130)["title"], "The run was stopped")

    def test_an_error_this_page_has_no_rule_for_gets_one_general_explanation(self) -> None:
        crash = ["Part starting: team", "Traceback (most recent call last):", '  File "made_up.py", line 1, in <module>', "KeyError: 'credit balance is too low'"]
        made = stop_messages.explain(crash, 1)
        self.assertEqual(made["key"], "unknown")  # a rule reads only the line the desk prints as its error
        self.assertIn("KeyError", made["detail"])
        self.assertEqual(stop_messages.explain(["Error: something with no part and no rule"], 1)["key"], "unknown")

    def test_an_error_before_any_part_is_still_read(self) -> None:
        self.assertEqual(stop_messages.explain(["Error: Invalid ticker"], 1)["key"], "ticker")

    def test_a_run_that_ends_cleanly_with_no_report_is_explained(self) -> None:
        self.assertEqual(stop_messages.explain(["Part starting: inputs", SAVED], 0)["key"], "no_report")

    def test_the_last_error_the_desk_named_a_part_for_is_the_one_read(self) -> None:
        lines = ["Error: Part team failed: Connection error.", "Error: Part team failed: Verifier rejected a claim: 5 [made-up.txt:L1]", "Error: Verifier rejected a claim: 5 [made-up.txt:L1]"]
        self.assertEqual(stop_messages.explain(lines, 1)["key"], "verifier")

    def test_a_replayed_part_is_read_the_same_way(self) -> None:
        made = stop_messages.explain(["Error: Replay part worksheet failed: Number has no supported source or calculation: 0.1"], 1)
        self.assertEqual(made["key"], "worksheet_source")

    def test_long_output_does_not_make_a_long_explanation(self) -> None:
        made = stop_messages.explain(["x" * 100000] * 50 + ["Error: " + "y" * 100000], 1)
        self.assertLessEqual(len(made["detail"]), stop_messages.DETAIL)
        self.assertEqual(made["key"], "unknown")


class StopOnThePageTests(unittest.TestCase):
    def test_the_end_of_a_stopped_run_carries_its_explanation(self) -> None:
        run = SimpleNamespace(code=1, verified="", lines=stopped("team", "Connection error."), review=None, review_error="")
        end = page.end_event(run)
        self.assertEqual(end["code"], 1)
        self.assertEqual(end["stop"]["key"], "connection")
        self.assertEqual(end["verified"], "")

    def test_the_end_of_a_finished_run_carries_none(self) -> None:
        run = SimpleNamespace(code=0, verified="", lines=["Part starting: inputs"], review=None, review_error="")
        self.assertEqual(page.end_event(run)["stop"]["key"], "no_report")
        self.assertNotIn("stop", page.end_event(SimpleNamespace(code=0, verified="runs/practice/EXM_1/final_report.md", lines=[], review=object(), review_error="")))

    def test_the_page_has_a_place_for_the_explanation_and_shows_no_exit_code(self) -> None:
        text = page.PAGE
        for needle in ('id="stop-note"', 'id="stop-title"', 'id="stop-what"', 'id="stop-kept"', 'id="stop-next"', 'id="stop-detail"', "Technical details"):
            self.assertIn(needle, text)
        script = text.split("<script>", 1)[1].split("</script>", 1)[0]
        self.assertNotIn("exit code", script)
        self.assertNotIn("Its last lines", script)

    def test_a_message_of_the_page_names_no_python_error_class(self) -> None:
        source = (ROOT / "page.py").read_text(encoding="utf-8")
        self.assertNotIn("type(exc).__name__", source)


if __name__ == "__main__":
    unittest.main()
