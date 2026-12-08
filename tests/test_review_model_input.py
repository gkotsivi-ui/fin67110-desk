"""The error review's model call and the input it builds. Made-up files only; no network.

On 2026-12-07 a practice run's review printed "Model review unavailable (TypeError)" and 142 notices. Three causes:
the model client named two fields the group desk's anthropic package does not know, so nothing was sent; the input
put every earlier review ahead of the run's own final report and filings and reached its size limit before them;
and each file left out or cut got a notice of its own. A group desk run's calculations were also not redone,
because the review looked for the base desk's ratios.json only.
"""
import contextlib
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import lab03_app  # noqa: E402
from desk_error_review import PACKET_BUDGET, Review, review_run  # noqa: E402
from error_review_evaluation import put  # noqa: E402


class Stream:
    """What a stream() call returns, as far as Model.send uses it."""

    def __init__(self, calls, kwargs):
        calls.append(kwargs)

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def get_final_message(self):
        text = type("Block", (), {"type": "text", "text": '{"findings": []}'})()
        usage = type("Usage", (), {"input_tokens": 1, "output_tokens": 1})()
        return type("Message", (), {"content": [text], "usage": usage, "model": "made-up-served", "stop_reason": "end_turn"})()


def client(calls, old):
    """A made-up Anthropic client. old=True names only what the older package's stream() names."""
    if old:
        def stream(*, model, max_tokens, messages, system=None, extra_headers=None, extra_body=None):
            return Stream(calls, dict(model=model, max_tokens=max_tokens, messages=messages, system=system, extra_body=extra_body))

        def beta_stream(*, model, max_tokens, messages, system=None, betas=None, extra_headers=None, extra_body=None):
            return Stream(calls, dict(model=model, max_tokens=max_tokens, messages=messages, system=system, betas=betas,
                                      extra_body=extra_body))
    else:
        def stream(*, model, max_tokens, messages, system=None, output_config=None, extra_body=None):
            return Stream(calls, dict(model=model, max_tokens=max_tokens, messages=messages, system=system,
                                      output_config=output_config, extra_body=extra_body))

        def beta_stream(*, model, max_tokens, messages, system=None, output_config=None, betas=None, fallbacks=None, extra_body=None):
            return Stream(calls, dict(model=model, max_tokens=max_tokens, messages=messages, system=system,
                                      output_config=output_config, betas=betas, fallbacks=fallbacks, extra_body=extra_body))
    messages = type("Messages", (), {"stream": staticmethod(stream)})()
    beta = type("Beta", (), {"messages": type("Messages", (), {"stream": staticmethod(beta_stream)})()})()
    return type("Client", (), {"messages": messages, "beta": beta})()


def sent(call):
    """The request fields as the API would receive them, wherever the package's call put them."""
    return {**{k: v for k, v in call.items() if k != "extra_body" and v is not None}, **(call.get("extra_body") or {})}


class TheModelCallOnEitherPackage(unittest.TestCase):
    def ask(self, model_id, old):
        calls = []
        with contextlib.redirect_stdout(io.StringIO()):
            model = lab03_app.Model("made-up-key", model_id, "medium")
            model.client = client(calls, old)
            reply = model.ask("Made-up role", "made-up instructions", {"a": 1})
        self.assertEqual(reply, {"findings": []})
        self.assertEqual(len(calls), 1)
        return calls[0]

    def test_the_older_package_gets_the_unnamed_fields_in_the_request_body(self):
        call = self.ask("claude-made-up-9", old=True)
        self.assertEqual(call["extra_body"], {"output_config": {"effort": "medium"}})
        self.assertNotIn("output_config", {k for k in call if k != "extra_body"})

    def test_a_model_with_a_fallback_sends_the_same_request_on_both_packages(self):
        model_id = sorted(lab03_app.FALLBACK_MODELS)[0]
        old, new = self.ask(model_id, old=True), self.ask(model_id, old=False)
        self.assertEqual(old["extra_body"], {"output_config": {"effort": "medium"}, "fallbacks": "default"})
        self.assertIsNone(new["extra_body"])
        self.assertEqual(sent(old), sent(new))
        self.assertEqual(sent(new)["betas"], ["server-side-fallback-2026-07-01"])

    def test_a_model_without_a_fallback_sends_the_same_request_on_both_packages(self):
        old, new = self.ask("claude-made-up-9", old=True), self.ask("claude-made-up-9", old=False)
        self.assertEqual(sent(old), sent(new))
        self.assertNotIn("fallbacks", sent(new))
        self.assertNotIn("extra_body", {k for k, v in new.items() if v is not None})

    def test_a_package_that_takes_any_field_is_called_with_the_fields_by_name(self):
        seen = []
        lab03_app.start_stream(lambda **kwargs: seen.append(kwargs), {"model": "m", "output_config": {"effort": "low"}})
        self.assertEqual(seen, [{"model": "m", "output_config": {"effort": "low"}}])


