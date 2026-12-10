#!/usr/bin/env python3
"""The base rate from WRDS (Week 5): the median absolute price reaction to a company's earlier earnings releases.

The course asks for it under the hit-rate table of the product manual. For the eight earnings releases (8-K,
Item 2.02) before a reference release, the reaction is the change from the last official close at or before the
EDGAR "Accepted" time to the first official close after it. The window is the hit-rate table's own
(view_record.close_window), so the two numbers are measured the same way.

The closes come from WRDS: from CRSP's daily stock file, the course's source, unless --closes compustat names
Compustat's daily security file. That one is for releases CRSP does not hold yet: a school's CRSP file can end
with the last calendar year (seen 2026-12-10: it held no day of 2026). --compare says whether the two agree.

WRDS forbids its data in AI tools (AGENTS.md, rule 2), so the command has four ways to run:

  python base_rate.py TICKER --releases   the eight releases and their windows, from SEC EDGAR only. No WRDS.
  python base_rate.py TICKER --check      asks WRDS too, and prints counts and PASS or FAIL. No close, no
                                          reaction and no median is printed. This is the one an AI session may run.
  python base_rate.py TICKER --compare    asks WRDS for both files, and prints how many days both hold and on how
                                          many of them the two closes are equal to the cent, with PASS or FAIL.
                                          No value is printed, so an AI session may run this one too.
  python base_rate.py TICKER              one row per release with its two closes, and the median absolute
                                          reaction. A team member runs this one, in their own terminal, and
                                          recomputes one row by hand before the median goes in the manual.

The reference release is the newest one unless --reference gives another 8-K's accession number: give the one
the team's run read. --closes compustat goes with --check or with the last way. Nothing is saved: the closes
are printed for the hand check and kept nowhere.

Setup, once, by a team member whose WRDS account is approved. The wrds package goes in its own environment,
.venv-wrds, and "python" above is that environment's Python. Do not install it in .venv-desk: wrds 3.5.0 needs
an older pandas than the desk pins, and pip would replace the desk's (seen 2026-12-10).

  Windows:  py -3.13 -m venv .venv-wrds
            .venv-wrds\\Scripts\\python -m pip install -r requirements-wrds.txt
            .venv-wrds\\Scripts\\python base_rate.py TICKER --check
  Mac:      python3.13 -m venv .venv-wrds
            .venv-wrds/bin/python -m pip install -r requirements-wrds.txt
            .venv-wrds/bin/python base_rate.py TICKER --check

Then WRDS_USERNAME and WRDS_PASSWORD in .env, typed by that member.
"""
from __future__ import annotations

import argparse
import math
import os
import re
import statistics
import sys
import time
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any

from lab02_desk import DATA, SEC, Desk, env_path, html_to_text, is_placeholder, load_dotenv, user_agent_problem
from view_record import EASTERN, close_window

COUNT = 8  # the course's number of earlier releases
PAUSE = 0.3  # seconds between requests to SEC EDGAR, well under its limit of 10 a second
ACCESSION = r"\d{10}-\d{2}-\d{6}"
STAMP = "%Y-%m-%d %H:%M:%S"
# Where the closes come from on WRDS. Each query names its three columns the same way, so one rule reads both.
# CRSP's daily stock file, in its current (CIZ) form, is the course's source. Compustat's daily security file is
# for days CRSP does not hold yet. Both queries ran against WRDS on 2026-12-10; a table or column WRDS renames
# later stops the run at "the WRDS query".
SOURCES = {
    "crsp": {"name": "CRSP", "file": "CRSP daily stock file (WRDS)",
             "sql": "select permno as security, dlycaldt as day, dlyprc as close from crsp.dsf_v2 "
                    "where ticker = %(ticker)s and dlycaldt between %(start)s and %(end)s"},
    "compustat": {"name": "Compustat", "file": "Compustat daily security file (WRDS)",
                  "sql": "select gvkey || '-' || iid as security, datadate as day, prccd as close from comp.secd "
                         "where tic = %(ticker)s and datadate between %(start)s and %(end)s"},
}


class Stop(Exception):
    """A part that failed: its name and why. The run stops and says both."""
    def __init__(self, part: str, why: str) -> None:
        super().__init__(f"{part}: {why}")
        self.part = part


def setting(name: str) -> str:
    value = os.environ.get(name) or load_dotenv().get(name, "")
    return "" if is_placeholder(value) else value


# ----- SEC EDGAR: which releases, and when each was accepted -----

