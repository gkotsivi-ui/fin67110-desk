"""The preflight before the talk or a live run: python check_pipeline.py --online

Until 2026-11-30 the only setup check asked no one: the page said "Desk setup passed the local checks" while the
model key had no credit, and a run found out at its first role call, a minute in (audit findings L7-11, L7-14).
The preflight asks each source once: SEC EDGAR with SEC_USER_AGENT, the model provider for at most one output token
with API_KEY and MODEL, and LSEG for about 20 seconds unless .env names a closes file. It prints one line for each
check, never a value, and a last line that says ready or not ready. Here every request, model call and LSEG check
is a stand-in: nothing leaves this computer. The key, name and email are made up; the key is built from pieces, so
this file holds no string shaped like a key.
Run from the repository folder: python -m unittest discover -s tests
"""
from __future__ import annotations

import contextlib
import io
import os
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest.mock import patch

import requests

import check_lseg
import check_pipeline
import model_calls

KEY = "sk-" + "ant-" + "a1B2c3D4" * 5
AGENT = "Pat Example pat.example@school.example"
GOOD = {"SEC_USER_AGENT": AGENT, "API_KEY": KEY, "MODEL": "anthropic/a-made-up-model"}
LSEG_OK = {"ok": True, "stage": "desktop_session", "message": "LSEG 2.1.1 and timezone imports passed."}
LSEG_DOWN = {"ok": False, "stage": "desktop_session", "message": "Desktop connection failed. Open Workspace, sign in, and check your local App Key and access."}


class Answer:
    """A stand-in for SEC EDGAR's answer."""

    def __init__(self, status: int) -> None:
        self.status_code = status

    def close(self) -> None:
        pass


class ProviderError(Exception):
    """A stand-in for a provider's refusal: a status and words, as the providers' errors carry them."""

    def __init__(self, message: str, status: int | None = None) -> None:
        super().__init__(message)
        self.status_code = status


