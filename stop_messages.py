"""What the page tells a reader when a run stops: what happened, what is kept, and what to do next.

The desk stops a run that cannot be finished correctly, names the part and prints the error. That line is
written for the team. This module reads it and chooses a plain explanation from one table. It changes nothing
about when or whether a run stops, and the desk's own lines stay available as technical details.

Only the line the desk prints as its error is read ("Error: Part team failed: ..."). Any other output, a
Python traceback included, gets the one general explanation: a rule never guesses from a line it was not
written for.
"""
from __future__ import annotations

import re

DETAIL = 4000  # characters: the most the technical details hold
LINE = 500     # characters: the most they hold of one line
LAST = 8       # the lines of output they end with

PART_ERROR = re.compile(r"Error: (?:Replay part|Part) (.+?) failed: (.*)")
RESUME = "To finish this run without running the team again:"
# The desk's parts, in the words the page uses for them.
PARTS = {
    "inputs": "reading its inputs",
    "seeker": "the screen that ranks companies",
    "pick": "choosing the company",
    "team": "the analyst team",
    "worksheet": "the worksheet",
    "final report": "the final report",
}
AGAIN = "Run again. If it stops the same way, give the technical details below to a team member."
TEAM = "This one needs a team member: give them the technical details below."

# One row for each stop the page explains: its key, what the desk's error text holds, what happened, what to do.
# The first row that matches is used, so a narrower cause stands above a wider one.
RULES = (
    ("credit", r"credit balance is too low|insufficient_quota|exceeded your current quota",
     "The model provider turned the request down because the account behind the key in .env has no credit left.",
     "Add credit with the model provider, then run again."),
    ("key", r"authentication_error|invalid x-api-key|invalid api key|incorrect api key|\b401\b",
     "The model provider did not accept the key in .env.",
     "Check the key in .env against the setup steps in the README, then run again."),
    ("busy", r"rate_limit|rate limit|\b429\b|overloaded|\b529\b|\b503\b|service unavailable|internal server error",
     "The model provider was too busy to answer, or asked the desk to slow down.",
     "Wait a few minutes, then run again."),
    ("sec", r"sec\.gov|\bedgar\b",
     "SEC EDGAR did not give the desk a filing it asked for.",
     "Check the ticker and the User-Agent line in .env, then run again."),
    ("connection", r"connection error|connection (?:was )?(?:reset|aborted|refused)|timed out|timeout|getaddrinfo|name resolution|max retries exceeded",
     "The connection to an outside service dropped while the desk was working.",
     "Check the internet connection, then run again."),
    ("verifier", r"verifier rejected a claim",
     "The Verifier found a figure in the draft report that it could not match to its source. The desk stops here: it does not publish a figure it cannot support.",
     AGAIN),
    ("arithmetic", r"calculated fact differs from its input arithmetic",
     "A figure computed in code did not match its own inputs when it was checked again, so the desk stopped before using it.",
     TEAM),
    ("role", r"role claims still fail after repairs|must select the latest saved draft",
     "One of the desk's roles wrote a draft that broke the desk's rules for quoting figures, and its correction did not fix it.",
     AGAIN),
    ("worksheet_source", r"does not match its source|no supported source|cannot be established from",
     "The worksheet held a number that could not be traced to a saved source or calculation, so the desk stopped before the final report.",
     AGAIN),
    ("no_pick", r"no ranked ticker",
     "The screen ran but ranked no company, so there was nothing to research.",
     "Enter a ticker and run again."),
    ("ticker", r"invalid ticker|selected ticker is invalid",
     "The ticker was not in a form the desk reads.",
     "Enter the company's U.S. exchange symbol, then run again."),
)


def folder(lines: list[str]) -> str:
    """The run folder the desk reported, from "runs" down and never the path above it; or an empty string."""
    for line in reversed(lines):
        if line.startswith("Saved run: "):
            parts = [part for part in re.split(r"[\\/]+", line[len("Saved run: "):].strip()) if part]
            return "/".join(parts[-3:]) if len(parts) >= 3 and parts[-3] == "runs" else ""
    return ""


def explain(lines: list[str], code: int | None) -> dict[str, str]:
    """The explanation of a run that ended with no final report: key, title, what, kept, next and detail."""
    lines = [line for line in lines if isinstance(line, str)]
    named = [found for found in map(PART_ERROR.fullmatch, lines) if found]
    plain = [line[len("Error: "):] for line in lines if line.startswith("Error: ") and not PART_ERROR.fullmatch(line)]
    part, error = (named[-1].group(1), named[-1].group(2)) if named else ("", plain[-1] if plain else "")
    person = code == 130 or any(line == "Stopped." or line.startswith("Stopped in part ") for line in lines)
    title, key, what, then = "The run stopped before it finished", "unknown", "", AGAIN
    if person:
        title, key = "The run was stopped", "stopped"
        what, then = "The run was stopped before it finished, from this page or from the keyboard.", "Run again when you are ready."
    elif code == 0:
        title, key = "The run ended without a final report", "no_report"
        what = "The desk ended without an error and without a final report."
    else:
        rule = next((rule for rule in RULES if error and re.search(rule[1], error[:LINE * 4], re.I)), None)
        if rule:
            key, what, then = rule[0], rule[2], rule[3]
        elif part:
            where = PARTS.get(part) or ("a part named " + part if re.fullmatch(r"[A-Za-z][A-Za-z ]{0,39}", part) else "one of its parts")
            key, what = "part", f"The desk stopped in {where} and could not finish."
        else:
            what = "The desk stopped before it finished, and this page has no explanation for the reason."
    saved = folder(lines)
    kept = f"Everything the run saved before it stopped is kept in {saved}." if saved else "The run did not report a saved folder."
    resume = next((line for line in reversed(lines) if RESUME in line), "")
    if resume and not person:
        then += (" The team's report is already finished and checked, so this run can be completed without running the team again:"
                 " the command is in the technical details.")
    shown = lines[-LAST:]
    for line in (resume, named[-1].group(0) if named else ""):
        if line and line not in shown:
            shown.insert(0, line)
    detail = "\n".join(["Exit code " + str(code) if isinstance(code, int) else "Exit code not reported", *(line[:LINE] for line in shown)])
    return {"key": key, "title": title, "what": what, "kept": kept, "next": then, "detail": detail[:DETAIL]}
