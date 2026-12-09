#!/usr/bin/env python3
"""The group desk page. Enter a ticker or screen. The page calls this repository's desk.py
and shows its progress and verified report.

Start it:  python page.py
Or double-click start_page.bat (Windows) or start_page.command (Mac). The page opens in your browser.
It listens on this computer only (127.0.0.1), and runs one job at a time.
"""

from __future__ import annotations

import argparse
from datetime import date, datetime
import html
import json
import os
import re
import subprocess
import sys
import threading
import time
import webbrowser
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse, quote

import markdown

import page_summary
import portfolio_fit
import stop_messages

ROOT = Path(__file__).resolve().parent
OUTPUT = ROOT / "output"
DESK_COMMAND = ROOT / "desk.py"
NODES = ["inputs", "seeker", "pick", "team", "worksheet", "final report"]


TICKER = re.compile(r"[A-Za-z][A-Za-z0-9.\-]{0,15}")
FILED = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}")
PORT = 8766
REVIEW_PREFIXES = {"human": "Error Documentation ", "ai": "AI Error Prompt "}


class Run:
    """One run of the group pipeline. Its output is kept line by line for the page."""

    def __init__(self, args: list[str], review_model: bool = True) -> None:
        self.args = args
        self.lines: list[str] = []
        self.code: int | None = None
        self.verified = ""
        self.saved_folder = ""
        self.review = None
        self.review_error = ""
        self.review_model = review_model
        self.lock = threading.Lock()
        env = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUNBUFFERED="1", PYTHONUTF8="1")
        self.process = subprocess.Popen([sys.executable, "-u", str(DESK_COMMAND), *args], cwd=ROOT, env=env,
                                        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace")
        threading.Thread(target=self.read, daemon=True).start()

    def read(self) -> None:
        global REVIEW_JOB
        assert self.process.stdout is not None
        for raw in self.process.stdout:
            line = raw.rstrip("\r\n")
            found = re.match(r"Final report: (.+)$", line)
            if found:
                self.verified = found.group(1).strip()
                if not self.saved_folder:
                    self.saved_folder = str(Path(self.verified).parent)
            found = re.match(r"Saved run: (.+)$", line)
            if found and not self.saved_folder:
                self.saved_folder = found.group(1).strip()
            with self.lock:
                self.lines.append(line)
        code = self.process.wait()
        # Start on the server after the writer exits. Closing or refreshing the browser cannot skip review.
        with RUN_LOCK:
            try:
                if not self.saved_folder or network_path(self.saved_folder):
                    raise ValueError("No saved run folder was produced; the error review could not start.")
                folder = review_folder(self.saved_folder)
                state = json.loads((folder / "desk_run.json").read_text(encoding="utf-8"))
                if state.get("selector") != self.args[0]:
                    raise ValueError("The saved folder does not belong to the requested run.")
                self.review = ReviewJob(folder, review_number(folder), self.review_model)
                REVIEW_JOB = self.review
            except Exception as exc:
                self.review_error = ("No saved run folder was produced; the error review could not start."
                                     if not self.saved_folder else
                                     "The error review could not start. The research files are kept.")
                if self.saved_folder:  # for the person who runs the page: the reader is not shown a Python error
                    print(f"Error review could not start: {type(exc).__qualname__}", file=sys.stderr)
            finally:
                self.code = code  # A finished research run already has its review job or a clear error.

    @property
    def done(self) -> bool:
        return self.code is not None


RUN: Run | None = None
RUN_LOCK = threading.Lock()
REVIEW_JOB = None
PORTFOLIO_JOB = None
PORTFOLIO_TOO_LONG = "The holdings are too long for one check (16 KB). Remove rows or spaces."
PORTFOLIO_ACTIVE = "A portfolio check is active. Wait for it to finish."
PORTFOLIO_WAIT = "A desk run, an error review or another portfolio check is active. Wait for it to finish."
PORTFOLIO_SEND = "Send the run folder, the holdings, the cash and the as-of date as text."
# portfolio_fit.run_folder's rule, for a folder refused by its text; test_page_portfolio keeps the two the same.
PORTFOLIO_FOLDER = "the run folder must be a direct child of runs/live or runs/practice"
PORTFOLIO_NO_AGENT = ("SEC_USER_AGENT is in neither the environment nor .env, and a holding's industry must be looked "
                      "up at SEC. Add it to .env and check again.")


def review_folder(value: str) -> Path:
    """Review only saved runs under this repository, never arbitrary filesystem folders."""
    path = (ROOT / value).resolve()
    allowed = [(ROOT / "runs/live").resolve(), (ROOT / "runs/practice").resolve(), OUTPUT.resolve()]
    if not path.is_dir() or not any(base in path.parents for base in allowed):
        raise ValueError("Choose a run folder inside runs/live, runs/practice, or output.")
    return path


class ReviewJob:
    """A separate read-only review job. It cannot stop or repair a desk run."""
    def __init__(self, folder, number, use_model):
        self.done = False
        self.result = None
        self.error = ""
        self.warning = ""
        self.folder = folder
        self.number = number
        self.use_model = use_model
        threading.Thread(target=self.work, daemon=True).start()

    def work(self):
        try:
            from desk_error_review import configured_model, review_run
            self.result = review_run(self.folder, ROOT / "runs/live", self.number,
                                     (ROOT / "runs/live").resolve() not in self.folder.parents,
                                     ROOT, model_factory=configured_model if self.use_model else None,
                                     allow_model_failure=True)
            self.warning = next((line for line in self.result["limits"]
                                 if line.startswith("Model review unavailable")), "")
        except Exception as exc:
            # Do not send provider errors or credentials to the browser.
            self.error = "The review stopped before it finished. Check the saved evidence and the review settings."
            print(f"Review stopped: {type(exc).__qualname__}", file=sys.stderr)
        finally:
            self.done = True


def review_number(folder: Path) -> int:
    """Keep an existing record number; otherwise use the next number in its live/practice history."""
    pattern = re.compile(r"^(?:Error Documentation|AI Error Prompt) .*, (\d+)(?: \(practice\))?(?: - revision \d+)?\.md$")
    local = {int(match[1]) for path in folder.glob("*.md")
             if not path.is_symlink() and (match := pattern.fullmatch(path.name))}
    if len(local) > 1:
        raise ValueError("Conflicting established record numbers in the saved run.")
    if local:
        return local.pop()
    history = ROOT / "runs" / ("live" if (ROOT / "runs/live").resolve() in folder.parents else "practice")
    numbers = [int(match[1]) for path in history.rglob("*.md")
               if not path.is_symlink() and not any(p.is_symlink() for p in path.parents)
               and (match := pattern.fullmatch(path.name))]
    return max(numbers, default=0) + 1


def arguments(body: dict[str, Any]) -> tuple[list[str], str]:
    """Arguments for this repository's complete pipeline, never another project."""
    # Each field is text or absent. Until 2026-11-22 a JSON null or true became the ticker NONE or TRUE.
    if any(not isinstance(body.get(name, ""), str) and body.get(name) is not None for name in ("ticker", "peers", "refresh_screen", "registry", "filed")):
        return [], "Type a ticker or screen."
    body = {name: value for name, value in body.items() if value is not None}
    ticker = body.get("ticker", "").strip().upper()
    if not TICKER.fullmatch(ticker):
        return [], "Type a ticker or screen."
    args = ["screen" if ticker == "SCREEN" else ticker]
    peers = [p.strip().upper() for p in str(body.get("peers", "")).split(",") if p.strip()]
    if len(peers) > 10 or any(not TICKER.fullmatch(p) for p in peers):
        return [], "Peers are tickers with commas between them, ten at most."
    if peers:
        args += ["--peers", *peers]
    refresh = str(body.get("refresh_screen", "")).strip()
    if refresh:
        try:
            if date.fromisoformat(refresh).isoformat() != refresh:
                raise ValueError
        except ValueError:
            return [], "The seeker start date is YYYY-MM-DD."
        args += ["--refresh-screen", refresh]
    registry = str(body.get("registry", "")).strip()
    if registry:
        if network_path(registry):  # refused by its text, before the file system is asked about it
            return [], "Select a saved registry JSON inside this repository."
        path = (ROOT / registry).resolve()
        if ROOT.resolve() not in path.parents or not path.is_file() or path.suffix != ".json":
            return [], "Select a saved registry JSON inside this repository."
        args += ["--registry", str(path)]
    filed = str(body.get("filed", "")).strip()
    if filed:
        # A time that exists. Until 2026-11-22 the form took 2026-13-45T99:99:99, and the desk refused it only in
        # its team part, after the seeker and the pick had run.
        try:
            if not FILED.fullmatch(filed) or not filed.isascii():
                raise ValueError
            datetime.strptime(filed, "%Y-%m-%dT%H:%M:%S")
        except ValueError:
            return [], "The filing time is YYYY-MM-DDTHH:MM:SS, in Eastern time."
        args += ["--filed", filed]
    if body.get("live") is True:
        args += ["--live"]
    return args, ""


def network_path(value: str) -> bool:
    """True for a path that names another computer: two slashes and a host name. Windows signs in to that host as
    soon as a program asks the file system about such a path, so the page refuses it by its text.

    A repository that itself sits on a network drive has such a path too, and its own files are not another
    computer's: the first form of this check (2026-11-22) refused them, and the page then listed no run of the desk.
    """
    text = value.replace("/", "\\").lower()
    if not text.startswith("\\\\"):
        return False
    here = {str(root).replace("/", "\\").lower().rstrip("\\") for root in (ROOT, ROOT.resolve())}
    return not any(text == root or text.startswith(root + "\\") for root in here)


def safe_review(value: str) -> Path | None:
    """An existing error report inside a local run, independent of the current review job."""
    if not value or network_path(value):
        return None
    try:
        source = ROOT / value
        if source.is_symlink():
            return None
        path = source.resolve()
        if (ROOT.resolve() not in path.parents or path.suffix != ".md" or not path.is_file()
                or not any(path.name.startswith(prefix) for prefix in REVIEW_PREFIXES.values())):
            return None
        review_folder(str(path.parent))
        return path
    except (OSError, ValueError, RuntimeError):
        return None


def review_entry(path: Path) -> dict[str, Any]:
    """Pair matching human and AI reports without reading or regenerating their contents."""
    prefix = next(p for p in REVIEW_PREFIXES.values() if path.name.startswith(p))
    label = path.name[len(prefix):-3]
    documents = {kind: safe_review(str(path.with_name(p + label + ".md")))
                 for kind, p in REVIEW_PREFIXES.items()}
    def relative(p):
        return p.relative_to(ROOT.resolve()).as_posix() if p else None
    return {"name": label, "folder": relative(path.parent), "path": relative(path),
            **{kind: relative(p) for kind, p in documents.items()},
            "time": max(p.stat().st_mtime for p in documents.values() if p)}


def saved_reviews() -> list[dict[str, Any]]:
    """Find reports in live, practice and legacy output runs, including nested practice batches."""
    entries = {}
    for base in (ROOT / "runs/live", ROOT / "runs/practice", OUTPUT):
        for folder, directories, files in os.walk(base, followlinks=False):
            directories[:] = [name for name in directories if not name.startswith(".")
                              and name not in {"sources", "nodes", "docs"}
                              and not (Path(folder) / name).is_symlink()]
            for name in files:
                if not any(name.startswith(prefix) for prefix in REVIEW_PREFIXES.values()):
                    continue
                path = safe_review(str(Path(folder) / name))
                if path:
                    try:
                        entry = review_entry(path)
                    except (OSError, ValueError):  # A file can disappear while the list is being read.
                        continue
                    key = entry["human"] or entry["ai"]
                    entry["path"] = key
                    entries[key] = entry
    return sorted(entries.values(), key=lambda entry: entry["time"], reverse=True)


def safe_report(relative: str) -> Path | None:
    """The report file, when it is a checked report of a saved run; None for any other path.

    A base-desk run is shown by its verified report, a group-desk run by its final report once the run is complete.
    Until 2026-11-22 any Markdown file under output/ was served, drafts included, and a network path
    (two slashes and a host name) reached the file system, which makes Windows sign in to that host.
    """
    if not relative or network_path(relative):
        return None
    try:
        path = (ROOT / relative).resolve()
    except (OSError, ValueError):
        return None
    if path.suffix.lower() != ".md" or not path.is_file():
        return None
    verified = path.name.startswith("verified_report")
    if path.parent.parent == OUTPUT.resolve():
        return path if verified else None
    roots = [(ROOT / "runs" / kind).resolve() for kind in ("live", "practice")]
    if path.parent.parent in roots and path.name == "verified_report.md" and not (path.parent / "desk_run.json").exists():
        return path
    if path.parent.parent in roots and path.name == "final_report.md":
        try:
            state = json.loads((path.parent / "desk_run.json").read_text(encoding="utf-8"))
            if state.get("status") == "complete" and state.get("final_report") == path.name:
                return path
        except (OSError, ValueError, AttributeError):
            pass
    return None


def report_link(printed: str) -> str:
    """The verified report's path as team.py printed it, made relative to this folder for the page."""
    if not printed:
        return ""
    path = safe_report(printed)
    return path.relative_to(ROOT.resolve()).as_posix() if path else ""


# ----- The portfolio check (portfolio_fit.py): a second answer for the client, beside the desk's rating.

class PortfolioJob:
    """One portfolio check of a finished run, in the ReviewJob pattern: a daemon thread that the page polls. It passes
    ROOT as it is when the check runs, so a test that patches page.ROOT writes only into its own folder. The job drops
    the holdings when it ends, and keeps an error's type only (portfolio_error)."""
    count = 0

    def __init__(self, run: Path, holdings: str, cash: str, as_of: str, now: datetime) -> None:
        PortfolioJob.count += 1
        self.job = PortfolioJob.count
        self.done = False
        self.error = ""
        self.name = ""  # the saved and checked result, "fit <n>.md"
        self.folder = run.relative_to(ROOT.resolve()).as_posix()
        self.given = (run, holdings, cash, as_of, now)
        threading.Thread(target=self.work, daemon=True).start()

    def work(self) -> None:
        try:
            run, holdings, cash, as_of, now = self.given
            row, path, passed = portfolio_fit.fit(ROOT, run, holdings, cash, as_of, ROOT / "portfolio-limits.md", None,
                                                  portfolio_fit.user_agent(ROOT), now)
            if passed:
                self.name = path.name
            else:
                self.error = "The saved result did not pass its check, so its files were renamed as rejected."
        except Exception as exc:
            self.error = portfolio_error(exc)
        finally:
            self.given = None
            self.done = True


def portfolio_error(exc: Exception) -> str:
    """What the page may say about an error of the portfolio check: a refusal's row, column and rule, the lock's
    sentence, or that the check stopped. Any other text of an error stays out, since an SEC error's text holds an
    address that names a holding, and so does its type, since a message of the page names no Python error class."""
    if isinstance(exc, (portfolio_fit.Refused, portfolio_fit.Busy)):
        return str(exc)
    if isinstance(exc, portfolio_fit.MissingUserAgent):
        return PORTFOLIO_NO_AGENT
    return "The portfolio check stopped."


def portfolio_results(folder: str) -> Path | None:
    """Where the portfolio check saves a run's results, runs/portfolio/<live|practice>/<run>/, for a run folder that
    the check accepts; None for any other folder."""
    if not folder or network_path(folder):
        return None
    try:
        kind, run = portfolio_fit.run_folder(ROOT, ROOT / folder)
    except (ValueError, OSError):  # a refusal is a ValueError
        return None
    return ROOT.resolve() / "runs" / "portfolio" / kind / run.name


def portfolio_result(folder: str, name: str) -> Path | None:
    """One saved and checked result of that run, "fit <n>.md"; None for any other name."""
    where = portfolio_results(folder)
    if where is None or not portfolio_fit.SAVED.fullmatch(name or ""):
        return None
    path = where / name
    return path if path.is_file() and not path.is_symlink() else None


def portfolio_saved(folder: str) -> list[dict[str, str]]:
    """The run's saved results, newest first, so that a client can compare what-ifs: each with its number, its row
    and its holdings' as-of date. The list shows every saved check of the run, whoever entered it."""
    where = portfolio_results(folder)
    found = []
    for path in where.iterdir() if where is not None and where.is_dir() else []:
        if not portfolio_fit.SAVED.fullmatch(path.name) or not path.is_file() or path.is_symlink():
            continue
        number = int(path.name[len("fit "):-len(".md")])
        label = f"Check {number}"
        try:
            data = json.loads(path.with_suffix(".json").read_text(encoding="utf-8"))
            row, as_of = int(data["row"]), str(data["as_of"])
            if re.fullmatch(r"\d{4}-\d{2}-\d{2}", as_of):
                label += (": not computed" if row == 0 else f": row {row}") + f", holdings as of {as_of}"
        except (OSError, ValueError, KeyError, TypeError):
            pass
        found.append((number, {"name": path.name, "label": label}))
    return [entry for _, entry in sorted(found, key=lambda item: item[0], reverse=True)]


def guarded(route: Any) -> Any:
    """A /portfolio route that catches every exception and answers in words, never with the error's text or type.
    page.py silences only log_message, and socketserver prints the text and traceback of any exception that leaves a
    handler."""
    def answer(self: Any, *args: Any) -> None:
        try:
            route(self, *args)
        except Exception:
            try:
                self.send_json({"error": "The portfolio check could not answer."}, HTTPStatus.INTERNAL_SERVER_ERROR)
            except Exception:
                pass
    return answer


TABLE_CUT = "A row of this table has more cells than its header, so the table is shown as it is written:"
CODE_SPAN = re.compile(r"(`+)(?!`)(.+?)(?<!`)\1(?!`)", re.S)


def whole_tables(text: str, table: Any) -> str:
    """The report's text with every table whose row has more cells than its header turned into plain text.

    Python-Markdown builds as many cells as the header has and drops the rest of a row without a word. Which lines
    are a table, and how a row splits into cells, is asked of the library's own table reader. Until 2026-11-22
    this was a second set of rules: a table with a short separator ("|--|--|") was not seen and still lost its
    cells, and a good table with an empty last cell, or with a bar inside code, was shown as plain text.
    """
    blocks = []
    for block in re.sub(r"(?m)^[ \t]+$", "", text).split("\n\n"):
        lines = block.split("\n")
        # A table starts a block, or follows a heading line, which the library takes off the block first.
        for start in [0] + [k + 1 for k, line in enumerate(lines) if re.match(r" {0,3}#{1,6}(?:\s|$)", line)]:
            if start < len(lines) and table.test(None, "\n".join(lines[start:])):
                rows = [row.strip(" ") for row in lines[start:]]
                width = len(table._split_row(rows[0]))
                if any(len(table._split_row(row)) > width for row in rows[2:]):
                    block = "\n".join([*lines[:start], "", TABLE_CUT, "", *("    " + row for row in lines[start:])]).lstrip("\n")
                break
        blocks.append(block)
    return "\n\n".join(blocks)


# Bold as a writer means it: two stars that open before a word and close after one, not between numbers.
BOLD = re.compile(r"(?<![\w)*\\])\*\*(?=[^\s*])(.+?)(?<=[^\s*])\*\*(?![\w*])")
NUMBERED = re.compile(r"( {0,3})(\d{1,9})([.)])(\s)")


def stars_as_typed(line: str) -> str:
    """One line with every star that is not bold or a list's mark made a plain star."""
    plain = lambda part: re.sub(r"(?<!\\)\*", r"\\*", part)
    mark = re.match(r"\s*\* +", line)  # a list written with stars stays a list
    head, rest = (mark.group(0), line[mark.end():]) if mark else ("", line)
    out, last = [head], 0
    for bold in BOLD.finditer(rest):
        out += [plain(rest[last:bold.start()]), "**", plain(bold.group(1)), "**"]
        last = bold.end()
    return "".join(out) + plain(rest[last:])


def literal_stars(text: str) -> str:
    """The report's text with what Markdown would change made plain, so the page shows what the file holds.

    A star alone is a star, not the start of italics: "2*3*4" was shown as 234 (2026-11-22). Two stars are bold
    only around words: "2**3**4" is a power. A line "[1]: address" is shown, where Markdown takes it for a link's
    definition and removes it. A numbered list that skips a number keeps its numbers, where Markdown counts on
    from the first. Code is left as typed: a code span, and a line indented as code, which is how whole_tables
    shows a table.
    """
    def outside_code(part: str) -> str:
        lines = part.split("\n")
        numbers = [NUMBERED.match(line) for line in lines]
        # A run of numbered lines that skips a number is shown as typed, every line of it.
        typed, k = set(), 0
        while k < len(lines):
            end = k
            while end < len(lines) and numbers[end]:
                end += 1
            if any(int(numbers[i + 1].group(2)) != int(numbers[i].group(2)) + 1 for i in range(k, end - 1)):
                typed.update(range(k, end))
            k = max(end, k + 1)
        for k, line in enumerate(lines):
            if re.match(r" {4}|\t", line):
                continue
            line = re.sub(r"^( {0,3})\[(?=[^\]\n]+\]:\s*\S)", r"\1\\[", stars_as_typed(line))
            lines[k] = NUMBERED.sub(r"\1\2\\\3\4", line, count=1) if k in typed else line
        return "\n".join(lines)
    out, last = [], 0
    for span in CODE_SPAN.finditer(text):
        out += [outside_code(text[last:span.start()]), span.group(0)]
        last = span.end()
    return "".join(out) + outside_code(text[last:])


# The parts of a final report in the order the page shows them, and the words on each closed block of evidence.
SHOWN = ("recommendation", "analysis", "core_claims", "worksheet", "verification")
EVIDENCE = {"core_claims": "The core claims, read and computed in code",
            "worksheet": "Worksheet view and evidence",
            "verification": "Filings read, and every claim the Verifier marked"}
SECTION = re.compile(r"##(?!#)")
CORE_CLAIMS = re.compile(r"#{3,6}\s*The \d+ core claims\b", re.I)


def display_parts(text: str) -> list[tuple[str, str]]:
    """A final report's text in the order a reader is shown it: what is recommended, why, then the data behind it.

    The saved report opens with the Verifier's table and reaches its rating last. The page shows the sections
    from "Investment Recommendation" up to the worksheet first, then the analysts' sections, then three parts of
    evidence: the core claims table, the worksheet, and the lines above the first section (the filings read and
    the Verifier's marks). Lines only move; none is added, dropped or changed. A report with no
    "Investment Recommendation" section is returned whole, in the order it was saved.
    """
    lines, fenced, starts = text.split("\n"), False, []
    for at, line in enumerate(lines):
        if line.lstrip().startswith("```"):
            fenced = not fenced
        elif not fenced and SECTION.match(line):
            starts.append(at)
    if not any(page_summary.RECOMMENDATION.match(lines[at].strip()) for at in starts):
        return [("whole", text)]
    held: dict[str, list[str]] = {kind: [] for kind in SHOWN}
    held["verification"] = lines[:starts[0]]
    kind = "analysis"
    for start, end in zip(starts, [*starts[1:], len(lines)]):
        head = lines[start].strip()
        if kind != "worksheet":
            if page_summary.AFTER_RECOMMENDATION.match(head):
                kind = "worksheet"
            elif page_summary.RECOMMENDATION.match(head):
                kind = "recommendation"
        claims = False
        for line in lines[start:end]:
            if kind == "analysis" and line.startswith("#"):  # the core claims table runs to the next heading
                claims = bool(CORE_CLAIMS.match(line))
            held["core_claims" if claims else kind].append(line)
    return [(kind, "\n".join(held[kind]).strip("\n")) for kind in SHOWN if any(line.strip() for line in held[kind])]


# A numbered mark while the text goes through Markdown: two characters no report uses, around the number.
MARK_OPEN, MARK_CLOSE = "\ue000", "\ue001"
MARKED = re.compile(MARK_OPEN + r"(\d+)" + MARK_CLOSE)


def numbered_sources(texts: list[str]) -> tuple[list[str], list[str]]:
    """The texts with each source the desk printed after a figure replaced by a numbered mark, and the sources.

    A source is what page_summary.SOURCE reads: a bracket that names a saved file and line, an XBRL tag or a
    saved calculation. Sources are numbered from 1 in the order they first appear, and the same source has one
    number. Nothing else in the text changes, and each source is kept exactly as printed.
    """
    if any(MARK_OPEN in text or MARK_CLOSE in text for text in texts):
        return texts, []
    sources: list[str] = []

    def mark(found: re.Match[str]) -> str:
        source = found.group(0).strip()
        if source not in sources:
            sources.append(source)
        return f"{MARK_OPEN}{sources.index(source) + 1}{MARK_CLOSE}"

    return [page_summary.SOURCE.sub(mark, text) for text in texts], sources


def render(path: Path) -> str:
    """The report as HTML, recommendation first, with its text escaped. The saved file is only read.

    A final report is shown in the order of display_parts, with its evidence in closed blocks. In the
    recommendation and the analysts' sections a figure's source is a numbered mark, and the sources are listed
    in full in a closed block; the evidence blocks keep their sources in place. Any other report is shown as
    it was saved.
    """
    text = html.escape(path.read_text(encoding="utf-8-sig"), quote=False)
    parts = display_parts(text)
    if parts[0][0] == "whole":
        return markup(text)
    read, sources = numbered_sources([part for kind, part in parts if kind not in EVIDENCE])

    def mark(found: re.Match[str]) -> str:
        number = found.group(1)
        named = sources[int(number) - 1].replace('"', "&quot;")
        return f'<sup class="src"><a href="#source-{number}" title="{named}">[{number}]</a></sup>'

    made = "".join(f'<div class="report-part">{MARKED.sub(mark, markup(part))}</div>' for part in read)
    evidence = "".join(f"<details><summary>{EVIDENCE[kind]}</summary>{markup(part)}</details>" for kind, part in parts if kind in EVIDENCE)
    if sources:
        listed = "".join(f'<li id="source-{number}">{source}</li>' for number, source in enumerate(sources, 1))
        evidence = f'<details id="sources"><summary>Sources for the numbered marks in the report</summary><ol>{listed}</ol></details>' + evidence
    if evidence:
        made += ('<section class="appendix"><p class="eyebrow">Evidence and appendix</p><p class="hint">The data behind the report, as the desk '
                 "saved it. This page shows the recommendation first and a numbered mark where the report prints a figure's source; "
                 "the downloaded report keeps the order and the text it was saved with.</p>" + evidence + "</section>")
    return made


def markup(text: str) -> str:
    """Escaped report text as HTML, so nothing in a filing or a model's reply becomes markup. Its text is escaped first, so nothing in a filing or a model's reply becomes markup.

    Markdown then builds markup of its own from the report's text, and until 2026-11-22 that was left in: a link
    could be a script or a data address, an image was fetched from any host as soon as the report was shown,
    "2*3*4" was shown as 234, and a table row with one cell too many lost its last cells. Now a single star is
    text, a link is kept only when it is http or https, an image is shown as its words, and a table whose rows do
    not match its header is shown as plain text.
    """
    # Reports verified before the Verifier's fix escape a quoted table bar twice (\\|), which would split the row.
    text = text.replace("\\\\|", "\\|")
    writer = markdown.Markdown(extensions=["tables", "sane_lists", "nl2br"])
    made = writer.convert(literal_stars(whole_tables(text, writer.parser.blockprocessors["table"])))
    # An image is shown as its words. Until 2026-11-22 the pattern here never read the words: an image and its
    # text both vanished, and the test of it used an image with no words.
    made = re.sub(r"<img\b[^>]*>", lambda tag: (re.search(r"\balt=\"([^\"]*)\"", tag.group(0)) or [None, ""])[1], made)
    made = re.sub(r"<a\s+href=\"(?!https?://)[^\"]*\"[^>]*>(.*?)</a>", r"\1", made, flags=re.S)
    made = made.replace("<a href=\"", "<a rel=\"noopener noreferrer\" target=\"_blank\" href=\"")
    # The text was escaped before Markdown, and Markdown escapes code once more.
    return re.sub(r"<code>(.*?)</code>", lambda m: "<code>" + m.group(1).replace("&amp;amp;", "&amp;").replace("&amp;lt;", "&lt;").replace("&amp;gt;", "&gt;") + "</code>", made, flags=re.S)


def end_event(run: Any) -> dict[str, Any]:
    """What the page is told when a run ends. A run with no final report carries its explanation in plain words."""
    end = {"code": run.code, "verified": report_link(run.verified) if run.code == 0 else "",
           "review_started": bool(getattr(run, "review", None)),
           "review_error": getattr(run, "review_error", "")}
    if not (run.code == 0 and run.verified):
        with getattr(run, "lock", threading.Lock()):
            lines = list(run.lines)
        end["stop"] = stop_messages.explain(lines, run.code)
    return end


class Page(BaseHTTPRequestHandler):
    server_version = "DeskPage/1.0"
    timeout = 30  # seconds: a client that says nothing is dropped, and does not hold a thread for good

    def log_message(self, format: str, *args: Any) -> None:
        pass  # Keep the terminal quiet; the page shows what matters.

    # ----- requests -----

    def from_here(self) -> bool:
        """Only this computer's own browser: the Host must be this page, and a POST must come from this page as JSON,
        so that another website cannot start a run that spends the API key."""
        port = self.server.server_address[1]
        allowed = {f"127.0.0.1:{port}", f"localhost:{port}"}
        if port == 80:
            allowed |= {"127.0.0.1", "localhost"}  # a browser leaves ":80" out of the Host line
        if self.headers.get("Host") not in allowed:
            self.send_json({"error": "This page answers only at its own address."}, HTTPStatus.FORBIDDEN)
            return False
        # A request another website makes names that website. Until 2026-11-22 only a POST was checked, so a page
        # open in another tab could start the setup check or ask for any report address with a GET.
        origin = self.headers.get("Origin")
        # The page itself is the one exception: the README shows its address as a link, and a click on that link
        # on GitHub is a request from another website; an editor's preview pane shows the page inside a frame.
        # Either opens the page, which holds no data, and nothing else.
        a_link_to_the_page = self.command == "GET" and urlparse(self.path).path == "/" and not origin
        if not a_link_to_the_page and ((origin and origin.removeprefix("http://") not in allowed)
                                       or self.headers.get("Sec-Fetch-Site", "same-origin") not in ("same-origin", "none")):
            self.send_json({"error": "This page answers only its own requests."}, HTTPStatus.FORBIDDEN)
            return False
        if self.command == "POST":
            if not str(self.headers.get("Content-Type", "")).startswith("application/json"):
                self.send_json({"error": "Send JSON."}, HTTPStatus.UNSUPPORTED_MEDIA_TYPE)
                return False
        return True

    def small_body(self) -> bytes:
        """The request's body, when it is small; ValueError when it is not.

        A body that is too long is still read, up to a megabyte, and thrown away before the page answers. Answering
        with bytes left unread makes Windows drop the connection, and then the sender sometimes got no answer at
        all: the test of this failed about one run in eight until 2026-11-22.
        """
        length = int(self.headers.get("Content-Length") or 0)
        if length < 0:
            raise ValueError("invalid request length")
        if length > 16384:
            left = min(length, 1 << 20)
            while left > 0:
                read = self.rfile.read(min(left, 65536))
                if not read:
                    break
                left -= len(read)
            raise ValueError("the request is too long")
        return self.rfile.read(length)

    def do_GET(self) -> None:
        if not self.from_here():
            return
        url = urlparse(self.path)
        routes = {"/": self.route_page, "/status": self.route_status, "/events": self.route_events, "/report": self.route_report, "/report/download": self.route_report_download, "/runs": self.route_runs, "/setup": self.route_setup, "/summary": self.route_summary,
                  "/review/status": self.route_review_status, "/review/download": self.route_review_download,
                  "/review/saved": self.route_review_saved, "/portfolio/status": self.route_portfolio_status,
                  "/portfolio/saved": self.route_portfolio_saved, "/portfolio/download": self.route_portfolio_download}
        handler = routes.get(url.path)
        if handler is None:
            self.send_json({"error": "Not found."}, HTTPStatus.NOT_FOUND)
            return
        handler(parse_qs(url.query))

    def do_POST(self) -> None:
        if not self.from_here():
            return
        path = urlparse(self.path).path
        if path == "/run":
            self.route_start()
        elif path == "/stop":
            self.route_stop()
        elif path == "/review":
            self.route_review_start()
        elif path == "/portfolio":
            self.route_portfolio_start()
        else:
            self.send_json({"error": "Not found."}, HTTPStatus.NOT_FOUND)

    # ----- answers -----

    def send_json(self, data: Any, status: int = HTTPStatus.OK) -> None:
        body = json.dumps(data).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def send_html(self, text: str) -> None:
        body = text.encode("utf-8")
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def route_page(self, query: dict[str, list[str]]) -> None:
        self.send_html(PAGE.replace("__NODES__", json.dumps(NODES)))

    def route_status(self, query: dict[str, list[str]]) -> None:
        run = RUN
        review = getattr(run, "review", None)
        self.send_json({"running": bool(run and not run.done), "command": " ".join(["desk.py", *run.args]) if run else "",
                        "code": getattr(run, "code", None),
                        "review_running": bool(review and not review.done),
                        "review_started": bool(review), "review_error": getattr(run, "review_error", "")})

    def route_start(self) -> None:
        global RUN, REVIEW_JOB
        try:
            # A small body, read whole. Until 2026-11-22 a length of -1 or of a gigabyte held the handler for good,
            # and JSON nested a hundred thousand deep ended it with no answer.
            body = json.loads(self.small_body() or b"{}")
            if not isinstance(body, dict):
                raise ValueError("The request must be a JSON object.")
        except (ValueError, RecursionError):
            self.send_json({"error": "Send JSON."}, HTTPStatus.BAD_REQUEST)
            return
        args, problem = arguments(body)
        if problem:
            self.send_json({"error": problem}, HTTPStatus.BAD_REQUEST)
            return
        review_model = body.get("review_model", True)
        if not isinstance(review_model, bool):
            self.send_json({"error": "Model review selection must be true or false."}, HTTPStatus.BAD_REQUEST)
            return
        with RUN_LOCK:
            if PORTFOLIO_JOB and not PORTFOLIO_JOB.done:
                self.send_json({"error": PORTFOLIO_ACTIVE}, HTTPStatus.CONFLICT)
                return
            if REVIEW_JOB and not REVIEW_JOB.done:
                self.send_json({"error": "A saved-run review is active. Wait for it to finish."}, HTTPStatus.CONFLICT)
                return
            if RUN and not RUN.done:
                self.send_json({"error": "A run is still going. Wait for it to end, or stop it."}, HTTPStatus.CONFLICT)
                return
            try:
                RUN = Run(args, review_model=review_model)
                REVIEW_JOB = None
            except OSError as exc:
                self.send_json({"error": f"Could not start the desk ({exc.strerror})."}, HTTPStatus.INTERNAL_SERVER_ERROR)
                return
        self.send_json({"command": " ".join(["desk.py", *args])})

    def route_stop(self) -> None:
        run = RUN
        running = bool(run and not run.done)
        if running:
            run.process.terminate()
        self.send_json({"stopped": running})  # true only for a run that was going

    def route_review_start(self):
        global REVIEW_JOB
        try:
            body = json.loads(self.small_body())
            folder = str(body.get("folder", ""))
            if network_path(folder):
                raise ValueError("a network path is not a run folder")
            folder = review_folder(folder)
            number = body.get("record_number")
            if number not in (None, ""):
                if isinstance(number, bool) or not str(number).isdigit() or int(number) < 1:
                    raise ValueError("Record number must be a positive integer.")
                number = int(number)
            else:
                number = review_number(folder)
            use_model = body.get("model", False)
            if not isinstance(use_model, bool):
                raise ValueError("Model selection must be true or false.")
        except (ValueError, TypeError, AttributeError, OSError, RecursionError):
            self.send_json({"error": "Choose a valid saved run folder and positive record number."}, HTTPStatus.BAD_REQUEST)
            return
        with RUN_LOCK:
            if PORTFOLIO_JOB and not PORTFOLIO_JOB.done:
                self.send_json({"error": PORTFOLIO_ACTIVE}, HTTPStatus.CONFLICT)
                return
            if (RUN and not RUN.done) or (REVIEW_JOB and not REVIEW_JOB.done):
                self.send_json({"error": "A desk run or review is active. Wait for it to finish."}, HTTPStatus.CONFLICT)
                return
            REVIEW_JOB = ReviewJob(folder, number, use_model)
        self.send_json({"started": True}, HTTPStatus.ACCEPTED)

    @guarded
    def route_portfolio_start(self) -> None:
        """POST /portfolio {folder, holdings, cash, as_of}: the folder and the table are checked first, and a refusal is
        answered with its row, column and rule (400); then one PortfolioJob starts, unless another job is active."""
        global PORTFOLIO_JOB
        length = str(self.headers.get("Content-Length") or "0")
        try:
            body = json.loads(self.small_body())
        except (ValueError, RecursionError):
            # small_body has read and dropped a long body: answering with bytes unread makes Windows drop the connection.
            if length.isdigit() and int(length) > 16384:
                self.send_json({"error": PORTFOLIO_TOO_LONG}, HTTPStatus.REQUEST_ENTITY_TOO_LARGE)
            else:
                self.send_json({"error": PORTFOLIO_SEND}, HTTPStatus.BAD_REQUEST)
            return
        fields = [body.get(key) if isinstance(body, dict) else None for key in ("folder", "holdings", "cash", "as_of")]
        if not all(isinstance(field, str) for field in fields):
            self.send_json({"error": PORTFOLIO_SEND}, HTTPStatus.BAD_REQUEST)
            return
        folder, holdings, cash, as_of = fields
        try:
            if network_path(folder):  # refused by its text, before the file system is asked about it
                raise portfolio_fit.Refused(PORTFOLIO_FOLDER)
            kind, run = portfolio_fit.run_folder(ROOT, ROOT / folder)
        except portfolio_fit.Refused as refused:
            self.send_json({"error": str(refused)}, HTTPStatus.BAD_REQUEST)
            return
        except (ValueError, OSError):  # a path that Windows cannot read, such as one holding a null character
            self.send_json({"error": PORTFOLIO_FOLDER}, HTTPStatus.BAD_REQUEST)
            return
        try:
            now = datetime.now(portfolio_fit.EASTERN)  # the clock, read once for the refusals and the check
            portfolio_fit.read_table(holdings, cash, as_of, now.date())
        except portfolio_fit.Refused as refused:  # its row, column and rule: never a cell's text
            self.send_json({"error": str(refused)}, HTTPStatus.BAD_REQUEST)
            return
        with RUN_LOCK:
            if (RUN and not RUN.done) or (REVIEW_JOB and not REVIEW_JOB.done) or (PORTFOLIO_JOB and not PORTFOLIO_JOB.done):
                self.send_json({"error": PORTFOLIO_WAIT}, HTTPStatus.CONFLICT)
                return
            PORTFOLIO_JOB = PortfolioJob(run, holdings, cash, as_of, now)
            job = PORTFOLIO_JOB.job
        self.send_json({"started": True, "job": job}, HTTPStatus.ACCEPTED)

    @guarded
    def route_portfolio_status(self, query: dict[str, list[str]]) -> None:
        job = PORTFOLIO_JOB
        done = job.done if job else True
        self.send_json({"job": job.job if job else 0, "done": done, "error": job.error if job and done else "",
                        "folder": job.folder if job else "", "name": job.name if job and done else ""})

    @guarded
    def route_portfolio_saved(self, query: dict[str, list[str]]) -> None:
        """The run's saved results, or one of them as HTML: the server escapes the file's text before it renders it."""
        folder = query.get("folder", [""])[0]
        if "name" not in query:
            self.send_json(portfolio_saved(folder))
            return
        path = portfolio_result(folder, query["name"][0])
        if path is None:
            self.send_json({"error": "That saved check is unavailable."}, HTTPStatus.NOT_FOUND)
            return
        self.send_json({"name": path.name, "html": render(path)})

    @guarded
    def route_portfolio_download(self, query: dict[str, list[str]]) -> None:
        path = portfolio_result(query.get("folder", [""])[0], query.get("name", [""])[0])
        if path is None:
            self.send_json({"error": "That saved check is unavailable."}, HTTPStatus.NOT_FOUND)
            return
        body = path.read_bytes()
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", "text/markdown; charset=utf-8")
        self.send_header("Content-Disposition", "attachment; filename=\"portfolio-check.md\"; filename*=UTF-8''" + quote(path.name, safe=""))
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(body)

    def route_review_status(self, query):
        job = REVIEW_JOB
        self.send_json({"done": job.done if job else True, "error": job.error if job else "",
                        "warning": getattr(job, "warning", ""),
                        "result": job.result if job and job.done else None})

    def route_review_saved(self, query):
        if "path" not in query:
            self.send_json(saved_reviews())
            return
        path = safe_review(query["path"][0])
        if path is None:
            self.send_json({"error": "That saved error report is unavailable."}, HTTPStatus.NOT_FOUND)
            return
        try:
            entry = review_entry(path)
            # Prefer the human report for the findings and evidence shown on the page.
            text = render(ROOT / entry["human"] if entry["human"] else path)
        except (OSError, UnicodeError, ValueError):
            self.send_json({"error": "That saved error report could not be opened."}, HTTPStatus.NOT_FOUND)
            return
        self.send_json({"entry": entry, "html": text})

    def route_review_download(self, query):
        key = query.get("kind", [""])[0]
        if key not in REVIEW_PREFIXES:
            self.send_json({"error": "No review document is available."}, HTTPStatus.NOT_FOUND)
            return
        if "path" in query:
            path = safe_review(query["path"][0])
        else:
            job = REVIEW_JOB
            path = safe_review(job.result["outputs"][key]) if job and job.done and job.result else None
            if path and path.parent != job.folder.resolve():
                path = None
        if path is None or not path.name.startswith(REVIEW_PREFIXES[key]):
            self.send_json({"error": "Invalid review output."}, HTTPStatus.NOT_FOUND)
            return
        try:
            body = path.read_bytes()
        except OSError:
            self.send_json({"error": "That review document is unavailable."}, HTTPStatus.NOT_FOUND)
            return
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", "text/markdown; charset=utf-8")
        self.send_header("Content-Disposition", f'attachment; filename="{key}-error-report.md"; filename*=UTF-8\'\''
                         + quote(path.name, safe=""))
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def route_events(self, query: dict[str, list[str]]) -> None:
        """The run's output as server-sent events, one per line, then one event when the run ends."""
        run = RUN
        if run is None:
            self.send_json({"error": "No run yet."}, HTTPStatus.NOT_FOUND)
            return
        try:
            sent = int(self.headers.get("Last-Event-ID", "-1")) + 1
        except ValueError:
            sent = 0
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", "text/event-stream; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        try:
            while True:
                with run.lock:
                    new = run.lines[sent:]
                for line in new:
                    self.wfile.write(f"id: {sent}\nevent: line\ndata: {json.dumps(line)}\n\n".encode("utf-8"))
                    sent += 1
                if new:
                    self.wfile.flush()
                if run.done:
                    with run.lock:
                        finished = sent >= len(run.lines)
                    if finished:
                        end = end_event(run)
                        self.wfile.write(f"id: {sent}\nevent: done\ndata: {json.dumps(end)}\n\n".encode("utf-8"))
                        self.wfile.flush()
                        return
                time.sleep(0.2)
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            return

    def route_report_download(self, query: dict[str, list[str]]) -> None:
        # Use the same eligibility check as viewing: only published final/legacy verified reports.
        path = safe_report(query.get("path", [""])[0])
        try:
            if path is None:
                raise FileNotFoundError
            body = path.read_bytes()
        except OSError:
            self.send_json({"error": "That report is unavailable."}, HTTPStatus.NOT_FOUND)
            return
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", "text/markdown; charset=utf-8")
        self.send_header("Content-Disposition", "attachment; filename=\"report.md\"; filename*=UTF-8''" + quote(path.name, safe=""))
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(body)

    def route_report(self, query: dict[str, list[str]]) -> None:
        path = safe_report(query.get("path", [""])[0])
        if path is None:
            self.send_json({"error": "That report is unavailable."}, HTTPStatus.NOT_FOUND)
            return
        try:
            self.send_html(render(path))
        except (OSError, UnicodeDecodeError):
            # Until 2026-11-22 a report that was not UTF-8 closed the connection, and the page kept the report before it.
            self.send_json({"error": f"{path.name} is not UTF-8 text, so the page cannot show it."}, HTTPStatus.UNPROCESSABLE_ENTITY)

    def route_summary(self, query: dict[str, list[str]]) -> None:
        """The saved figures behind a report the page may show: the same check as viewing, then saved files only."""
        path = safe_report(query.get("path", [""])[0])
        if path is None:
            self.send_json({"error": "That report is unavailable."}, HTTPStatus.NOT_FOUND)
            return
        self.send_json(page_summary.summary(path))

    def route_runs(self, query: dict[str, list[str]]) -> None:
        """The saved runs that have a verified report, newest first, each with its newest verified report."""
        found = []
        for folder in sorted(OUTPUT.iterdir()) if OUTPUT.is_dir() else []:
            reports = sorted(folder.glob("verified_report*.md"), key=lambda p: p.stat().st_mtime) if folder.is_dir() else []
            if reports:
                newest = reports[-1]
                found.append({"name": folder.name, "path": newest.relative_to(ROOT).as_posix(), "time": newest.stat().st_mtime})
        for kind in ("live", "practice"):
            for folder in (ROOT / "runs" / kind).glob("*"):
                if not folder.is_dir():
                    continue
                # Joined runs publish only the final report. Historical team-only records remain readable.
                name = "final_report.md" if (folder / "desk_run.json").exists() else "verified_report.md"
                report = safe_report(str(folder / name))
                if report:
                    found.append({"name": folder.name, "path": report.relative_to(ROOT.resolve()).as_posix(), "time": report.stat().st_mtime})
        found.sort(key=lambda r: r["time"], reverse=True)
        self.send_json(found[:60])

    def route_setup(self, query: dict[str, list[str]]) -> None:
        """check_pipeline.py, which asks no network, so the page can say what to fix before a run."""
        try:
            done = subprocess.run([sys.executable, str(ROOT / "check_pipeline.py")], cwd=ROOT, capture_output=True, text=True,
                                  encoding="utf-8", errors="replace", timeout=60, env=dict(os.environ, PYTHONIOENCODING="utf-8"))
            lines = [line for line in done.stdout.splitlines() if line.strip()]
            if done.returncode != 0 and not any(line.startswith("FIX") for line in lines):
                # The check itself stopped. Until 2026-11-22 its "ok" lines were shown and the page said the setup passed.
                why = next((line for line in reversed(done.stderr.splitlines()) if line.strip()), "it gave no reason")
                lines.append(f"FIX   check_pipeline.py stopped before it finished: {why}")
            self.send_json({"ok": done.returncode == 0, "lines": lines})
        except (OSError, subprocess.TimeoutExpired) as exc:
            self.send_json({"ok": False, "lines": [f"FIX   check_pipeline.py did not run: {exc}"]})


PAGE = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Equity research desk</title>
<style>
/* A black, white and stone palette. Colour is kept for the Verifier's marks and the setup notice, where it carries meaning. */
:root { color-scheme: light dark;
        --bg: #f3f2ef; --card: #ffffff; --text: #161616; --muted: #615f5a; --line: #d9d6cf; --soft: #f7f6f3;
        --ink: #111111; --on-ink: #f5f4f1; --accent: #1a1a1a; --on-accent: #ffffff; --rule: #8c8880;
        --series-latest: #2e2e2e; --series-prior: #8f8c85; --grid: #e7e4de;
        --ok: #2f6b4a; --ok-bg: #e9f1ec; --bad: #9b2c24; --bad-bg: #f7eae8; --warn: #7a5a12; --warn-bg: #f6f0df; --now: #efece5;
        --serif: Georgia, "Times New Roman", serif; --sans: "Segoe UI", system-ui, -apple-system, Helvetica, Arial, sans-serif; }
@media (prefers-color-scheme: dark) {
  :root { --bg: #111110; --card: #1a1a19; --text: #eceae6; --muted: #a29f99; --line: #33322f; --soft: #20201e;
          --ink: #000000; --on-ink: #eceae6; --accent: #eceae6; --on-accent: #111110; --rule: #6f6c66;
          --series-latest: #e2dfd9; --series-prior: #7d7a74; --grid: #2a2927;
          --ok: #8cc9a4; --ok-bg: #1b2a21; --bad: #f0958c; --bad-bg: #331d1b; --warn: #e3c277; --warn-bg: #2e2814; --now: #2a2927; }
}
* { box-sizing: border-box; }
[hidden] { display: none !important; }
body { margin: 0; background: var(--bg); color: var(--text); font: 15px/1.55 var(--sans); font-variant-numeric: tabular-nums; }
header.masthead { background: var(--ink); color: var(--on-ink); border-bottom: 3px solid var(--rule); }
header.masthead .inner { max-width: 1240px; margin: 0 auto; padding: 18px 20px 16px; display: flex; justify-content: space-between; align-items: flex-end; gap: 16px; flex-wrap: wrap; }
header.masthead .firm { font: 600 12px/1 var(--sans); letter-spacing: .22em; text-transform: uppercase; opacity: .75; margin: 0 0 8px; }
header.masthead h1 { font: 400 28px/1.15 var(--serif); margin: 0; letter-spacing: .01em; }
header.masthead .sub { margin: 6px 0 0; font-size: 13px; opacity: .8; }
header.masthead nav { display: flex; gap: 18px; flex-wrap: wrap; }
header.masthead nav a { color: var(--on-ink); font-size: 13px; text-decoration: none; border-bottom: 1px solid var(--rule); padding-bottom: 2px; }
header.masthead nav a:hover, header.masthead nav a:focus-visible { border-bottom-color: var(--on-ink); }
main { max-width: 1240px; margin: 0 auto; padding: 22px 20px 48px; }
.columns { display: grid; grid-template-columns: minmax(0, 1.25fr) minmax(0, 1fr); gap: 18px; align-items: start; }
@media (max-width: 900px) { .columns { grid-template-columns: minmax(0, 1fr); } }
.card { background: var(--card); border: 1px solid var(--line); border-top: 2px solid var(--ink); border-radius: 2px; padding: 20px 22px; margin-bottom: 18px; }
@media (prefers-color-scheme: dark) { .card { border-top-color: var(--rule); } }
.card h2 { font: 400 20px/1.25 var(--serif); margin: 0 0 14px; }
.card h3 { font: 600 12px/1.3 var(--sans); letter-spacing: .12em; text-transform: uppercase; color: var(--muted); margin: 22px 0 8px; }
.eyebrow { font: 600 11px/1 var(--sans); letter-spacing: .18em; text-transform: uppercase; color: var(--muted); margin: 0 0 8px; }
form .row { display: grid; grid-template-columns: repeat(auto-fit, minmax(190px, 1fr)); gap: 14px; }
label { display: block; font-weight: 600; font-size: 12px; letter-spacing: .03em; margin-bottom: 5px; }
label span { font-weight: 400; color: var(--muted); letter-spacing: 0; }
input, textarea { width: 100%; padding: 9px 10px; border: 1px solid var(--line); border-radius: 2px; background: var(--soft); color: var(--text); font: inherit; }
textarea { font: 13px/1.45 ui-monospace, Consolas, monospace; resize: vertical; }
textarea:focus-visible, input:focus-visible, select:focus-visible, button:focus-visible, a:focus-visible, summary:focus-visible { outline: 2px solid var(--text); outline-offset: 2px; }
input[type=checkbox] { accent-color: var(--accent); }
.buttons { display: flex; gap: 10px; align-items: center; margin-top: 14px; flex-wrap: wrap; }
button { padding: 9px 22px; border-radius: 2px; border: 1px solid var(--accent); background: var(--accent); color: var(--on-accent); font: 600 13px/1.2 var(--sans); letter-spacing: .08em; text-transform: uppercase; cursor: pointer; }
button.quiet { background: transparent; color: var(--text); border-color: var(--rule); }
button:disabled { opacity: .45; cursor: default; }
.hint { color: var(--muted); font-size: 13px; }
.message { margin-top: 12px; padding: 9px 12px; border-radius: 2px; border-left: 3px solid currentColor; }
.message.bad { background: var(--bad-bg); color: var(--bad); }
.message.ok { background: var(--ok-bg); color: var(--ok); }
.stop-note { margin-top: 12px; padding: 12px 14px; border-radius: 2px; border-left: 3px solid var(--bad); background: var(--bad-bg); }
.stop-note .stop-title { font: 400 18px/1.3 var(--serif); margin: 0 0 8px; }
.stop-note dl { margin: 0 0 8px; }
.stop-note dt { font: 600 11px/1.3 var(--sans); letter-spacing: .1em; text-transform: uppercase; color: var(--muted); margin: 10px 0 3px; }
.stop-note dd { margin: 0; }
.setup { padding: 10px 14px; border-radius: 2px; margin-bottom: 18px; font-size: 14px; border-left: 3px solid currentColor; }
.setup.good { background: var(--ok-bg); color: var(--ok); }
.setup.bad { background: var(--warn-bg); color: var(--warn); }
.setup ul { margin: 6px 0 0 18px; padding: 0; }
ol.graph { list-style: none; display: flex; flex-wrap: wrap; gap: 6px; padding: 0; margin: 0 0 14px; }
ol.graph li { border: 1px solid var(--line); border-radius: 2px; padding: 5px 12px; color: var(--muted); font-size: 13px; background: var(--soft); }
ol.graph li .n { font-weight: 700; margin-right: 8px; }
ol.graph li.ran { border-color: var(--text); color: var(--text); background: var(--card); }
ol.graph li.ran .n::after { content: " ✓"; }
ol.graph li.now { border-color: var(--text); color: var(--on-accent); background: var(--accent); }
ol.timeline { margin: 0; padding-left: 22px; font-size: 14px; }
ol.timeline li { margin: 2px 0; }
ol.timeline li time { color: var(--muted); font-size: 12px; margin-left: 8px; }
.command { font-family: ui-monospace, Consolas, monospace; font-size: 12px; color: var(--muted); margin: 0 0 10px; word-break: break-all; }
details summary { cursor: pointer; color: var(--text); font-size: 13px; text-decoration: underline; text-decoration-color: var(--rule); text-underline-offset: 3px; }
pre.log { max-height: 320px; overflow: auto; background: var(--soft); border: 1px solid var(--line); border-radius: 2px; padding: 10px; font-size: 12px; white-space: pre-wrap; word-break: break-word; }
.report-head { display: flex; justify-content: space-between; align-items: center; gap: 12px; flex-wrap: wrap; margin-bottom: 6px; }
.report-head h2 { margin: 0; }
.report-head a { padding: 7px 12px; border: 1px solid var(--rule); border-radius: 2px; color: var(--text); font: 600 12px/1.2 var(--sans); letter-spacing: .06em; text-transform: uppercase; text-decoration: none; }
.report-head a:hover { border-color: var(--text); }
.report-head select { padding: 7px 8px; border-radius: 2px; border: 1px solid var(--line); background: var(--soft); color: var(--text); font: inherit; max-width: 100%; }
#report, #review-results { overflow-x: auto; }
#report table, #review-results table, .numbers table { border-collapse: collapse; font-size: 13px; margin: 10px 0 18px; }
#report th, #report td, #review-results th, #review-results td, .numbers th, .numbers td { border-bottom: 1px solid var(--line); padding: 6px 10px; vertical-align: top; text-align: left; }
#report th, #review-results th, .numbers th { border-bottom: 2px solid var(--text); font: 600 11px/1.3 var(--sans); letter-spacing: .08em; text-transform: uppercase; color: var(--muted); }
#report tbody tr:nth-child(even), .numbers tbody tr:nth-child(even) { background: var(--soft); }
.numbers td.num, .numbers th.num { text-align: right; }
#report h1 { font: 400 26px/1.2 var(--serif); margin: 18px 0 8px; }
#report h2 { font: 400 20px/1.25 var(--serif); margin: 30px 0 8px; padding-bottom: 6px; border-bottom: 1px solid var(--line); }
#report h3 { font: 600 12px/1.3 var(--sans); letter-spacing: .1em; text-transform: uppercase; color: var(--muted); }
#report p.insight { border-left: 3px solid var(--text); padding: 8px 12px; background: var(--soft); }
.mark-correct { color: var(--ok); } .mark-wrong { color: var(--bad); } .mark-unsupported { color: var(--warn); } .mark-not-checked { color: var(--muted); }
.empty { color: var(--muted); }
/* A report shown recommendation first, with its evidence in closed blocks */
.appendix { border-top: 2px solid var(--text); margin-top: 28px; padding-top: 16px; }
.appendix details { border-bottom: 1px solid var(--line); padding: 10px 0; }
.appendix details > summary { font: 600 14px/1.4 var(--sans); text-decoration: none; }
sup.src { font: 400 11px/1 var(--sans); margin-left: 1px; }
sup.src a { color: var(--muted); text-decoration: none; }
sup.src a:hover, sup.src a:focus-visible { color: var(--text); text-decoration: underline; }
#sources ol { font-size: 13px; padding-left: 28px; }
#sources li { overflow-wrap: anywhere; margin: 4px 0; }
#sources li:target { background: var(--now); }
/* The verdict card */
.verdict-head { display: flex; align-items: baseline; gap: 16px; flex-wrap: wrap; }
.verdict-head h2 { font: 400 44px/1.05 var(--serif); margin: 0 0 6px; }
.verdict-head h2.none { font: 400 20px/1.4 var(--sans); color: var(--muted); }
.verdict-points { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 0 24px; margin: 12px 0 6px; }
.verdict-points > div { border-top: 1px solid var(--line); padding: 12px 0; }
.verdict-points > div.wide { grid-column: 1 / -1; }
.verdict-points dt { font: 600 11px/1.3 var(--sans); letter-spacing: .1em; text-transform: uppercase; color: var(--muted); margin: 0 0 6px; }
.verdict-points dd { margin: 0; font-size: 15px; line-height: 1.5; }
.verdict-points .wide dd { font: 400 18px/1.5 var(--serif); }
.verdict-points dd.none { font: 400 15px/1.5 var(--sans); color: var(--muted); }
#verdict-sources p { font-size: 13px; overflow-wrap: anywhere; }
@media (max-width: 760px) { .verdict-points { grid-template-columns: 1fr; } }
/* Report at a glance */
.glance-head { display: flex; justify-content: space-between; align-items: flex-start; gap: 16px; flex-wrap: wrap; }
.glance-head h2 { font-size: 26px; margin: 0 0 4px; }
.badges { display: flex; gap: 6px; flex-wrap: wrap; }
.badge { border: 1px solid var(--rule); border-radius: 2px; padding: 4px 10px; font: 600 11px/1.2 var(--sans); letter-spacing: .1em; text-transform: uppercase; color: var(--text); }
.tiles { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 0; margin: 18px 0 6px; border-top: 1px solid var(--line); border-left: 1px solid var(--line); }
.tile { padding: 14px 16px; border-right: 1px solid var(--line); border-bottom: 1px solid var(--line); }
.tile .label { font: 600 11px/1.3 var(--sans); letter-spacing: .1em; text-transform: uppercase; color: var(--muted); margin: 0 0 8px; }
.tile .value { font: 400 26px/1.1 var(--serif); margin: 0; }
.tile .value.none { font: 400 15px/1.6 var(--sans); color: var(--muted); }
.tile .note { font-size: 12px; color: var(--muted); margin: 6px 0 0; }
.charts { display: grid; grid-template-columns: minmax(0, 1fr) minmax(0, 1fr); gap: 32px; margin-top: 14px; }
@media (max-width: 900px) { .charts { grid-template-columns: minmax(0, 1fr); } .tiles { grid-template-columns: repeat(2, minmax(0, 1fr)); } }
figure.chart { margin: 0; min-width: 0; }
figure.chart figcaption { font: 400 17px/1.3 var(--serif); margin: 0 0 2px; }
figure.chart .unit { font-size: 12px; color: var(--muted); margin: 0 0 8px; }
figure.chart svg { display: block; width: 100%; height: auto; overflow: visible; }
figure.chart svg text { font: 12px var(--sans); fill: var(--text); }
figure.chart svg text.quiet { fill: var(--muted); }
figure.chart svg .bar { cursor: default; }
figure.chart svg .bar:hover { opacity: .88; }
figure.chart svg .bar:focus-visible { outline: 2px solid var(--text); outline-offset: 2px; }
figure.chart svg .hit { fill: transparent; }
.legend { display: flex; gap: 16px; flex-wrap: wrap; font-size: 12px; color: var(--text); margin: 0 0 6px; padding: 0; list-style: none; }
.legend li { display: flex; align-items: center; gap: 6px; }
.legend .swatch { width: 12px; height: 12px; border-radius: 2px; flex: none; }
.headline { font: 400 15px/1.4 var(--sans); margin: 0 0 10px; }
#tip { position: fixed; z-index: 10; pointer-events: none; background: var(--ink); color: var(--on-ink); border: 1px solid var(--rule); border-radius: 2px; padding: 6px 9px; font-size: 12px; line-height: 1.4; max-width: 280px; white-space: pre-line; }
@media print { header.masthead { background: none; color: #000; } header.masthead nav, button, form, #tip { display: none !important; } .card { border: 0; padding: 0; }
  .legend .swatch, figure.chart svg rect { -webkit-print-color-adjust: exact; print-color-adjust: exact; } }
.f-latest { fill: var(--series-latest); } .f-prior { fill: var(--series-prior); }
.f-ok { fill: var(--ok); } .f-bad { fill: var(--bad); } .f-warn { fill: var(--warn); } .f-muted { fill: var(--series-prior); }
.b-latest { background: var(--series-latest); } .b-prior { background: var(--series-prior); }
.b-ok { background: var(--ok); } .b-bad { background: var(--bad); } .b-warn { background: var(--warn); } .b-muted { background: var(--series-prior); }
.s-axis { stroke: var(--rule); stroke-width: 1; }
</style>
</head>
<body>
<header class="masthead"><div class="inner">
<div>
<p class="firm">LLK Analytics</p>
<h1>Equity research desk</h1>
<p class="sub">Run this repository's seeker, team, worksheet, and blocking hook from one command.</p>
</div>
<nav><a href="#run">Run the desk</a><a href="#intelligent-review">Intelligent review assistant and downloads</a></nav>
</div></header>
<main>
<div id="setup" class="setup" hidden></div>

<div id="run-top"></div>
<div class="columns" id="run">
<section class="card">
<p class="eyebrow">New research</p>
<h2>Run the group desk</h2>
<form id="form" autocomplete="off">
<div class="row">
<div><label for="ticker">Ticker or screen</label><input id="ticker" required maxlength="16" placeholder="Ticker"></div>
<div><label for="peers">Peers <span>optional, with commas</span></label><input id="peers" maxlength="120" placeholder="Separate tickers with commas"></div>
<div><label for="refresh-screen">Refresh seeker <span>distribution start date</span></label><input id="refresh-screen" type="date"></div><div><label for="registry">Saved registry <span>optional local JSON path</span></label><input id="registry" placeholder="runs/practice/SAVED_RUN/registry.json"></div>
<div><label for="filed">Filing time <span>optional, Eastern</span></label><input id="filed" maxlength="19" placeholder="YYYY-MM-DDTHH:MM:SS"></div>
</div>
<p><label><input id="live-run" type="checkbox" style="width:auto"> Save as a live record</label></p><p class="hint">For a fresh clone, provide a seeker start date. Otherwise select a saved local registry.</p>
<p><label><input id="run-review-model" type="checkbox" checked style="width:auto"> Include model-assisted error review after the run</label></p>
<p class="hint">One Run starts the desk, then creates the human error report and AI prompt. Model review uses your configured API and can add time and cost. If it is unavailable, both reports contain code checks with explicit limits.</p>
<details id="run-portfolio"><summary>Also check my portfolio when the run completes (optional)</summary>
<div><label for="run-holdings">Holdings <span>as in "Your portfolio" below; cash and money-market funds go in Cash</span></label>
<textarea id="run-holdings" rows="4" spellcheck="false" placeholder="ticker,value,cost_basis,bought,locked"></textarea></div>
<div class="row">
<div><label for="run-cash">Cash <span>dollars, money-market funds included</span></label><input id="run-cash" inputmode="decimal" placeholder="$0"></div>
<div><label for="run-as-of">Values as of</label><input id="run-as-of" type="date"></div>
</div>
<p class="hint">Never sent with the run. When the run completes and its error review ends, this page sends them to the portfolio check. They live only in this page's memory: after a reload they are empty.</p>
</details>
<div class="buttons">
<button id="run-button" type="submit">Run</button>
<button id="stop" type="button" class="quiet" disabled>Stop</button>
<span class="hint">A run calls the model with the key in .env, which costs a little, and takes several minutes.</span>
</div>
<div id="message" class="message" hidden></div>
<div id="stop-note" class="stop-note" role="status" hidden>
<p id="stop-title" class="stop-title"></p>
<dl>
<div><dt>What happened</dt><dd id="stop-what"></dd></div>
<div><dt>What is kept</dt><dd id="stop-kept"></dd></div>
<div><dt>What to do next</dt><dd id="stop-next"></dd></div>
</dl>
<details><summary>Technical details</summary><pre id="stop-detail" class="log"></pre></details>
</div>
</form>
</section>

<section class="card">
<p class="eyebrow">Progress</p>
<h2>Desk execution order</h2>
<p id="command" class="command"></p>
<ol id="graph" class="graph"></ol>
<ol id="timeline" class="timeline"></ol>
<p id="idle" class="empty">Each desk part appears here when it starts.</p>
<details><summary>Everything the run prints</summary><pre id="log" class="log"></pre></details>
</section>
</div>

<section class="card" id="verdict" hidden aria-labelledby="verdict-rating">
<p class="eyebrow">Recommendation</p>
<div class="verdict-head"><h2 id="verdict-rating"></h2><p id="verdict-company" class="hint"></p></div>
<dl class="verdict-points">
<div class="wide"><dt>Why</dt><dd id="verdict-thesis"></dd></div>
<div><dt>Deciding number</dt><dd id="verdict-deciding"></dd></div>
<div><dt>Main risk</dt><dd id="verdict-risk"></dd></div>
<div><dt>What would change the rating</dt><dd id="verdict-change"></dd></div>
</dl>
<details class="numbers"><summary>These points with their sources</summary><div id="verdict-sources"></div></details>
<p class="hint">These are the report's own words under "Investment Recommendation", shown without the sources printed after each figure. Code finds them by their labels; nothing is rewritten or recomputed, and a part the report does not label says "Not stated". The reasoning and every source are in the report below.</p>
</section>

<section class="card" id="glance" hidden aria-labelledby="glance-company">
<div class="glance-head">
<div><p class="eyebrow">Report at a glance</p><h2 id="glance-company"></h2><p id="glance-meta" class="hint"></p></div>
<div id="glance-badges" class="badges"></div>
</div>
<div id="glance-tiles" class="tiles"></div>
<div class="charts">
<figure class="chart" id="chart-annual-box"><figcaption>Annual results, latest year against the year before</figcaption>
<p class="unit" id="chart-annual-unit"></p><ul class="legend" id="chart-annual-legend"></ul><div id="chart-annual"></div></figure>
<div>
<figure class="chart" id="chart-marks-box"><figcaption>What the Verifier marked</figcaption>
<p class="headline" id="chart-marks-headline"></p><div id="chart-marks"></div><ul class="legend" id="chart-marks-legend"></ul></figure>
<figure class="chart" id="chart-timing-box" style="margin-top:22px"><figcaption>Where the run's time went</figcaption>
<p class="unit" id="chart-timing-unit"></p><div id="chart-timing"></div></figure>
</div>
</div>
<details class="numbers"><summary>The numbers behind these charts</summary><div id="glance-numbers"></div></details>
<p class="hint">Every figure above is read from this run's saved files. A figure this page could not read there says "Not stated"; none is estimated.</p>
</section>
<div id="tip" role="tooltip" hidden></div>

<section class="card" id="report-card">
<div class="report-head"><h2>Final report</h2><a id="download-report" hidden download>Download report</a><a href="#intelligent-review">Error review reports</a><select id="saved" aria-label="Open a saved report"><option value="">Open a saved report</option></select></div>
<div id="report"><p class="empty">The verified team report and worksheet view appear here after the final output check passes.</p></div>
</section>
<section class="card" id="portfolio" hidden aria-labelledby="portfolio-title">
<div class="report-head"><h2 id="portfolio-title">Your portfolio</h2><a id="portfolio-download" hidden download>Download result</a><select id="portfolio-saved" aria-label="Open a saved portfolio check"><option value="">Saved checks of this run</option></select></div>
<p class="hint">A second answer, for your portfolio: what the desk's rating means for what you already hold. The rating stays as the report above states it. Code applies a fixed table to your holdings and the team's limits file; no model is called.</p>
<form id="portfolio-form" autocomplete="off">
<div><label for="portfolio-holdings">Holdings <span>comma-separated with a header: ticker and value are required; cost_basis, bought (YYYY-MM-DD) and locked (yes or no) are optional. Cash and money-market funds go in Cash, not here.</span></label>
<textarea id="portfolio-holdings" rows="6" spellcheck="false" placeholder="ticker,value,cost_basis,bought,locked"></textarea></div>
<div class="row">
<div><label for="portfolio-cash">Cash <span>dollars, money-market funds included</span></label><input id="portfolio-cash" inputmode="decimal" placeholder="$0"></div>
<div><label for="portfolio-as-of">Values as of</label><input id="portfolio-as-of" type="date"></div>
</div>
<p class="hint">These fields live only in this page's memory: after a reload they are empty. Each check is saved on this computer under runs/portfolio/, which git ignores, and the list at the top shows every saved check of this run, whoever entered it. The first time a company appears, its industry is looked up at SEC: SEC learns which companies were looked up, never their values.</p>
<div class="buttons"><button id="portfolio-check" type="submit">Check</button></div>
<div id="portfolio-message" class="message" role="status" hidden></div>
</form>
<div id="portfolio-result"></div>
</section>
<section class="card" id="intelligent-review">
<div class="report-head"><h2>Intelligent review assistant</h2>
<select id="review-saved" aria-label="Open saved error reports"><option value="">Open saved error reports</option></select>
<button id="review-refresh" type="button" class="quiet">Refresh saved reports</button></div>
<p class="hint">New desk runs create both error reports automatically after research ends. Choose saved reports to read the findings and download the human report or AI prompt. Opening reports does not run a new review.</p>
<p id="review-message" role="status"></p>
<div id="review-downloads" class="report-head" hidden>
<a id="review-download-human" hidden download>Download human report</a>
<a id="review-download-ai" hidden download>Download AI prompt</a>
</div>
<h3>Review a saved run</h3>
<p class="hint">Use this form for an older saved run or a new review revision. Original research files are preserved. Findings do not authorize repairs.</p>
<form id="review-form">
<div class="row">
<div><label for="review-folder">Saved run folder</label><input id="review-folder" required placeholder="runs/live/TICKER_timestamp"></div>
<div><label for="review-number">Record number <span>blank: use the established number</span></label><input id="review-number" type="number" min="1"></div>
</div>
<p><label><input id="review-model" type="checkbox" style="width:auto"> Use the configured model to review patterns and conclusions</label></p>
<p class="hint">Model review sends saved SEC evidence to your configured provider and uses your API key. Code checks work offline.</p>
<button id="review-start" type="submit">Review saved run</button>
</form>
<div id="review-results"></div>
</section>
</main>
<script>
const NODES = __NODES__;
const $ = (s) => document.querySelector(s);
let source = null;
let reportRequest = 0;
let reviewRequest = 0;

function say(text, kind) { const m = $('#message'); m.textContent = text; m.className = 'message ' + kind; m.hidden = !text; }

function graph() {
  $('#graph').innerHTML = '';
  NODES.forEach((name, i) => {
    const li = document.createElement('li'); li.dataset.node = name;
    const n = document.createElement('span'); n.className = 'n'; n.textContent = i + 1;
    li.append(n, document.createTextNode(name)); $('#graph').append(li);
  });
}

function reached(name) {
  $('#idle').hidden = true;
  document.querySelectorAll('#graph li.now').forEach((li) => { li.classList.remove('now'); li.classList.add('ran'); });
  const chip = document.querySelector(`#graph li[data-node="${CSS.escape(name)}"]`);
  if (chip) { chip.classList.remove('ran'); chip.classList.add('now'); }
  const li = document.createElement('li'); li.textContent = name;
  const t = document.createElement('time'); t.textContent = new Date().toLocaleTimeString(); li.append(t);
  $('#timeline').append(li);
}

function busy(on) { $('#run-button').disabled = on; $('#stop').disabled = !on; }

function listen() {
  if (source) source.close();
  busy(true);
  source = new EventSource('/events');
  source.addEventListener('line', (e) => {
    const line = JSON.parse(e.data);
    const log = $('#log'); log.textContent += line + '\\n'; log.scrollTop = log.scrollHeight;
    const part = line.match(/^Part starting: (.+)$/); if (part && NODES.includes(part[1])) reached(part[1]);
  });
  source.addEventListener('done', async (e) => {
    source.close(); source = null;
    document.querySelectorAll('#graph li.now').forEach((li) => { li.classList.remove('now'); li.classList.add('ran'); });
    const end = JSON.parse(e.data);
    if (end.code === 0 && end.verified) { say('Research completed. The recommendation is at the top of the page.', 'ok'); }
    else { say('', ''); showStop(end.stop); }
    if (end.review_started) startAutomaticReview(end.code);
    else {
      busy(false); reviewBusy(false);
      $('#review-message').textContent = end.review_error || 'No automatic review result is available.';
      if (end.review_error) say((end.code === 0 ? 'Research completed. ' : 'Research stopped. ') + end.review_error, 'bad');
    }
    if (end.code === 0 && end.verified) { await saved(); showReport(end.verified); }
  });
}

// With a report open, the recommendation leads the page and the run form with its progress follows the report.
function placeRun(top) { $(top ? '#run-top' : '#report-card').after($('#run')); }

// A run that ended with no final report: what happened, what is kept and what to do next, in the server's words.
// The desk's own lines are under "Technical details". Every value is placed as text, never as markup.
function showStop(stop) {
  const note = $('#stop-note');
  if (!stop) { note.hidden = true; return; }
  $('#stop-title').textContent = stop.title; $('#stop-what').textContent = stop.what;
  $('#stop-kept').textContent = stop.kept; $('#stop-next').textContent = stop.next;
  $('#stop-detail').textContent = stop.detail;
  note.hidden = false;
}

function clearReportDownload() {
  reportRequest++;
  const link = $('#download-report');
  link.hidden = true;
  link.removeAttribute('href');
}

async function showReport(path) {
  clearReportDownload();
  const request = reportRequest;
  let text;
  try {
    const r = await fetch('/report?path=' + encodeURIComponent(path));
    if (!r.ok) throw new Error('Report unavailable');
    text = await r.text();
  } catch {
    if (request === reportRequest) { $('#report').innerHTML = '<p class="empty">That report could not be opened.</p>'; hideSummary(); portfolioFor(''); }
    return;
  }
  if (request !== reportRequest) return;
  $('#report').innerHTML = text;  // The server escapes the report's text before it renders the Markdown.
  const marks = { 'correct': 'mark-correct', 'wrong': 'mark-wrong', 'unsupported': 'mark-unsupported', 'not checked': 'mark-not-checked' };
  document.querySelectorAll('#report strong').forEach((s) => { const c = marks[s.textContent.trim()]; if (c) s.classList.add(c); });
  document.querySelectorAll('#report td').forEach((td) => { const c = marks[td.textContent.trim()]; if (c) td.classList.add(c); });
  document.querySelectorAll('#report p').forEach((p) => { if (p.textContent.startsWith('Insight:')) p.classList.add('insight'); });
  $('#saved').value = path;
  placeRun(false);
  const link = $('#download-report');
  link.href = '/report/download?path=' + encodeURIComponent(path);
  link.hidden = false;
  showSummary(path, request);
  portfolioFor(path);
}

// ----- The verdict card: the report's own recommendation, as /summary read it under its heading. -----
// Every value is placed with textContent, never as markup. A part the report does not label says "Not stated".
const VERDICT_PARTS = [['#verdict-thesis', 'thesis', 'Thesis'], ['#verdict-deciding', 'deciding_number', 'Deciding number'],
  ['#verdict-risk', 'main_risk', 'Main risk'], ['#verdict-change', 'change', 'What would change the rating']];

function hideVerdict() { $('#verdict').hidden = true; }

function showVerdict(s) {
  const v = s.verdict || {}, none = 'Not stated';
  const rating = $('#verdict-rating');
  rating.textContent = v.rating || none; rating.className = v.rating ? '' : 'none';
  $('#verdict-company').textContent = [s.company, s.ticker].filter(Boolean).join('  |  ');
  const sources = $('#verdict-sources'); sources.replaceChildren();
  for (const [id, key, label] of VERDICT_PARTS) {
    const part = v[key], place = $(id);
    place.textContent = part ? part.text : none; place.className = part ? '' : 'none';
    if (part) sources.append(node('h3', '', label), node('p', '', part.source));
  }
  sources.parentElement.hidden = !sources.childElementCount;
  $('#verdict').hidden = false;
}

// ----- Report at a glance: tiles and charts drawn from the run's saved figures (/summary). -----
// Every value is placed with textContent or an attribute, never as markup.
const SVG_NS = 'http://www.w3.org/2000/svg';
const NEW_LINE = String.fromCharCode(10);
const MARK_NAMES = [['correct', 'Correct', 'ok'], ['wrong', 'Wrong', 'bad'], ['unsupported', 'Unsupported', 'warn'], ['not checked', 'Not checked', 'muted']];
let glance = null;

function svg(tag, attrs, text) {
  const e = document.createElementNS(SVG_NS, tag);
  for (const [k, v] of Object.entries(attrs || {})) e.setAttribute(k, v);
  if (text !== undefined) e.textContent = text;
  return e;
}

function node(tag, cls, text) {
  const e = document.createElement(tag);
  if (cls) e.className = cls;
  if (text !== undefined) e.textContent = text;
  return e;
}

function fixed(v, places) {
  const rounded = Number(v.toFixed(places));  // rounded first, so a value that rounds to zero carries no minus sign
  return (rounded === 0 ? 0 : rounded).toLocaleString('en-US', { minimumFractionDigits: places, maximumFractionDigits: places });
}

function dollars(v, text) { return (v < 0 && Number(text.split(',').join('')) !== 0 ? '-' : '') + '$' + text; }

function money(v, short) {
  const a = Math.abs(v);  // the unit and the decimals are chosen from the rounded figure
  if (a >= 999.5e6) return dollars(v, fixed(a / 1e9, a >= 99.95e9 ? 1 : 2)) + (short ? ' bn' : ' billion');
  if (a >= 999999.5) return dollars(v, fixed(a / 1e6, a >= 99.95e6 ? 0 : 1)) + (short ? ' mm' : ' million');
  return dollars(v, fixed(a, 0));
}

function shown(v, unit) {
  if (typeof v !== 'number' || !isFinite(v)) return 'Not stated';
  if (unit === '%') return fixed(v, 1) + '%';
  if (unit === 'ratio') return fixed(v, 2) + 'x';
  if (unit === 'USD') return money(v);
  if (unit === 'USD per share') return dollars(v, fixed(Math.abs(v), 2));
  return fixed(v, 2);
}

function duration(s) {
  if (s < 9.95) return fixed(s, 1) + ' s';
  const whole = Math.round(s);
  return whole < 60 ? whole + ' s' : Math.floor(whole / 60) + ' min ' + (whole % 60) + ' s';
}

function share(count, total) {
  // A share below 100 never reads 100, and a count above zero never reads 0.
  if (!total || !count) return '0%';
  if (count === total) return '100%';
  const p = count / total * 100;
  return p < 0.1 ? 'under 0.1%' : p > 99.9 ? '99.9%' : fixed(p, p < 10 || p > 99 ? 1 : 0) + '%';
}

function clip(text, units) {
  const room = Math.max(6, Math.floor(units / 6.6));
  return text.length > room ? text.slice(0, room - 1) + String.fromCharCode(8230) : text;
}

function tipFor(mark, text) {
  mark.classList.add('bar'); mark.setAttribute('tabindex', '0'); mark.setAttribute('role', 'img'); mark.setAttribute('aria-label', text.split(NEW_LINE).join(', '));
  const tip = $('#tip');
  const show = (x, y) => {
    tip.textContent = text; tip.hidden = false;
    tip.style.left = Math.max(8, Math.min(x + 14, window.innerWidth - 300)) + 'px';
    tip.style.top = Math.max(8, y + 16) + 'px';
  };
  mark.addEventListener('mousemove', (e) => show(e.clientX, e.clientY));
  mark.addEventListener('focus', () => { const r = mark.getBoundingClientRect(); show(r.left, r.bottom - 10); });
  mark.addEventListener('mouseleave', () => { tip.hidden = true; });
  mark.addEventListener('blur', () => { tip.hidden = true; });
}

function legend(box, items) {
  box.replaceChildren();
  for (const [cls, text] of items) {
    const li = node('li'); li.append(node('span', 'swatch b-' + cls), node('span', '', text)); box.append(li);
  }
}

// A chart is drawn at its box's own width, one unit to a pixel, so its text is never scaled down.
function widthOf(box) { return Math.max(260, Math.min(720, Math.floor(box.clientWidth || 460))); }

function annualChart(annual) {
  const box = $('#chart-annual-box');
  box.hidden = !annual;
  if (!annual) return;
  const values = annual.rows.flatMap((r) => [r.latest, r.prior]).filter((v) => typeof v === 'number');
  const top = Math.max(0, ...values), bottom = Math.min(0, ...values);
  const span = (top - bottom) || 1;
  const W = widthOf(box), labelW = Math.min(150, Math.round(W * 0.34)), valueW = 78;
  const x0 = labelW + (bottom < 0 ? valueW : 0), x1 = W - valueW, barH = 14, groupH = 2 * barH + 2, gap = 18;
  const zero = x0 + (0 - bottom) / span * (x1 - x0);
  const H = annual.rows.length * (groupH + gap) + 4;
  const root = svg('svg', { viewBox: '0 0 ' + W + ' ' + H, role: 'group', 'aria-label': 'Annual results, latest year against the year before' });
  const latestName = annual.latest_period ? 'Year ended ' + annual.latest_period : 'Latest year';
  const priorName = annual.prior_period ? 'Year ended ' + annual.prior_period : 'Year before';
  annual.rows.forEach((row, i) => {
    const y = i * (groupH + gap) + 2;
    root.append(svg('text', { x: 0, y: y + groupH / 2 + 4 }, clip(row.label, labelW)));
    [[row.prior, 'prior', priorName], [row.latest, 'latest', latestName]].forEach(([value, cls, name], j) => {
      const by = y + j * (barH + 2);
      if (typeof value !== 'number') { root.append(svg('text', { x: zero + 6, y: by + 11, class: 'quiet' }, 'Not stated')); return; }
      // A bar starts at zero and runs toward its value; a very small one keeps a visible width on its own side of zero.
      const width = Math.max(1.5, Math.abs(value) / span * (x1 - x0)), left = value < 0 ? zero - width : zero;
      const bar = svg('rect', { x: left, y: by, width: width, height: barH, rx: 2, class: 'f-' + cls });
      tipFor(bar, row.label + NEW_LINE + name + ': ' + money(value));
      root.append(bar);
      const label = svg('text', value < 0 ? { x: left - 6, y: by + 11, 'text-anchor': 'end' } : { x: left + width + 6, y: by + 11 }, money(value, true));
      if (cls === 'prior') label.setAttribute('class', 'quiet');
      root.append(label);
    });
  });
  root.append(svg('line', { x1: zero, x2: zero, y1: 0, y2: H - gap + 6, class: 's-axis' }));
  $('#chart-annual').replaceChildren(root);
  $('#chart-annual-unit').textContent = 'US dollars, from the XBRL facts of the 10-K this run read';
  legend($('#chart-annual-legend'), [['prior', priorName], ['latest', latestName]]);
}

function segments(counts, room, least) {
  // Widths in proportion to the counts, except that a count above zero is at least `least` wide; the rest share what is left.
  const total = counts.reduce((sum, c) => sum + c, 0);
  let widths = counts.map((c) => (c > 0 ? c / total * room : 0));
  for (let pass = 0; pass < counts.length; pass++) {
    const small = widths.map((w, i) => counts[i] > 0 && w <= least);
    const kept = small.filter(Boolean).length * least;
    const large = counts.reduce((sum, c, i) => sum + (c > 0 && !small[i] ? c : 0), 0);
    const next = counts.map((c, i) => (c <= 0 ? 0 : small[i] ? least : c / large * Math.max(0, room - kept)));
    if (next.every((w, i) => Math.abs(w - widths[i]) < 1e-9)) break;
    widths = next;
  }
  return widths;
}

function marksChart(marks, groupDesk) {
  const box = $('#chart-marks-box');
  box.hidden = !marks;
  if (!marks) return;
  const counts = MARK_NAMES.map(([key]) => marks[key] || 0), total = counts.reduce((sum, c) => sum + c, 0);
  const W = widthOf(box), H = 22, gapW = 2, present = counts.filter((c) => c > 0).length;
  const widths = segments(counts, W - gapW * Math.max(0, present - 1), 3);
  const root = svg('svg', { viewBox: '0 0 ' + W + ' ' + H, role: 'group', 'aria-label': 'Verifier marks' });
  let x = 0;
  const items = [];
  MARK_NAMES.forEach(([key, name, cls], i) => {
    items.push([cls, name + ' ' + counts[i] + ' (' + share(counts[i], total) + ')']);
    if (!counts[i]) return;
    const bar = svg('rect', { x: x, y: 0, width: widths[i], height: H, rx: 2, class: 'f-' + cls });
    tipFor(bar, name + ': ' + counts[i] + ' of ' + total + ' marked rows');
    root.append(bar); x += widths[i] + gapW;
  });
  $('#chart-marks').replaceChildren(root);
  $('#chart-marks-headline').textContent = counts[0] + ' of ' + total + ' marked rows are correct.'
    + (groupDesk ? ' The final report leaves out of its text a claim the Verifier did not mark correct.' : '');
  legend($('#chart-marks-legend'), items);
}

function timingChart(timing) {
  const box = $('#chart-timing-box');
  box.hidden = !timing.length;
  if (!timing.length) return;
  const total = timing.reduce((sum, t) => sum + t.seconds, 0), top = Math.max(...timing.map((t) => t.seconds)) || 1;
  const W = widthOf(box), x0 = Math.min(150, Math.round(W * 0.36)), x1 = W - 86, barH = 14, gap = 8, H = timing.length * (barH + gap);
  const root = svg('svg', { viewBox: '0 0 ' + W + ' ' + H, role: 'group', 'aria-label': 'Seconds by part of the run' });
  timing.forEach((t, i) => {
    const y = i * (barH + gap), width = Math.max(1.5, t.seconds / top * (x1 - x0));
    root.append(svg('text', { x: 0, y: y + 11 }, clip(t.part, x0)));
    const bar = svg('rect', { x: x0, y: y, width: width, height: barH, rx: 2, class: 'f-latest' });
    tipFor(bar, t.part + NEW_LINE + duration(t.seconds) + ' (' + share(t.seconds, total) + ' of the time recorded)');
    root.append(bar, svg('text', { x: x0 + width + 6, y: y + 11, class: 'quiet' }, duration(t.seconds)));
  });
  $('#chart-timing').replaceChildren(root);
  $('#chart-timing-unit').textContent = duration(total) + ' recorded in all, each second counted once; roles run one after another';
}

function numbersTable(title, head, rows) {
  const wrap = node('div'); wrap.append(node('h3', '', title));
  const table = node('table'), thead = node('thead'), tr = node('tr'), tbody = node('tbody');
  head.forEach(([text, num]) => tr.append(node('th', num ? 'num' : '', text)));
  thead.append(tr); table.append(thead);
  rows.forEach((cells) => { const r = node('tr'); cells.forEach((text, i) => r.append(node('td', head[i][1] ? 'num' : '', text))); tbody.append(r); });
  table.append(tbody); wrap.append(table);
  return wrap;
}

function hideSummary() { glance = null; $('#glance').hidden = true; $('#tip').hidden = true; hideVerdict(); }

function drawCharts() {
  if (!glance) return;
  annualChart(glance.annual); marksChart(glance.marks, glance.group_desk); timingChart(glance.timing || []);
}

async function showSummary(path, request) {
  hideSummary();
  let s;
  try {
    const r = await fetch('/summary?path=' + encodeURIComponent(path));
    if (!r.ok) return;
    s = await r.json();
  } catch { return; }
  if (request !== reportRequest) return;
  showVerdict(s);  // before the figures: a report with no saved figures still has a recommendation
  const stated = (s.tiles || []).filter((t) => typeof t.value === 'number');
  if (!stated.length && !s.annual && !s.marks && !(s.timing || []).length) return;  // a report with no saved figures this page reads
  $('#glance-company').textContent = s.company || s.ticker || 'Saved report';
  $('#glance-meta').textContent = [s.ticker && s.company ? s.ticker : '', s.report_period ? 'Fiscal year ended ' + s.report_period : '',
    s.started_at ? 'Run started ' + s.started_at.slice(0, 16).replace('T', ' ') : '', s.model ? 'Model ' + s.model : ''].filter(Boolean).join('  |  ');
  const badges = $('#glance-badges'); badges.replaceChildren();
  if (s.status) badges.append(node('span', 'badge', 'Run ' + s.status));
  if (s.view) badges.append(node('span', 'badge', 'Worksheet view: ' + s.view));
  // The tiles are drawn only when the run saved at least one of their figures in the form this page reads.
  const tiles = $('#glance-tiles'); tiles.replaceChildren(); tiles.hidden = !stated.length;
  for (const t of stated.length ? s.tiles : []) {
    const tile = node('div', 'tile'), has = typeof t.value === 'number';
    tile.append(node('p', 'label', t.label), node('p', has ? 'value' : 'value none', shown(t.value, t.unit)), node('p', 'note', t.note));
    tiles.append(tile);
  }
  $('#glance').hidden = false;  // shown before the charts are drawn, so each chart can measure its own width
  glance = s; drawCharts();
  const numbers = $('#glance-numbers'); numbers.replaceChildren();
  if (stated.length) numbers.append(numbersTable('Key figures', [['Figure'], ['Value', true], ['Formula saved by the run']],
    s.tiles.map((t) => [t.label, shown(t.value, t.unit), t.formula || ''])));
  if (s.annual) numbers.append(numbersTable('Annual results', [['Line'], ['Latest year', true], ['Year before', true], ['XBRL tag']],
    s.annual.rows.map((r) => [r.label, shown(r.latest, 'USD'), shown(r.prior, 'USD'), r.tag])));
  if (s.marks) numbers.append(numbersTable('Verifier marks', [['Mark'], ['Rows', true]], MARK_NAMES.map(([key, name]) => [name, String(s.marks[key] || 0)])));
  if ((s.timing || []).length) numbers.append(numbersTable('Time by part', [['Part'], ['Time', true]], s.timing.map((t) => [t.part, duration(t.seconds)])));
}

let redraw = 0;
window.addEventListener('resize', () => { clearTimeout(redraw); redraw = setTimeout(drawCharts, 150); });

async function saved() {
  const runs = await (await fetch('/runs')).json();
  const select = $('#saved'); const keep = select.value;
  select.length = 1;
  runs.forEach((r) => { const o = document.createElement('option'); o.value = r.path; o.textContent = r.name; select.append(o); });
  select.value = keep;
}

async function setup() {
  const s = await (await fetch('/setup')).json();
  const box = $('#setup'); box.hidden = false; box.innerHTML = '';
  const fixes = s.lines.filter((l) => l.startsWith('FIX'));
  if (s.ok && !fixes.length) { box.className = 'setup good'; box.textContent = 'Desk setup passed the local checks.'; return; }
  if (!fixes.length) fixes.push('FIX   The setup check did not finish. Run check_pipeline.py in a terminal to see why.');
  box.className = 'setup bad';
  const head = document.createElement('strong'); head.textContent = 'Fix the setup before a run:'; box.append(head);
  const ul = document.createElement('ul');
  fixes.forEach((l) => { const li = document.createElement('li'); li.textContent = l.replace(/^FIX\\s+/, ''); ul.append(li); });
  box.append(ul);
}

$('#form').addEventListener('submit', async (e) => {
  e.preventDefault(); say('', ''); $('#message').style.whiteSpace = '';
  const body = { ticker: $('#ticker').value, peers: $('#peers').value, refresh_screen: $('#refresh-screen').value, registry: $('#registry').value, live: $('#live-run').checked, filed: $('#filed').value, review_model: $('#run-review-model').checked };
  const r = await fetch('/run', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });
  const answer = await r.json();
  if (!r.ok) { say(answer.error, 'bad'); return; }
  graph(); $('#timeline').innerHTML = ''; $('#log').textContent = '';
  $('#command').textContent = 'python ' + answer.command;
  clearReportDownload(); hideSummary(); placeRun(true); showStop(null); portfolioFor('');
  clearReviewDownloads(); reviewBusy(true); $('#review-results').replaceChildren();
  $('#review-message').textContent = 'Error review will start automatically after the desk finishes.';
  $('#report').innerHTML = '<p class="empty">The verified report appears here when the run ends.</p>';
  listen();
  portfolioAfterRun(source);  // the event source listen() just opened: its own done handler sets source to null
});

$('#stop').addEventListener('click', async () => {
  await fetch('/stop', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: '{}' });
});

$('#saved').addEventListener('change', (e) => { if (e.target.value) showReport(e.target.value); });
// A numbered mark in the report leads to its source: the closed block of sources opens before the page jumps to it.
$('#report').addEventListener('click', (e) => { if (e.target.closest('sup.src a') && $('#sources')) $('#sources').open = true; });

// ----- Your portfolio: the portfolio check (portfolio_fit.py) of the run whose report is open. The holdings live in
// these fields and in the one request that sends them: never in storage, a cookie, the address or form history.
const PORTFOLIO_MAX = 16384;
let portfolioFolder = '';
let portfolioView = 0;
let portfolioPending = false;

// A browser may refill a form after a reload; these fields start empty.
['#run-holdings', '#run-cash', '#run-as-of', '#portfolio-holdings', '#portfolio-cash', '#portfolio-as-of'].forEach((id) => { $(id).value = ''; });

function portfolioSay(text, kind) { const m = $('#portfolio-message'); m.textContent = text; m.className = 'message ' + (kind || ''); m.hidden = !text; }

function portfolioFolderOf(path) {
  // runs/live/<run>/final_report.md or runs/practice/<run>/final_report.md: a desk run. showReport opens the panel only
  // after the server served that report, and safe_report serves it only when the run's desk_run.json says complete.
  // The server checks the folder again on every request.
  const parts = String(path || '').split('/');
  const desk = parts.length === 4 && parts[0] === 'runs' && ['live', 'practice'].includes(parts[1]) && parts[3] === 'final_report.md';
  return desk && parts[2] && parts[2] !== '.' && parts[2] !== '..' ? parts.slice(0, 3).join('/') : '';
}

function portfolioFor(path) {
  const folder = portfolioFolderOf(path);
  $('#portfolio').hidden = !folder;
  if (folder === portfolioFolder) return;
  portfolioFolder = folder; portfolioView++;
  $('#portfolio-result').replaceChildren();
  const link = $('#portfolio-download'); link.hidden = true; link.removeAttribute('href');
  $('#portfolio-saved').length = 1;
  if (!portfolioPending) portfolioSay('', '');
  if (folder) portfolioSaved(folder).catch(() => {});
}

async function portfolioSaved(folder, open = '') {
  const r = await fetch('/portfolio/saved?folder=' + encodeURIComponent(folder));
  const list = r.ok ? await r.json() : [];
  if (folder !== portfolioFolder) return;
  const select = $('#portfolio-saved'); select.length = 1;
  list.forEach((entry) => { const o = document.createElement('option'); o.value = entry.name; o.textContent = entry.label; select.append(o); });
  select.value = list.some((entry) => entry.name === open) ? open : '';
}

async function portfolioShow(name) {
  const folder = portfolioFolder, view = ++portfolioView;
  const link = $('#portfolio-download'); link.hidden = true; link.removeAttribute('href');
  if (!name) { $('#portfolio-result').replaceChildren(); return; }
  const query = '?folder=' + encodeURIComponent(folder) + '&name=' + encodeURIComponent(name);
  try {
    const r = await fetch('/portfolio/saved' + query); const answer = await r.json();
    if (!r.ok) throw new Error('Saved check unavailable');
    if (view !== portfolioView) return;
    $('#portfolio-result').innerHTML = answer.html;  // The server escapes the result's text before it renders the Markdown.
    $('#portfolio-saved').value = name;
    link.href = '/portfolio/download' + query; link.hidden = false;
  } catch {
    if (view === portfolioView) { $('#portfolio-result').replaceChildren(); portfolioSay('That saved check could not be opened.', 'bad'); }
  }
}

function portfolioGiven(prefix) {
  return { holdings: $('#' + prefix + '-holdings').value, cash: $('#' + prefix + '-cash').value, as_of: $('#' + prefix + '-as-of').value };
}

function portfolioDone() { portfolioPending = false; $('#portfolio-check').disabled = false; }

async function portfolioStart(folder, given, waiting) {
  const body = JSON.stringify({ folder, holdings: given.holdings, cash: given.cash, as_of: given.as_of });
  if (new Blob([body]).size > PORTFOLIO_MAX) {
    portfolioSay('The holdings are too long for one check (16 KB). Remove rows or spaces.', 'bad'); portfolioDone(); return;
  }
  portfolioPending = true; $('#portfolio-check').disabled = true;
  for (;;) {
    let r, answer;
    try {
      r = await fetch('/portfolio', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body });
      answer = await r.json();
    } catch {
      portfolioSay('The page could not reach the portfolio check.', 'bad'); portfolioDone(); return;
    }
    if (r.status === 409 && waiting) {  // the run or its error review has not quite ended: ask again, keep the holdings
      portfolioSay('The portfolio check is waiting for the error review to end.', '');
      await new Promise((resume) => setTimeout(resume, 2000));
      continue;
    }
    if (!r.ok) { portfolioSay(answer.error || 'The portfolio check did not start.', 'bad'); portfolioDone(); return; }
    portfolioSay('Checking your portfolio against the desk rating and the team limits.', '');
    portfolioPoll(answer.job, folder);
    return;
  }
}