class Preflight(unittest.TestCase):
    def preflight(self, settings: dict | None = None, sec: object = 200, model: object = "ok", lseg: dict = LSEG_OK) -> tuple[int, str]:
        """check_pipeline.py --online with stand-ins: sec is a status or an error; model is a reply, an error, or a
        function that stands in for the call."""
        self.sec = patch("requests.get", side_effect=sec if isinstance(sec, Exception) else None,
                         return_value=None if isinstance(sec, Exception) else Answer(sec)).start()
        acts = isinstance(model, Exception) or callable(model)
        self.model = patch.object(model_calls, "one_token_call", side_effect=model if acts else None,
                                  return_value=None if acts else model).start()
        self.lseg = patch.object(check_lseg, "check", return_value=lseg).start()
        self.addCleanup(patch.stopall)
        out = io.StringIO()
        with patch.object(check_pipeline, "read_settings", return_value=dict(GOOD if settings is None else settings)), \
                contextlib.redirect_stdout(out):
            code = check_pipeline.main(["--online"])
        text = out.getvalue()
        for secret in (KEY, AGENT, "pat.example@school.example"):
            self.assertNotIn(secret, text)
        return code, text

    def test_everything_answers_and_the_desk_is_ready(self) -> None:
        code, text = self.preflight()
        lines = text.strip().splitlines()
        self.assertEqual(code, 0, text)
        self.assertEqual(lines[1:], [
            "ok    SEC_USER_AGENT, API_KEY and MODEL are set, and the key and the model are of one provider.",
            "ok    SEC EDGAR answers with SEC_USER_AGENT.",
            "ok    The model key is accepted and has credit: MODEL answered a one-token request.",
            "ok    LSEG answers: a Workspace session opened and closed, and no price was asked.",
            "ready: the desk can run live now.",
        ])
        self.assertTrue(lines[0].startswith("ok    Python 3."), lines[0])
        # One request to SEC EDGAR, with the User-Agent; one model call; one LSEG session check.
        self.sec.assert_called_once()
        self.assertEqual(self.sec.call_args.args[0], "https://www.sec.gov/files/company_tickers.json")
        self.assertEqual(self.sec.call_args.kwargs["headers"], {"User-Agent": AGENT})
        self.model.assert_called_once()
        self.assertEqual(self.model.call_args.args[:2], ("anthropic/a-made-up-model", KEY))
        self.assertTrue(self.lseg.call_args.kwargs["session"])

    def test_a_key_without_credit_is_not_ready(self) -> None:
        code, text = self.preflight(model=ProviderError("Your credit balance is too low to access the API.", 400))
        self.assertEqual(code, 1)
        self.assertIn("FIX   The model key has no credit: add credit to the account that API_KEY belongs to", text)
        self.assertTrue(text.strip().endswith("not ready: fix each FIX line above, then run python check_pipeline.py --online again."))

    def test_each_refusal_of_the_model_provider_is_said_in_plain_words(self) -> None:
        cases = {
            ProviderError("invalid x-api-key", 401): "FIX   The model provider refused API_KEY (HTTP 401): paste a valid key.",
            ProviderError("model not found", 404): "FIX   The model provider does not know MODEL, or API_KEY cannot use it (HTTP 404).",
            ProviderError("rate limited", 429): "FIX   The model provider is limiting API_KEY (HTTP 429): wait a minute and run this check again.",
            ConnectionError("no route"): "FIX   The model provider did not answer (ConnectionError): check the network, then run this check again.",
            model_calls.TimeLimitPassed("late"): "FIX   The model provider did not answer in 60 seconds: run this check again.",
            ProviderError("something else", 400): "FIX   The model call failed (ProviderError, HTTP 400).",
        }
        for error, line in cases.items():
            with self.subTest(error=type(error).__name__):
                code, text = self.preflight(model=error)
                self.assertEqual(code, 1)
                self.assertIn(line, text)

    def test_an_empty_answer_is_still_an_answer(self) -> None:
        # A model that spends its one token thinking answers with no text: the key was still accepted.
        class EmptyLLMResponseError(ValueError):
            pass
        code, text = self.preflight(model=EmptyLLMResponseError("no content"))
        self.assertEqual(code, 0, text)

    def test_sec_edgar_refusing_the_user_agent_is_not_ready(self) -> None:
        code, text = self.preflight(sec=403)
        self.assertEqual(code, 1)
        self.assertIn("FIX   SEC EDGAR refused SEC_USER_AGENT (HTTP 403): write your own name and email in it, in .env.", text)

    def test_sec_edgar_not_answering_is_not_ready(self) -> None:
        code, text = self.preflight(sec=requests.ConnectionError("no network"))
        self.assertEqual(code, 1)
        self.assertIn("FIX   SEC EDGAR did not answer (ConnectionError): check this computer's network.", text)

    def test_lseg_not_reachable_is_a_note_and_the_desk_is_still_ready(self) -> None:
        code, text = self.preflight(lseg=LSEG_DOWN)
        self.assertEqual(code, 0, text)
        self.assertIn("note  LSEG not reachable: closes will be 'not available'. Desktop connection failed.", text)
        code, text = self.preflight(lseg={"ok": False, "stage": "timeout", "message": "Worker exceeded 45 seconds."})
        self.assertIn("note  LSEG not reachable: closes will be 'not available'. It did not answer in 20 seconds.", text)

    def test_a_closes_file_named_in_env_replaces_lseg(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            closes = Path(folder) / "closes.csv"
            closes.write_text("ticker,date,close\n", encoding="utf-8")
            code, text = self.preflight(settings={**GOOD, "LSEG_CLOSES_FILE": str(closes)})
            self.assertEqual(code, 0, text)
            self.assertIn("ok    Closes come from the file that LSEG_CLOSES_FILE names; LSEG is not asked.", text)
            self.lseg.assert_not_called()
            self.assertNotIn(folder, text)
            code, text = self.preflight(settings={**GOOD, "LSEG_CLOSES_FILE": str(Path(folder) / "gone.csv")})
            self.assertIn("note  LSEG_CLOSES_FILE names a file that is not there: closes will be 'not available'.", text)

    def test_lseg_is_given_about_20_seconds_and_no_more(self) -> None:
        self.preflight()
        runner = self.lseg.call_args.kwargs["runner"]
        with patch("subprocess.run") as run:
            runner(["a-python", "-c", "probe"], cwd=".", timeout=45)
        self.assertEqual(run.call_args.kwargs["timeout"], 20)

    def test_a_setting_that_is_wrong_skips_the_request_that_needs_it(self) -> None:
        code, text = self.preflight(settings={**GOOD, "API_KEY": ""})
        self.assertEqual(code, 1)
        self.assertIn("FIX   API_KEY in .env is empty", text)
        self.assertIn("FIX   The model provider was not asked: fix API_KEY and MODEL first.", text)
        self.model.assert_not_called()
        self.sec.assert_called_once()

    def test_an_old_python_is_not_ready(self) -> None:
        with patch.object(sys, "version_info", (3, 9, 18, "final", 0)):
            code, text = self.preflight()
        self.assertEqual(code, 1)
        self.assertIn("FIX   Python 3.9: use the group's Python 3.13 .venv-desk environment.", text)

    def test_the_model_check_stores_nothing_that_stays(self) -> None:
        seen = {}

        def call(*args):
            seen["folder"] = os.environ["CREWAI_STORAGE_DIR"]
            seen["there"] = Path(seen["folder"]).is_dir()
            return "ok"
        before = os.environ.get("CREWAI_STORAGE_DIR")
        code, text = self.preflight(model=call)
        self.assertEqual(code, 0, text)
        # The framework's storage was a temporary folder while the call ran, and it is gone.
        self.assertTrue(seen["there"])
        self.assertFalse(Path(seen["folder"]).exists())
        self.assertEqual(os.environ.get("CREWAI_STORAGE_DIR"), before)

    def test_the_help_says_what_the_model_request_costs(self) -> None:
        out = io.StringIO()
        with contextlib.redirect_stdout(out), self.assertRaises(SystemExit):
            check_pipeline.main(["--help"])
        self.assertIn("fraction of a cent", " ".join(out.getvalue().split()))

    def test_the_default_check_still_asks_no_one(self) -> None:
        with patch("requests.get", side_effect=AssertionError("SEC EDGAR was asked")), \
                patch.object(model_calls, "one_token_call", side_effect=AssertionError("the model was asked")), \
                patch.object(check_lseg, "check", return_value=LSEG_OK) as lseg, contextlib.redirect_stdout(io.StringIO()):
            check_pipeline.main([])
        self.assertFalse(lseg.call_args.kwargs.get("session", False))


class OneTokenCall(unittest.TestCase):
    """model_calls.one_token_call builds the agent team's client (CrewAI's LLM) as the team does, with one token."""

    def test_the_client_is_built_as_the_team_builds_it(self) -> None:
        built = []

        class LLM:
            def __init__(self, **arguments):
                built.append(arguments)

            def call(self, messages):
                built.append(messages)
                return "ok"
        with patch.dict(sys.modules, {"crewai": types.SimpleNamespace(LLM=LLM)}):
            self.assertEqual(model_calls.one_token_call("anthropic/a-made-up-model", KEY), "ok")
            model_calls.one_token_call("a-model", KEY, "http://127.0.0.1:9", seconds=5)
        self.assertEqual(built[0], {"model": "anthropic/a-made-up-model", "api_key": KEY, "timeout": 60, "max_tokens": 1})
        self.assertEqual(built[1], [{"role": "user", "content": "Reply with the word ok."}])
        self.assertEqual(built[2], {"model": "a-model", "api_key": KEY, "timeout": 5, "max_tokens": 1,
                                    "base_url": "http://127.0.0.1:9", "custom_openai": True})


if __name__ == "__main__":
    unittest.main()