def is_release(row: dict[str, str], desk: Desk) -> bool:
    """An earnings release is an 8-K with Item 2.02, the desk's own rule (lab02_desk.select_filings). An amended
    8-K (8-K/A) is not counted. The document is read only when EDGAR lists no items for the filing."""
    if row["form"] != "8-K":
        return False
    if row["items"]:
        return "2.02" in row["items"].split(",")
    body = desk.get_text(desk.filing_url(row, row["primaryDocument"]))
    time.sleep(PAUSE)
    return bool(re.search(r"Item\s+2\.02\b", html_to_text(body), re.I))


def pick(releases: list[dict[str, str]], reference: str | None, count: int = COUNT) -> list[dict[str, str]] | None:
    """The `count` releases before the reference one, newest first. The reference is the newest release when none
    is given. None when the list does not yet hold that many: the caller reads older filings and asks again."""
    ordered = sorted(releases, key=lambda r: (r["filingDate"], r["acceptanceDateTime"]), reverse=True)
    if not ordered:
        return None
    at = 0 if reference is None else next((i for i, r in enumerate(ordered) if r["accessionNumber"] == reference), None)
    if at is None:
        return None
    earlier = ordered[at + 1:at + 1 + count]
    return earlier if len(earlier) == count else None


def earlier_releases(desk: Desk, ticker: str, reference: str | None, count: int = COUNT) -> list[dict[str, str]]:
    """The releases before the reference, from the company's EDGAR filing list; older lists are read only when needed."""
    companies = desk.get_json(f"{SEC}/files/company_tickers.json")
    match = next((v for v in companies.values() if v["ticker"].upper() == ticker), None)
    if not match:
        raise Stop("the ticker", f"{ticker} is not in SEC EDGAR's company_tickers.json")
    desk.cik = f"{int(match['cik_str']):010d}"
    time.sleep(PAUSE)
    submissions = desk.get_json(f"{DATA}/submissions/CIK{desk.cik}.json")
    releases = [r for r in desk.filing_rows(submissions["filings"]["recent"]) if is_release(r, desk)]
    chosen = pick(releases, reference, count)
    for file in submissions["filings"].get("files", []):
        if chosen:
            break
        time.sleep(PAUSE)
        releases += [r for r in desk.filing_rows(desk.get_json(f"{DATA}/submissions/{file['name']}")) if is_release(r, desk)]
        chosen = pick(releases, reference, count)
    if not chosen:
        named = f"the 8-K {reference}" if reference else "the newest earnings release"
        raise Stop("the releases", f"EDGAR does not list {count} earnings releases (8-K, Item 2.02) before {named}, "
                                   "or that 8-K is not an earnings release of this company")
    return chosen


def window_days(accepted: str) -> tuple[date, date]:
    """The trading days of the last close at or before an Eastern "Accepted" time and of the first close after it."""
    before, after = close_window(datetime.strptime(accepted, STAMP).replace(tzinfo=EASTERN))
    return before.astimezone(EASTERN).date(), after.astimezone(EASTERN).date()


def with_windows(desk: Desk, releases: list[dict[str, str]]) -> list[dict[str, Any]]:
    """Each release with its Accepted time from its EDGAR index page, in Eastern time, and its two close days.
    A release whose index page shows no Accepted time stops the run: the filing list's own time is not used."""
    rows = []
    for release in releases:
        time.sleep(PAUSE)
        desk.fetch_index_acceptance(release)
        accepted = release.get("accepted_index", "")
        if not accepted:
            raise Stop("the Accepted times", f"EDGAR's index page for {release['accessionNumber']} shows none")
        before, after = window_days(" ".join(accepted.split()))
        rows.append({"accession": release["accessionNumber"], "accepted": " ".join(accepted.split()), "before": before, "after": after})
    return rows


# ----- WRDS (CRSP): the closes. Nothing here prints a value. -----

def scrub(text: Any, secrets: tuple[str, ...]) -> str:
    """An error's words with the login taken out."""
    words = str(text)
    for secret in secrets:
        if secret:
            words = words.replace(secret, "[hidden]")
    return words[:500]