async function portfolioPoll(job, folder) {
  let state;
  try {
    const r = await fetch('/portfolio/status'); state = await r.json();
    if (!r.ok) throw new Error('Status unavailable');
  } catch { setTimeout(() => portfolioPoll(job, folder), 2000); return; }
  if (state.job === job && !state.done) { setTimeout(() => portfolioPoll(job, folder), 1000); return; }
  portfolioDone();
  const mine = state.job === job, saved = mine && !state.error && state.name;
  if (!mine) portfolioSay('The check ended. A saved result is in the list of saved checks.', '');
  else if (state.error) portfolioSay(state.error, 'bad');
  else if (folder !== portfolioFolder) portfolioSay('The check of ' + folder + ' is saved. Open that run to read it.', 'ok');
  else portfolioSay('Saved and checked. The rating in the report above is unchanged.', 'ok');
  if (folder !== portfolioFolder) return;
  await portfolioSaved(folder, saved ? state.name : '').catch(() => {});
  if (saved) portfolioShow(state.name);
}

function portfolioAfterRun(events) {
  // The run form's optional fields: when this run's report is verified and its error review has ended, they go to
  // the portfolio check, and into the panel's fields for what-if changes. They are never sent with the run.
  if (!events) return;
  events.addEventListener('done', async (e) => {
    const end = JSON.parse(e.data), given = portfolioGiven('run');
    const folder = end.code === 0 && end.verified ? portfolioFolderOf(end.verified) : '';
    if (!folder || !given.holdings.trim()) return;  // only when the holdings box is filled
    $('#portfolio-holdings').value = given.holdings; $('#portfolio-cash').value = given.cash; $('#portfolio-as-of').value = given.as_of;
    portfolioPending = true; $('#portfolio-check').disabled = true;
    portfolioSay('The portfolio check starts when the error review of this run ends.', '');
    while (end.review_started) {
      try { const state = await (await fetch('/review/status')).json(); if (state.done) break; } catch {}
      await new Promise((resume) => setTimeout(resume, 2000));
    }
    portfolioStart(folder, given, true);
  });
}

