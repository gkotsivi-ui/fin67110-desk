"""Offline tests of check_env.py's LSEG line: with LSEG_APP_KEY set, is there a Python here that can read LSEG?

Every setting is made up. No request is made, no .env is read and no LSEG worker is started: the check of the
separate LSEG environment (check_lseg.check) is replaced by a stand-in that answers as that check does.

Run from the repository folder: python -m unittest discover -s tests
"""

from __future__ import annotations

import contextlib
import importlib.metadata
import io
import os
import runpy
import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import check_lseg  # noqa: E402
import lab02_desk  # noqa: E402

APP_KEY = "made-up-app-key-" + "0" * 24
SETTINGS = {"SEC_USER_AGENT": "Pat Example pat.example@school.example", "API_KEY": "AIza" + "x" * 35,
            "MODEL": "gemini/gemini-made-up"}
# The terminal's own values are emptied, so that a test reads only the made-up settings.
EMPTY = {name: "" for name in ("SEC_USER_AGENT", "API_KEY", "ANTHROPIC_API_KEY", "MODEL", "LSEG_APP_KEY", "LSEG_PYTHON",
                               "CLOSES_FILE", "FINANCIAL_DATASETS_API_KEY")}
# What check_lseg.check answers: its own words, copied from check_lseg.py.
READY = {"ok": True, "stage": "imports",
         "message": "LSEG 2.1.1 and timezone imports passed. Session not tested; use --session with Workspace open."}
NOT_READY = (
    {"ok": False, "stage": "interpreter", "message": "Selected interpreter is missing. Create .venv-lseg or correct LSEG_PYTHON."},
    {"ok": False, "stage": "library_import", "message": "Import/timezone check failed. Install requirements-lseg.txt."},
    {"ok": False, "stage": "version", "message": "Install the pinned requirements-lseg.txt version."},
    {"ok": False, "stage": "worker", "message": "Worker failed. Reinstall requirements-lseg.txt."},
    {"ok": False, "stage": "timeout", "message": "Worker exceeded 45 seconds. Check Workspace and local setup."},
)


def run(settings: dict[str, str], *, library: str | None, separate: dict | None = None) -> tuple[str, int, mock.Mock]:
    """check_env.py --offline on made-up settings: what it printed, its exit code, and the stand-in for the separate
    environment's check. library is the lseg-data version this Python holds, or None when it holds none."""
    def version(name: str) -> str:
        if name != "lseg-data":
            return "0.0.0"  # the desk's own packages count as installed: these tests are about one line
        if library is None:
            raise importlib.metadata.PackageNotFoundError(name)
        return library

    check = mock.Mock(return_value=separate)
    printed, code = io.StringIO(), 0
    with mock.patch.dict(os.environ, EMPTY), mock.patch.object(lab02_desk, "env_path", return_value=Path("synthetic.env")), \
            mock.patch.object(lab02_desk, "load_dotenv", return_value=settings), \
            mock.patch.object(importlib.metadata, "version", side_effect=version), \
            mock.patch.object(check_lseg, "check", check), \
            mock.patch("sys.argv", ["check_env.py", "--offline"]), contextlib.redirect_stdout(printed):
        try:
            runpy.run_path(str(ROOT / "check_env.py"), run_name="__main__")
        except SystemExit as stop:
            code = int(stop.code or 0)
    return printed.getvalue(), code, check


def lines(text: str, start: str) -> list[str]:
    return [line for line in text.splitlines() if line.startswith(start)]


class LsegLine(unittest.TestCase):
    WITH_KEY = {**SETTINGS, "LSEG_APP_KEY": APP_KEY}

    def test_the_library_in_this_python_passes_and_no_other_python_is_asked(self) -> None:
        text, code, check = run(self.WITH_KEY, library="2.1.1")
        self.assertEqual(code, 0, text)
        self.assertEqual(lines(text, "FIX"), [])
        self.assertIn("ok    LSEG_APP_KEY: set, and lseg-data 2.1.1 is installed.", text)
        check.assert_not_called()

    def test_the_separate_environment_passes_when_this_python_holds_no_library(self) -> None:
        # The false refusal (audit finding B-2): a closes reader whose own Python has no lseg-data runs its query in
        # the separate LSEG environment, and the group desk's environment never holds the library. Until 2026-12-06
        # this case printed FIX, "python -m pip install lseg-data", and ended with exit code 1.
        text, code, check = run(self.WITH_KEY, library=None, separate=READY)
        self.assertEqual(code, 0, text)
        self.assertEqual(lines(text, "FIX"), [])
        self.assertIn("All set.", text)
        about = [line for line in lines(text, "ok  ") if "LSEG_APP_KEY" in line]
        self.assertEqual(len(about), 1, text)
        self.assertIn("separate LSEG environment", about[0])
        self.assertIn("check_lseg.py", about[0])
        check.assert_called_once()

    def test_no_python_that_reads_lseg_is_still_a_fix(self) -> None:
        # Every true case is still refused: the key is set, this Python has no library, and the separate
        # environment is missing, incomplete, of another version, or does not answer.
        for answer in NOT_READY:
            with self.subTest(stage=answer["stage"]):
                text, code, check = run(self.WITH_KEY, library=None, separate=answer)
                self.assertEqual(code, 1, text)
                fixes = lines(text, "FIX")
                self.assertEqual(len(fixes), 1, text)
                self.assertIn("LSEG_APP_KEY is set", fixes[0])
                self.assertIn(answer["message"], fixes[0])  # the separate check's own reason
                self.assertIn("docs/lseg-setup.md", fixes[0])  # and where the setup is written down
                self.assertIn("check_lseg.py", fixes[0])
                self.assertIn("1 thing(s) to fix.", text)
                self.assertNotIn("All set.", text)
                check.assert_called_once()

    def test_no_line_sends_the_library_into_the_python_that_ran_the_check(self) -> None:
        # The old line said "Run: python -m pip install lseg-data": unpinned, and into whichever Python ran the
        # check. For the group desk that is the wrong Python, and it changes an environment whose versions are pinned.
        for answer in (READY, *NOT_READY):
            text, _, _ = run(self.WITH_KEY, library=None, separate=answer)
            self.assertNotIn("pip install lseg-data", text)

    def test_the_separate_check_gets_the_named_interpreter_and_opens_no_session(self) -> None:
        text, code, check = run({**self.WITH_KEY, "LSEG_PYTHON": "made/up/python"}, library=None, separate=READY)
        self.assertEqual(code, 0, text)
        check.assert_called_once()
        config = check.call_args.args[0] if check.call_args.args else check.call_args.kwargs["config"]
        self.assertEqual(config.get("LSEG_PYTHON"), "made/up/python")
        # A setup check opens no LSEG session and asks no price: only check_lseg.py --session opens one.
        self.assertFalse(check.call_args.kwargs.get("session", False))

    def test_without_the_key_no_python_is_asked(self) -> None:
        text, code, check = run(dict(SETTINGS), library=None, separate=NOT_READY[0])
        self.assertEqual(code, 0, text)
        self.assertEqual(lines(text, "FIX"), [])
        self.assertIn("note  No source of closes", text)
        check.assert_not_called()

    def test_the_app_key_is_never_printed(self) -> None:
        for library, separate in (("2.1.1", None), (None, READY), (None, NOT_READY[0])):
            text, _, _ = run(self.WITH_KEY, library=library, separate=separate)
            self.assertNotIn(APP_KEY, text)


if __name__ == "__main__":
    unittest.main()