def wrds_closes(ticker: str, start: date, end: date, source: str = "crsp") -> dict[date, float]:
    """The official daily closes from one of SOURCES on WRDS, by day. CRSP writes a day without a trade as a negative
    price, the middle of the bid and the ask; its size is kept, as CRSP's users do. One ticker must be one security."""
    if source not in SOURCES:
        raise Stop("the closes' source", f"{source} is not one of: {', '.join(sorted(SOURCES))}")
    user, password = setting("WRDS_USERNAME"), setting("WRDS_PASSWORD")
    if not user or not password:
        raise Stop("the WRDS login", "WRDS_USERNAME and WRDS_PASSWORD are not both in .env. A team member adds them; "
                                     "the password is never typed into an AI session")
    try:
        import wrds
    except ImportError:
        raise Stop("the wrds package", "it is not installed in this Python. Run this file with the Python of .venv-wrds; "
                                       "its first lines say how to make that environment from requirements-wrds.txt") from None
    try:
        connection = wrds.Connection(wrds_username=user, wrds_password=password)
    except Exception as error:  # an EOFError too: with a refused login the package asks at the keyboard
        raise Stop("the WRDS connection", f"{type(error).__name__}: {scrub(error, (user, password))}. "
                                          "WRDS may also want a Duo approval the first time from a new computer") from None
    try:
        frame = connection.raw_sql(SOURCES[source]["sql"], params={"ticker": ticker, "start": start, "end": end})
    except Exception as error:
        raise Stop("the WRDS query", f"{type(error).__name__}: {scrub(error, (user, password))}") from None
    finally:
        try:
            connection.close()
        except Exception:
            pass
    return closes_from(frame.to_dict("records"))


def closes_from(records: list[dict[str, Any]]) -> dict[date, float]:
    """{day: close} from a source's rows. Rows of two securities under one ticker stop the run; a price that is
    missing, zero or not a number is left out, and so is a day the source gives twice with two prices."""
    securities = {record["security"] for record in records}
    if len(securities) > 1:
        raise Stop("the WRDS query", f"the ticker names {len(securities)} securities in the source over these dates, not one")
    closes: dict[date, float] = {}
    twice = set()
    for record in records:
        try:
            day = date.fromisoformat(str(record["day"])[:10])
            close = abs(float(record["close"]))
        except (KeyError, TypeError, ValueError):
            continue
        if not math.isfinite(close) or close <= 0:
            continue
        if day in closes and closes[day] != close:
            twice.add(day)
        closes[day] = close
    return {day: close for day, close in closes.items() if day not in twice}


# ----- the arithmetic -----

def reaction(before_close: float, after_close: float) -> float:
    """The change from the close before to the close after, in percent."""
    return (after_close / before_close - 1) * 100


def with_reactions(rows: list[dict[str, Any]], closes: dict[date, float]) -> list[dict[str, Any]]:
    """Each row with its two closes and its reaction; None for a close the source does not have, and then no reaction."""
    done = []
    for row in rows:
        first, last = closes.get(row["before"]), closes.get(row["after"])
        change = reaction(first, last) if first is not None and last is not None else None
        done.append({**row, "before_close": first, "after_close": last, "reaction": change})
    return done


def median_absolute(rows: list[dict[str, Any]], count: int = COUNT) -> float | None:
    """The median of the reactions' sizes. None unless every one of the `count` releases has a reaction:
    a median of fewer is another number, and the manual would not say so."""
    sizes = [abs(row["reaction"]) for row in rows if row["reaction"] is not None]
    return statistics.median(sizes) if len(sizes) == count == len(rows) else None


def agreement(first: dict[date, float], second: dict[date, float]) -> tuple[int, int]:
    """How many days both sources hold, and on how many of those their closes are equal to the cent."""
    both = set(first) & set(second)
    return len(both), sum(abs(first[day] - second[day]) < 0.005 for day in both)


# ----- what is printed -----

def releases_table(rows: list[dict[str, Any]]) -> str:
    """From SEC EDGAR only: no close is in it."""
    lines = ["| 8-K accession | Accepted (Eastern) | Close before | Close after |", "|---|---|---|---|"]
    lines += [f"| {r['accession']} | {r['accepted']} | {r['before']} | {r['after']} |" for r in rows]
    return "\n".join(lines)


def counts(rows: list[dict[str, Any]], count: int = COUNT, source: str = "crsp") -> tuple[str, bool]:
    """Counts and PASS or FAIL: what an AI session may see of a WRDS run."""
    found = sum(r[k] is not None for r in rows for k in ("before_close", "after_close"))
    reactions = sum(r["reaction"] is not None for r in rows)
    passed = len(rows) == count and reactions == count and median_absolute(rows, count) is not None
    lines = [f"releases with an Accepted time: {len(rows)} of {count}",
             f"closes found in {SOURCES[source]['name']}: {found} of {2 * len(rows)}",
             f"reactions computed: {reactions} of {count}",
             "median absolute reaction: " + ("computed, not printed" if passed else "not computed"),
             "PASS" if passed else "FAIL"]
    return "\n".join(lines), passed