$('#portfolio-form').addEventListener('submit', (e) => {
  e.preventDefault();
  if (portfolioFolder && !portfolioPending) portfolioStart(portfolioFolder, portfolioGiven('portfolio'), false);
});

$('#portfolio-saved').addEventListener('change', (e) => { if (!portfolioPending) portfolioSay('', ''); portfolioShow(e.target.value); });

function showReview(result) {
  const box = $('#review-results'); box.replaceChildren();
  for (const [status, title] of [['confirmed', 'Confirmed errors'], ['unconfirmed', 'Unconfirmed errors']]) {
    const heading = document.createElement('h3'); heading.textContent = title; box.append(heading);
    const findings = result.findings.filter((f) => f.status === status);
    if (!findings.length) { const p = document.createElement('p'); p.textContent = 'None observed in completed checks.'; box.append(p); }
    for (const f of findings) {
      const article = document.createElement('article');
      const h = document.createElement('h4'); h.textContent = f.id + ': ' + f.type; article.append(h);
      for (const [label, value] of [['Where in the process', f.stage], ['Description', f.description],
          ['Observed', f.observed], ['Expected', f.expected], ['Why it happened', f.cause],
          ['Effect', f.effect], ['Uncertainty', f.uncertainty], ['Previous pattern', f.prior_pattern]]) {
        const p = document.createElement('p'); p.textContent = label + ': ' + value; article.append(p);
      }
      for (const ref of f.evidence) {
        const p = document.createElement('pre'); p.className = 'log';
        p.textContent = ref.path + ':' + ref.line + '\\n' + ref.quote; article.append(p);
      }
      box.append(article);
    }
  }
  const heading = document.createElement('h3'); heading.textContent = 'Review limits'; box.append(heading);
  const ul = document.createElement('ul');
  result.limits.forEach((text) => { const li = document.createElement('li'); li.textContent = text; ul.append(li); });
  box.append(ul);
  ['This is a learning exercise, not financial advice.',
   'AI assistance: ' + result.metadata.model + '. No human source verification is claimed.',
   'Any remaining errors are my own.'].forEach((text) => { const p = document.createElement('p'); p.textContent = text; box.append(p); });
}

