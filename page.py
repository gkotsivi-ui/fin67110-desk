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

ROOT = Path(__file__).resolve().parent
OUTPUT = ROOT / "output"
DESK_COMMAND = ROOT / "desk.py"
NODES = ["inputs", "seeker", "pick", "team", "worksheet", "final report"]


TICKER = re.compile(r"[A-Za-z][A-Za-z0-9.\-]{0,15}")
FILED = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}")
PORT = 8765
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
                                     f"Error review could not start ({type(exc).__name__}). Research files are preserved.")
            finally:
                self.code = code  # A finished research run already has its review job or a clear error.

    @property
    def done(self) -> bool:
        return self.code is not None


RUN: Run | None = None
RUN_LOCK = threading.Lock()
REVIEW_JOB = None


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
            self.error = f"Review stopped ({type(exc).__name__}). Check saved evidence and review configuration."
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


def render(path: Path) -> str:
    """The report as HTML. Its text is escaped first, so nothing in a filing or a model's reply becomes markup.

    Markdown then builds markup of its own from the report's text, and until 2026-11-22 that was left in: a link
    could be a script or a data address, an image was fetched from any host as soon as the report was shown,
    "2*3*4" was shown as 234, and a table row with one cell too many lost its last cells. Now a single star is
    text, a link is kept only when it is http or https, an image is shown as its words, and a table whose rows do
    not match its header is shown as plain text.
    """
    text = html.escape(path.read_text(encoding="utf-8-sig"), quote=False)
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
        routes = {"/": self.route_page, "/status": self.route_status, "/events": self.route_events, "/report": self.route_report, "/report/download": self.route_report_download, "/runs": self.route_runs, "/setup": self.route_setup,
                  "/review/status": self.route_review_status, "/review/download": self.route_review_download,
                  "/review/saved": self.route_review_saved}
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
        except (ValueError, RecursionError):
            self.send_json({"error": "Send JSON."}, HTTPStatus.BAD_REQUEST)
            return
        args, problem = arguments(body if isinstance(body, dict) else {})
        if problem:
            self.send_json({"error": problem}, HTTPStatus.BAD_REQUEST)
            return
        review_model = body.get("review_model", True) if isinstance(body, dict) else True
        if not isinstance(review_model, bool):
            self.send_json({"error": "Model review selection must be true or false."}, HTTPStatus.BAD_REQUEST)
            return
        with RUN_LOCK:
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
            if (RUN and not RUN.done) or (REVIEW_JOB and not REVIEW_JOB.done):
                self.send_json({"error": "A desk run or review is active. Wait for it to finish."}, HTTPStatus.CONFLICT)
                return
            REVIEW_JOB = ReviewJob(folder, number, use_model)
        self.send_json({"started": True}, HTTPStatus.ACCEPTED)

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
                        end = {"code": run.code, "verified": report_link(run.verified) if run.code == 0 else "",
                               "review_started": bool(getattr(run, "review", None)),
                               "review_error": getattr(run, "review_error", "")}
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
:root { --bg: #f6f7f9; --card: #ffffff; --text: #1d2330; --muted: #5d6677; --line: #dde1e8; --accent: #1f5fbf;
        --ok: #1b7a3d; --ok-bg: #e7f5ec; --bad: #b3261e; --bad-bg: #fbeaea; --warn: #8a5a00; --warn-bg: #fdf3dc; --now: #fff4cc; }
@media (prefers-color-scheme: dark) {
  :root { --bg: #14171c; --card: #1c2027; --text: #e6e9ef; --muted: #9aa3b2; --line: #2e3440; --accent: #7aa8ff;
          --ok: #6fd18f; --ok-bg: #16301f; --bad: #ff8a80; --bad-bg: #3a1c1c; --warn: #f2c66d; --warn-bg: #3a2f14; --now: #3a3416; }
}
* { box-sizing: border-box; }
[hidden] { display: none !important; }
body { margin: 0; background: var(--bg); color: var(--text); font: 15px/1.5 system-ui, -apple-system, "Segoe UI", sans-serif; }
main { max-width: 1100px; margin: 0 auto; padding: 24px 16px 64px; }
h1 { font-size: 24px; margin: 0 0 4px; }
.sub { color: var(--muted); margin: 0 0 20px; }
.card { background: var(--card); border: 1px solid var(--line); border-radius: 10px; padding: 16px; margin-bottom: 16px; }
.card h2 { font-size: 16px; margin: 0 0 12px; }
form .row { display: grid; grid-template-columns: repeat(auto-fit, minmax(180px, 1fr)); gap: 12px; }
label { display: block; font-weight: 600; font-size: 13px; margin-bottom: 4px; }
label span { font-weight: 400; color: var(--muted); }
input { width: 100%; padding: 8px 10px; border: 1px solid var(--line); border-radius: 6px; background: var(--bg); color: var(--text); font: inherit; }
.buttons { display: flex; gap: 8px; align-items: center; margin-top: 12px; flex-wrap: wrap; }
button { padding: 8px 18px; border-radius: 6px; border: 1px solid var(--accent); background: var(--accent); color: #fff; font: inherit; font-weight: 600; cursor: pointer; }
button.quiet { background: transparent; color: var(--accent); }
button:disabled { opacity: .5; cursor: default; }
.hint { color: var(--muted); font-size: 13px; }
.message { margin-top: 10px; padding: 8px 10px; border-radius: 6px; }
.message.bad { background: var(--bad-bg); color: var(--bad); }
.message.ok { background: var(--ok-bg); color: var(--ok); }
.setup { padding: 10px 14px; border-radius: 8px; margin-bottom: 16px; font-size: 14px; }
.setup.good { background: var(--ok-bg); color: var(--ok); }
.setup.bad { background: var(--warn-bg); color: var(--warn); }
.setup ul { margin: 6px 0 0 18px; padding: 0; }
ol.graph { list-style: none; display: flex; flex-wrap: wrap; gap: 8px; padding: 0; margin: 0 0 12px; }
ol.graph li { border: 1px solid var(--line); border-radius: 999px; padding: 4px 12px; color: var(--muted); font-size: 14px; }
ol.graph li .n { font-weight: 700; margin-right: 6px; }
ol.graph li.ran { border-color: var(--ok); color: var(--ok); }
ol.graph li.now { border-color: var(--warn); color: var(--text); background: var(--now); }
ol.timeline { margin: 0; padding-left: 22px; }
ol.timeline li { margin: 2px 0; }
ol.timeline li time { color: var(--muted); font-size: 12px; margin-left: 8px; }
.command { font-family: ui-monospace, Consolas, monospace; font-size: 13px; color: var(--muted); margin: 0 0 8px; word-break: break-all; }
details summary { cursor: pointer; color: var(--accent); }
pre.log { max-height: 320px; overflow: auto; background: var(--bg); border: 1px solid var(--line); border-radius: 6px; padding: 10px; font-size: 12px; white-space: pre-wrap; word-break: break-word; }
.report-head { display: flex; justify-content: space-between; align-items: center; gap: 12px; flex-wrap: wrap; }
.report-head a { padding: 6px 10px; border: 1px solid var(--accent); border-radius: 6px; color: var(--accent); font-weight: 600; text-decoration: none; }
.report-head select { padding: 6px 8px; border-radius: 6px; border: 1px solid var(--line); background: var(--bg); color: var(--text); font: inherit; max-width: 100%; }
#report { overflow-x: auto; }
#report table { border-collapse: collapse; font-size: 13px; margin: 8px 0 16px; }
#report th, #report td { border: 1px solid var(--line); padding: 4px 8px; vertical-align: top; text-align: left; }
#report th { background: var(--bg); }
#report h1 { font-size: 22px; } #report h2 { font-size: 18px; margin-top: 28px; } #report h3 { font-size: 15px; }
#report p.insight { border-left: 4px solid var(--accent); padding: 6px 10px; background: var(--bg); border-radius: 4px; }
.mark-correct { color: var(--ok); } .mark-wrong { color: var(--bad); } .mark-unsupported { color: var(--warn); } .mark-not-checked { color: var(--muted); }
.empty { color: var(--muted); }
</style>
</head>
<body>
<main>
<h1>Equity research desk</h1>
<p class="sub">Run this repository's seeker, team, worksheet, and blocking hook from one command.</p>
<p><a href="#intelligent-review">Intelligent review assistant and downloads</a></p>
<div id="setup" class="setup" hidden></div>

<section class="card">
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
<div class="buttons">
<button id="run" type="submit">Run</button>
<button id="stop" type="button" class="quiet" disabled>Stop</button>
<span class="hint">A run calls the model with the key in .env, which costs a little, and takes several minutes.</span>
</div>
<div id="message" class="message" hidden></div>
</form>
</section>

<section class="card">
<h2>Desk execution order</h2>
<p id="command" class="command"></p>
<ol id="graph" class="graph"></ol>
<ol id="timeline" class="timeline"></ol>
<p id="idle" class="empty">Each desk part appears here when it starts.</p>
<details><summary>Everything the run prints</summary><pre id="log" class="log"></pre></details>
</section>

<section class="card">
<div class="report-head"><h2>Final report</h2><a id="download-report" hidden download>Download report</a><a href="#intelligent-review">Error review reports</a><select id="saved"><option value="">Open a saved report</option></select></div>
<div id="report"><p class="empty">The verified team report and worksheet view appear here after the final output check passes.</p></div>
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

function busy(on) { $('#run').disabled = on; $('#stop').disabled = !on; }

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
    if (end.code === 0 && end.verified) { say('Research completed. The final report is below.', 'ok'); }
    else {
      const last = $('#log').textContent.trim().split('\\n').slice(-6).join('\\n');
      say(`The run stopped (exit code ${end.code}). Its last lines:\\n${last}`, 'bad');
      $('#message').style.whiteSpace = 'pre-wrap';
    }
    if (end.review_started) startAutomaticReview(end.code);
    else {
      busy(false); reviewBusy(false);
      $('#review-message').textContent = end.review_error || 'No automatic review result is available.';
      if (end.review_error) say('Research ended (exit code ' + end.code + '). ' + end.review_error, 'bad');
    }
    if (end.code === 0 && end.verified) { await saved(); showReport(end.verified); }
  });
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
    if (request === reportRequest) $('#report').innerHTML = '<p class="empty">That report could not be opened.</p>';
    return;
  }
  if (request !== reportRequest) return;
  $('#report').innerHTML = text;  // The server escapes the report's text before it renders the Markdown.
  const marks = { 'correct': 'mark-correct', 'wrong': 'mark-wrong', 'unsupported': 'mark-unsupported', 'not checked': 'mark-not-checked' };
  document.querySelectorAll('#report strong').forEach((s) => { const c = marks[s.textContent.trim()]; if (c) s.classList.add(c); });
  document.querySelectorAll('#report p').forEach((p) => { if (p.textContent.startsWith('Insight:')) p.classList.add('insight'); });
  $('#saved').value = path;
  const link = $('#download-report');
  link.href = '/report/download?path=' + encodeURIComponent(path);
  link.hidden = false;
}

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
  clearReportDownload();
  clearReviewDownloads(); reviewBusy(true); $('#review-results').replaceChildren();
  $('#review-message').textContent = 'Error review will start automatically after the desk finishes.';
  $('#report').innerHTML = '<p class="empty">The verified report appears here when the run ends.</p>';
  listen();
});

$('#stop').addEventListener('click', async () => {
  await fetch('/stop', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: '{}' });
});

$('#saved').addEventListener('change', (e) => { if (e.target.value) showReport(e.target.value); });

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
  const message = (code === 0 ? 'Research completed.' : 'Research stopped (exit code ' + code + ').')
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
      const research = researchCode === 0 ? 'Research completed.' : 'Research stopped (exit code ' + researchCode + ').';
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