def compared(crsp: dict[date, float], compustat: dict[date, float]) -> tuple[str, bool]:
    """Counts and PASS or FAIL for the two sources' closes: what an AI session may see of the comparison.
    No day in common is a FAIL: nothing was compared."""
    both, same = agreement(crsp, compustat)
    passed = both > 0 and same == both
    lines = [f"days with a close: CRSP {len(crsp)}, Compustat {len(compustat)}, both {both}",
             f"closes equal to the cent on the days both have: {same} of {both}",
             "PASS" if passed else "FAIL"]
    return "\n".join(lines), passed


def values_table(rows: list[dict[str, Any]], count: int = COUNT, source: str = "crsp") -> str:
    """One row per release with its closes, and the median. Licensed values: a team member's terminal only."""
    def money(value: float | None) -> str:
        return "not available" if value is None else f"{value:.2f}"
    lines = ["| 8-K accession | Accepted (Eastern) | Close before | Close after | Reaction |", "|---|---|---|---|---|"]
    for r in rows:
        change = "not computed" if r["reaction"] is None else f"{r['reaction']:+.4f}%"
        lines.append(f"| {r['accession']} | {r['accepted']} | {r['before']}: {money(r['before_close'])} "
                     f"| {r['after']}: {money(r['after_close'])} | {change} |")
    median = median_absolute(rows, count)
    reactions = sum(r["reaction"] is not None for r in rows)
    lines.append("")
    lines.append(f"Median absolute reaction over {count} releases: {median:.4f}%" if median is not None else
                 f"Median absolute reaction: not computed. {reactions} of {count} releases have both closes in {SOURCES[source]['name']}.")
    lines.append(f"Source: {SOURCES[source]['file']}, official closes; SEC EDGAR for the Accepted times.")
    lines.append("Recompute one row by hand before the median goes in the manual. Do not paste this table anywhere: "
                 "the closes are licensed. The median alone goes under the hit-rate table.")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="The median absolute price reaction to a company's eight earlier earnings releases, with closes from WRDS.")
    parser.add_argument("ticker", help="The ticker, as EDGAR gives it")
    parser.add_argument("--reference", help="Accession number of the 8-K the team's run read; the eight releases before it are used. Default: the newest release")
    parser.add_argument("--closes", choices=sorted(SOURCES), default="crsp",
                        help="The WRDS file the closes come from. Default: crsp, the course's source; compustat is for days CRSP does not hold yet")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--releases", action="store_true", help="Print the releases and their windows from SEC EDGAR; do not ask WRDS")
    mode.add_argument("--check", action="store_true", help="Ask WRDS, and print counts and PASS or FAIL only, never a value")
    mode.add_argument("--compare", action="store_true", help="Ask WRDS for both files, and print how many days both hold and on how many their closes agree; never a value")
    args = parser.parse_args(argv)
    if args.reference and not re.fullmatch(ACCESSION, args.reference):
        parser.error("--reference is an accession number, as in 0000000000-26-000000")
    ticker = args.ticker.strip().upper()
    agent = setting("SEC_USER_AGENT")
    problem = user_agent_problem(agent, env_path())
    if problem:
        print(problem, file=sys.stderr)
        return 2
    try:
        desk = Desk(agent, Path("."))
        try:
            rows = with_windows(desk, earlier_releases(desk, ticker, args.reference))
        except Stop:
            raise
        except Exception as error:  # the network, or a page EDGAR did not give
            raise Stop("SEC EDGAR", f"{type(error).__name__}: {error}") from None
        if args.releases:
            print(releases_table(rows))
            print(f"\n{len(rows)} earnings releases before " + (args.reference or "the newest one") + ", from SEC EDGAR. WRDS was not asked.")
            return 0
        start, end = min(r["before"] for r in rows) - timedelta(days=1), max(r["after"] for r in rows) + timedelta(days=1)
        if args.compare:
            found = {name: wrds_closes(ticker, start, end, name) for name in SOURCES}
        else:
            rows = with_reactions(rows, wrds_closes(ticker, start, end, args.closes))
    except Stop as stop:
        print(f"Stopped at {stop}", file=sys.stderr)
        if args.check or args.compare:
            print("FAIL")
        return 1
    if args.compare:
        text, passed = compared(found["crsp"], found["compustat"])
        print(text)
        return 0 if passed else 1
    if args.check:
        text, passed = counts(rows, source=args.closes)
        print(text)
        return 0 if passed else 1
    print(values_table(rows, source=args.closes))
    # The course's three-line footer, last.
    print("\nThis is a learning exercise, not financial advice.\n\n"
          f"AI assistance: {setting('AI_TOOLS') or 'Claude Code'}. I verified the sources myself; the judgments are mine.\n\n"
          "Any remaining errors are my own.")
    return 0 if median_absolute(rows) is not None else 1


if __name__ == "__main__":
    raise SystemExit(main())