function reviewBusy(on) {
  $('#review-start').disabled = on;
  $('#review-saved').disabled = on;
  $('#review-refresh').disabled = on;
}

function clearReviewDownloads() {
  reviewRequest++;
  $('#review-downloads').hidden = true;
  for (const kind of ['human', 'ai']) {
    const link = $('#review-download-' + kind); link.hidden = true; link.removeAttribute('href');
  }
}

function reviewDownloads(paths) {
  let available = false;
  for (const kind of ['human', 'ai']) {
    const link = $('#review-download-' + kind);
    link.hidden = !paths[kind];
    if (paths[kind]) {
      link.href = '/review/download?kind=' + kind + '&path=' + encodeURIComponent(paths[kind]);
      available = true;
    } else { link.removeAttribute('href'); }
  }
  $('#review-downloads').hidden = !available;
}

async function openSavedReview(path) {
  clearReviewDownloads();
  const request = reviewRequest;
  $('#review-results').replaceChildren();
  if (!path) { $('#review-message').textContent = 'Choose saved error reports or review a saved run.'; return; }
  $('#review-message').textContent = 'Opening saved error reports.';
  try {
    const r = await fetch('/review/saved?path=' + encodeURIComponent(path));
    if (!r.ok) throw new Error('Saved review unavailable');
    const saved = await r.json();
    if (request !== reviewRequest) return;
    $('#review-results').innerHTML = saved.html;  // The server escapes the saved report before rendering it.
    $('#review-folder').value = saved.entry.folder;
    $('#review-number').value = '';
    reviewDownloads(saved.entry);
    $('#review-message').textContent = 'Saved error reports: ' + saved.entry.folder + '. No new review was run.'
      + (!saved.entry.human ? ' No saved human report is available.' : '')
      + (!saved.entry.ai ? ' No saved AI prompt is available.' : '');
  } catch {
    if (request === reviewRequest) $('#review-message').textContent = 'Those saved error reports could not be opened.';
  }
}