class Run(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.run = self.root / "runs/practice/EXM"
        self.run.mkdir(parents=True)
        self.history = self.root / "history"
        self.history.mkdir()
        put(self.run, "facts.json", {"company": "Example", "ticker": "EXM", "facts": {}})

    def lines(self, word, count, width=60):
        return "".join(f"{word} line {i} " + "x" * width + "\n" for i in range(count))

    def group_run(self):
        """The files a group desk run saves, at made-up sizes that together pass the old limit many times."""
        put(self.run, "final_report.md", self.lines("final", 900))
        put(self.run, "verified_report.md", self.lines("verified", 800))
        put(self.run, "report.md", self.lines("team", 300))
        put(self.run, "calculated_facts.json", {"metrics": {}})
        put(self.run, "10-K.txt", self.lines("annual revenue", 3000))
        put(self.run, "10-Q.txt", self.lines("quarterly revenue", 1500))
        put(self.run, "earnings_release_Ex99-1.txt", self.lines("release", 300, 10))
        for i in range(40):
            put(self.run, f"hook/{i:03d}.json", {"record": i, "note": "h" * 9000})
        for role in ("Made_Up_Role_1", "Made_Up_Role_2"):
            put(self.run, f"nodes/{role}/raw_responses.json", [{"role": role, "text": "n" * 20000}])
        for i in range(12):
            put(self.history, f"OLD_{i}/Error Documentation Made-up, {i}.md", self.lines(f"### Error {i}", 400))

    def packet(self):
        review = Review(self.run, self.history)
        review.deterministic()
        before = len(review.limits)
        packet = review.packet()
        return review, packet, review.limits[before:]


class WhatTheModelIsGivenFirst(Run):
    def test_the_final_report_the_numbers_and_the_filings_are_in_the_input(self):
        self.group_run()
        review, packet, _ = self.packet()
        paths = [d["path"] for d in packet["documents"]]
        for name in ("final_report.md", "calculated_facts.json", "facts.json", "10-K.txt", "10-Q.txt",
                     "earnings_release_Ex99-1.txt"):
            self.assertIn("run/" + name, paths)
        # They come before every earlier review and every hook record.
        last_needed = max(paths.index("run/" + n) for n in ("final_report.md", "10-K.txt", "10-Q.txt", "earnings_release_Ex99-1.txt"))
        others = [i for i, p in enumerate(paths) if p.startswith(("history/", "run/hook/", "run/nodes/"))]
        self.assertTrue(all(i > last_needed for i in others))

    def test_the_final_report_and_a_short_release_are_given_whole(self):
        self.group_run()
        review, packet, _ = self.packet()
        by_path = {d["path"]: d["lines"] for d in packet["documents"]}
        for name in ("final_report.md", "earnings_release_Ex99-1.txt"):
            self.assertEqual(len(by_path["run/" + name]), len(review.texts["run/" + name]))
        self.assertEqual([row["line"] for row in by_path["run/final_report.md"]][:3], [1, 2, 3])

    def test_the_input_stays_inside_its_size_limit(self):
        self.group_run()
        _, packet, _ = self.packet()
        self.assertLessEqual(sum(len(r["text"]) + 30 for d in packet["documents"] for r in d["lines"]), PACKET_BUDGET)

    def test_a_base_desk_run_still_gets_its_report_first(self):
        put(self.run, "report.md", "# Example\nRun time: made-up\n")
        put(self.run, "10K_made-up.txt", "annual revenue line\n")
        put(self.history, "past.md", "### Error made-up\n")
        _, packet, _ = self.packet()
        paths = [d["path"] for d in packet["documents"]]
        self.assertEqual(paths[0], "run/report.md")
        self.assertLess(paths.index("run/10K_made-up.txt"), paths.index("history/past.md"))

    def test_an_earlier_review_kept_under_two_names_is_sent_once(self):
        put(self.history, "OLD_1/Error Documentation Made-up, 1.md", "### Error made-up\nits text\n")
        review, packet, notices = self.packet()
        self.assertIn("history/Error Documentation Made-up, 1.md", review.texts)  # the earlier name still resolves
        self.assertEqual(sum(d["path"].startswith("history/") for d in packet["documents"]), 1)
        self.assertFalse(any("two names" in n for n in notices))

    def test_a_filing_saved_in_a_second_place_is_sent_once_and_named(self):
        put(self.run, "10-K.txt", "annual revenue line\n")
        put(self.run, "nodes/Made_Up_Role_1/10-K.txt", "annual revenue line\n")
        _, packet, notices = self.packet()
        self.assertEqual(sum(d["path"].endswith("10-K.txt") for d in packet["documents"]), 1)
        self.assertEqual(sum("two names" in n for n in notices), 1)


class OneNoticeForEachKindOfGap(Run):
    def test_many_files_left_out_make_one_notice_that_counts_them(self):
        self.group_run()
        review, packet, notices = self.packet()
        left = [n for n in notices if "leaves out" in n]
        self.assertEqual(len(left), 1)
        self.assertLessEqual(len(notices), 4)
        sent_paths = {d["path"] for d in packet["documents"]}
        missing_hooks = sum(1 for k in review.texts if k.startswith("run/hook/") and k not in sent_paths)
        self.assertGreater(missing_hooks, 1)
        self.assertIn(f"run/hook/ ({missing_hooks} files)", left[0])

    def test_every_file_is_sent_or_covered_by_a_notice(self):
        self.group_run()
        review, packet, notices = self.packet()
        whole = {d["path"] for d in packet["documents"] if len(d["lines"]) == len(review.texts[d["path"]])}
        text = " ".join(notices)
        partly = 0
        for key in review.texts:
            if key in whole or key in review.aliases:
                continue
            partly += 1
            # A top-level file by its own name; a file in a folder by the folder and its count, as named() writes it.
            token = key if key.count("/") == 1 else key.rsplit("/", 1)[0] + "/ ("
            self.assertIn(token, text, key)
        self.assertGreater(partly, 40)
        for name in ("run/verified_report.md", "run/report.md"):
            self.assertNotIn(name, whole)
            self.assertIn(name, text)

    def test_a_long_filing_that_is_windowed_and_then_cut_is_named_in_both_notices(self):
        put(self.run, "10-K.txt", "".join(("revenue " if i % 10 == 0 else "other ") + f"line {i} " + "x" * 60 + "\n" for i in range(9000)))
        _, packet, notices = self.packet()
        sent = [row["line"] for d in packet["documents"] if d["path"] == "run/10-K.txt" for row in d["lines"]]
        self.assertTrue(any(b - a > 1 for a, b in zip(sent, sent[1:])))  # lines between windows were skipped
        self.assertLess(sent[-1], 9000)                                  # and the file was cut
        self.assertEqual(sum("selected windows" in n and "run/10-K.txt" in n for n in notices), 1)
        self.assertEqual(sum("stops at the file size limit" in n and "run/10-K.txt" in n for n in notices), 1)

    def test_a_copy_of_a_text_that_was_left_out_is_left_out_too_and_not_called_sent(self):
        self.group_run()
        big = [{"text": "same made-up text " * 1500}]
        put(self.run, "hook/zz8.json", big)
        put(self.run, "hook/zz9.json", big)
        _, packet, notices = self.packet()
        paths = {d["path"] for d in packet["documents"]}
        self.assertFalse({"run/hook/zz8.json", "run/hook/zz9.json"} & paths)
        self.assertFalse(any("two names" in n for n in notices))
        left = next(n for n in notices if "leaves out" in n)
        missing_hooks = sum(1 for i in range(40) if f"run/hook/{i:03d}.json" not in paths) + 2
        self.assertIn(f"run/hook/ ({missing_hooks} files)", left)

    def test_two_empty_files_are_not_one_text(self):
        put(self.run, "run.log", "")
        put(self.run, "stderr.log", "")
        _, packet, notices = self.packet()
        self.assertEqual(sum(d["path"] in {"run/run.log", "run/stderr.log"} for d in packet["documents"]), 2)
        self.assertEqual(notices, [])

    def test_an_earlier_review_at_the_top_is_sent_beside_one_of_the_same_name_in_a_folder(self):
        put(self.history, "AAA_1/Error Documentation Made-up, 1.md", "### Error in the folder\n")
        put(self.history, "Error Documentation Made-up, 1.md", "### Error at the top\nits own text\n")
        review, packet, _ = self.packet()
        sent = {d["path"]: [row["text"] for row in d["lines"]] for d in packet["documents"]}
        self.assertEqual(sent["history/Error Documentation Made-up, 1.md"], ["### Error at the top", "its own text"])
        self.assertEqual(sent["history/AAA_1/Error Documentation Made-up, 1.md"], ["### Error in the folder"])

    def test_a_run_that_fits_has_no_notice_about_the_input(self):
        put(self.run, "final_report.md", "# Example\nA short report.\n")
        _, _, notices = self.packet()
        self.assertEqual(notices, [])


class AFailedModelCall(Run):
    def test_the_fallback_report_has_no_notices_about_an_input_no_model_read(self):
        self.group_run()

        class Model:
            def ask(self, *args):
                raise TypeError("made-up client failure")
        result = review_run(self.run, self.history, 1, True, self.root, model=Model(), allow_model_failure=True)
        self.assertEqual(sum("Model review unavailable (TypeError)" in n for n in result["limits"]), 1)
        self.assertFalse(any(n.startswith("Model input") for n in result["limits"]))


class CalculationsOfAGroupDeskRun(Run):
    def metrics(self, **changes):
        metrics = {"made_up_margin": {"formula": "25 / 200", "value": 12.5, "unit": "%"},
                   "made_up_flow": {"formula": "1,000 - 400", "value": 600, "unit": "USD"},
                   "left_out": {"formula": None, "value": None, "unit": "%"}}
        metrics.update(changes)
        put(self.run, "calculated_facts.json", {"metrics": metrics})
        review = Review(self.run, self.history)
        review.deterministic()
        return review, next(c for c in review.checks if c["stage"] == "Calculations")

    def test_each_saved_metric_is_redone_from_its_printed_formula(self):
        review, check = self.metrics()
        self.assertEqual(check["result"], "checked")
        self.assertIn("2 calculated metrics", check["detail"])
        self.assertFalse([f for f in review.findings if f["rule"] == "calculated-metric"])

    def test_a_value_that_differs_from_its_formula_is_a_confirmed_finding_with_a_line(self):
        review, check = self.metrics(made_up_flow={"formula": "1,000 - 400", "value": 650, "unit": "USD"})
        hits = [f for f in review.findings if f["rule"] == "calculated-metric"]
        self.assertEqual(len(hits), 1)
        self.assertEqual(hits[0]["status"], "confirmed")
        self.assertEqual((hits[0]["observed"], hits[0]["expected"]), ("650.0", "600"))
        self.assertTrue(all(review.valid_ref(ref) for ref in hits[0]["evidence"]))
        self.assertIn("2 calculated metrics", check["detail"])

    def test_a_value_with_no_formula_is_a_limit_and_not_a_finding(self):
        review, check = self.metrics(made_up_flow={"formula": "", "value": 600, "unit": "USD"})
        self.assertFalse([f for f in review.findings if f["rule"] == "calculated-metric"])
        self.assertTrue(any("made_up_flow" in n for n in review.limits))
        self.assertIn("1 calculated metrics", check["detail"])

    def test_a_formula_that_is_not_text_is_a_limit_and_the_review_goes_on(self):
        for formula in (12, ["1 + 1"], "(" * 3000 + "1" + ")" * 3000, "1 / 0", "not arithmetic"):
            review, check = self.metrics(made_up_flow={"formula": formula, "value": 600, "unit": "USD"})
            self.assertEqual(check["result"], "checked")
            self.assertIn("1 calculated metrics", check["detail"])
            self.assertTrue(any("made_up_flow" in n for n in review.limits), formula if not isinstance(formula, str) else formula[:20])

    def test_the_hook_refuses_the_same_file_by_the_same_rule(self):
        import desk_hook
        path = self.run / "calculated_facts.json"
        self.metrics()
        desk_hook.check_calculations(self.run, path)
        self.metrics(made_up_flow={"formula": "1,000 - 400", "value": 650, "unit": "USD"})
        with self.assertRaisesRegex(ValueError, "made_up_flow"):
            desk_hook.check_calculations(self.run, path)

    def test_a_run_with_neither_file_is_not_checked(self):
        review = Review(self.run, self.history)
        review.deterministic()
        check = next(c for c in review.checks if c["stage"] == "Calculations")
        self.assertEqual(check["result"], "not checked")

    def test_a_base_desk_run_is_still_checked_from_its_ratios(self):
        put(self.run, "ratios.json", [])
        put(self.run, "calculated_facts.json", {"metrics": {"made_up": {"formula": "1 + 1", "value": 3, "unit": "USD"}}})
        review = Review(self.run, self.history)
        review.deterministic()
        check = next(c for c in review.checks if c["stage"] == "Calculations")
        self.assertIn("ratios recomputed", check["detail"])


if __name__ == "__main__":
    unittest.main()