async function savedReviews(openLatest = false, preferred = '') {
  const r = await fetch('/review/saved');
  if (!r.ok) throw new Error('Saved review list unavailable');
  const reviews = await r.json();
  const select = $('#review-saved'); const keep = select.value;
  select.length = 1;
  reviews.forEach((review) => {
    const option = document.createElement('option'); option.value = review.path;
    option.textContent = review.name + ' — ' + review.folder; select.append(option);
  });
  const match = preferred && reviews.find((review) => preferred.replaceAll('\\\\', '/').endsWith(review.path));
  select.value = match ? match.path : reviews.some((review) => review.path === keep) ? keep : reviews[0]?.path || '';
  if (openLatest) await openSavedReview(select.value);
}

function startAutomaticReview(code) {
  clearReviewDownloads(); $('#review-results').replaceChildren();
  busy(true); $('#stop').disabled = true; reviewBusy(true);
  reached('Intelligent review assistant');
  const message = (code === 0 ? 'Research completed.' : 'Research stopped.')
    + ' The Intelligent Review Assistant is reviewing the saved run.';
  say(message, code === 0 ? 'ok' : 'bad');
  $('#review-message').textContent = message;
  pollReview(reviewRequest, code);
}

async function pollReview(request, researchCode = null) {
  try {
    const r = await fetch('/review/status'); const state = await r.json();
    if (!r.ok) throw new Error('Review status unavailable');
    if (!state.done) { setTimeout(() => pollReview(request, researchCode), 1000); return; }
    reviewBusy(false);
    if (researchCode !== null) busy(false);
    if (request !== reviewRequest) { savedReviews().catch(() => {}); return; }
    $('#review-message').textContent = state.error || state.warning || (state.result
      ? 'Review complete. Both reports are ready to download. Original research files were preserved.'
      : 'No review result is available. Choose saved reports or review the saved run.');
    if (state.result) {
      showReview(state.result); reviewDownloads(state.result.outputs);
      savedReviews(false, state.result.outputs.human).catch(() => {});
    }
    if (researchCode !== null) {
      const research = researchCode === 0 ? 'Research completed.' : 'Research stopped.';
      const review = state.error ? ' Error review failed. ' + state.error : state.result
        ? ' Both error reports are ready.' + (state.warning ? ' ' + state.warning : '')
        : ' No error review result is available.';
      say(research + review, researchCode !== 0 || state.error || state.warning || !state.result ? 'bad' : 'ok');
    }
  } catch (error) {
    if (request === reviewRequest) {
      $('#review-message').textContent = 'Cannot read review status. Reconnecting; the server continues the review.';
      setTimeout(() => pollReview(request, researchCode), 2000);
    }
  }
}

$('#review-saved').addEventListener('change', (e) => openSavedReview(e.target.value));
$('#review-refresh').addEventListener('click', () => savedReviews(true).catch(() => {
  $('#review-message').textContent = 'Cannot read saved error reports.';
}));

$('#review-form').addEventListener('submit', async (e) => {
  e.preventDefault(); clearReviewDownloads(); $('#review-results').replaceChildren();
  const request = reviewRequest;
  reviewBusy(true);
  try {
    const r = await fetch('/review', { method: 'POST', headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({folder: $('#review-folder').value, record_number: $('#review-number').value, model: $('#review-model').checked}) });
    const response = await r.json();
    if (!r.ok) { $('#review-message').textContent = response.error; reviewBusy(false); return; }
    $('#review-message').textContent = 'Review in progress. Original research files will remain unchanged.';
    pollReview(request);
  } catch (error) { $('#review-message').textContent = 'Cannot start the review.'; reviewBusy(false); }
});

(async () => {
  graph(); saved(); setup();
  const s = await (await fetch('/status')).json();
  if (s.running) {
    clearReviewDownloads(); reviewBusy(true);
    $('#review-message').textContent = 'Error review will start automatically after the desk finishes.';
    $('#command').textContent = 'python ' + s.command; listen();
  } else if (s.review_started) {
    startAutomaticReview(s.code);
  } else if (s.review_error) {
    clearReviewDownloads(); $('#review-message').textContent = s.review_error; say(s.review_error, 'bad');
  } else {
    savedReviews(true).catch(() => { $('#review-message').textContent = 'Cannot read saved error reports.'; });
  }
})();
</script>
</body>
</html>
"""


class Server(ThreadingHTTPServer):
    """The page's server, alone on its port.

    Python's server sets SO_REUSEADDR, and on Windows that lets a second program listen on a port that is in use.
    Until 2026-11-22 a second start of the page printed the same address as the first and never moved to the next
    port: the browser kept talking to the old process, and the new window received nothing. On Windows the port is
    now taken for this process only, so the second start finds it in use and takes the next one.
    """
    allow_reuse_address = os.name != "nt"

    def server_bind(self) -> None:
        if os.name == "nt":
            import socket
            self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        super().server_bind()


def main() -> int:
    parser = argparse.ArgumentParser(description="Run the local group pipeline and read the final report")
    parser.add_argument("--port", type=int, default=PORT, help=f"The port to listen on (default {PORT}; the next free one if it is taken)")
    parser.add_argument("--no-browser", action="store_true", help="Do not open the browser")
    args = parser.parse_args()
    sys.stdout.reconfigure(errors="replace")
    server = None
    for port in range(args.port, args.port + 10):
        try:
            server = Server(("127.0.0.1", port), Page)
            break
        except (OSError, OverflowError):  # in use, or not a port number at all
            continue
    if server is None:
        print(f"No free port from {args.port} to {args.port + 9}. Give one with --port.", file=sys.stderr)
        return 1
    server.daemon_threads = True
    url = f"http://127.0.0.1:{server.server_address[1]}"
    print(f"The agent team's page is at {url}\nKeep this window open while you use it. To stop the page, press Ctrl+C or close the window.")
    if not args.no_browser:
        threading.Timer(0.8, webbrowser.open, [url]).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        if RUN and not RUN.done:
            RUN.process.terminate()
        server.server_close()
    return 0


if __name__ == "__main__":
    import utf8_mode
    utf8_mode.ensure()
    raise SystemExit(main())
