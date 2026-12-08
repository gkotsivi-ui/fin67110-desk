"""The numbers the page draws above a final report: tiles, three charts and the table behind them.

Every figure is read from the files a finished run saved (facts.json, calculated_facts.json, the timings folder,
desk_run.json, view.json and the final report's own tables). Nothing here calls a model, a price vendor or the
network, and nothing is estimated: a figure the run did not save is left out, and the page says "Not stated".
"""
from __future__ import annotations

import json
import math
import re
from pathlib import Path
from typing import Any

FILE_LIMIT = 5_000_000  # bytes: a saved JSON file larger than this is not a desk file
TIMING_FILES = 2000
TEXT = 160
LONGEST = 7 * 86400.0  # seconds: a part timed longer than a week is a damaged file, not a part
SLACK = 50_000_000  # nanoseconds: the clock that stamps a timing file is read just after the part's own timer
MARKS = ("correct", "wrong", "unsupported", "not checked")

# The tiles, in the order shown: the key in calculated_facts.json's metrics, and the words on the tile.
TILES = (
    ("revenue_growth", "Revenue growth", "Latest fiscal year against the year before"),
    ("operating_margin", "Operating margin", "Operating income over revenue"),
    ("return_on_average_equity", "Return on average equity", "Net income over average equity"),
    ("debt_to_equity", "Debt to equity", "Debt, as this run defined it, over stockholders' equity"),
    ("free_cash_flow", "Free cash flow", "Cash from operations less capital spending"),
    ("pe", "Price to earnings", "Last close before the filing over annual diluted EPS"),
    ("quarter_revenue_growth", "Quarter revenue growth", "Latest quarter against the same quarter a year before"),
)
# The annual chart's rows: the key in facts.json's facts, and the label.
ANNUAL = (
    ("revenue", "Revenue"),
    ("operating_income", "Operating income"),
    ("net_income", "Net income"),
    ("cash_from_operations", "Cash from operations"),
)


def number(value: Any) -> float | int | None:
    """A finite number, or None. True and False are not numbers here."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    try:
        return value if math.isfinite(value) else None
    except OverflowError:  # a whole number too large to be a float
        return None


def words(value: Any, limit: int = TEXT) -> str:
    """Short plain text for the page, or an empty string."""
    return value.strip()[:limit] if isinstance(value, str) else ""


def saved(path: Path) -> Any:
    """A saved JSON file's content, or None when it is missing, too large or not JSON."""
    try:
        if not path.is_file() or path.stat().st_size > FILE_LIMIT:
            return None
        return json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError, RecursionError):
        return None


def tiles(calculated: Any, facts: Any) -> list[dict[str, Any]]:
    metrics = calculated.get("metrics") if isinstance(calculated, dict) else None
    metrics = metrics if isinstance(metrics, dict) else {}
    made = []
    reported = facts.get("facts") if isinstance(facts, dict) else None
    eps = reported.get("diluted_eps") if isinstance(reported, dict) else None
    for key, label, note in TILES:
        metric = metrics.get(key)
        value = number(metric.get("value")) if isinstance(metric, dict) else None
        unit = words(metric.get("unit"), 12) if isinstance(metric, dict) else ""
        made.append({"key": key, "label": label, "note": note, "value": value,
                     "unit": unit if unit in ("%", "ratio", "USD") else "",
                     "formula": words(metric.get("formula")) if isinstance(metric, dict) and value is not None else ""})
    value = number(eps.get("value")) if isinstance(eps, dict) else None
    made.append({"key": "diluted_eps", "label": "Diluted EPS", "note": "Latest fiscal year, as reported",
                 "value": value, "unit": "USD per share", "formula": ""})
    return made


def annual(facts: Any) -> dict[str, Any] | None:
    reported = facts.get("facts") if isinstance(facts, dict) else None
    if not isinstance(reported, dict):
        return None
    rows, latest_end, prior_end = [], "", ""
    for key, label in ANNUAL:
        fact = reported.get(key)
        latest = number(fact.get("value")) if isinstance(fact, dict) else None
        if latest is None:
            continue
        rows.append({"label": label, "latest": latest, "prior": number(fact.get("prior_value")),
                     "tag": words(fact.get("tag"), 100)})
        latest_end = latest_end or words(fact.get("period_end"), 10)
        prior_end = prior_end or words(fact.get("prior_period_end"), 10)
    if not rows:
        return None
    return {"rows": rows, "latest_period": latest_end, "prior_period": prior_end}


def marks(report: Path) -> dict[str, int] | None:
    """How many rows the final report's tables mark correct, wrong, unsupported or not checked.

    Only a table whose header has a cell that reads Mark is counted, and only that column.
    """
    try:
        if not report.is_file() or report.stat().st_size > FILE_LIMIT:
            return None
        lines = report.read_text(encoding="utf-8-sig").splitlines()
    except (OSError, UnicodeError):
        return None
    counts = dict.fromkeys(MARKS, 0)
    column = None
    for line in lines:
        text = line.strip()
        if not text.startswith("|"):
            column = None
            continue
        # Exactly one bar is taken from each end, so an empty first or last cell keeps its place.
        text = text[1:-1] if len(text) > 1 and text.endswith("|") and not text.endswith("\\|") else text[1:]
        cells = [cell.strip() for cell in re.split(r"(?<!\\)\|", text)]
        if column is None:
            column = cells.index("Mark") if "Mark" in cells else -1
            continue
        if column < 0 or column >= len(cells):
            continue
        mark = cells[column].strip("*").strip().lower()
        if mark in counts:
            counts[mark] += 1
    return counts if any(counts.values()) else None


def stamp(path: Path) -> tuple[int, str]:
    """The number a timing file's name ends with, which is when its part ended; a name with none sorts first."""
    digits = path.stem.rsplit("_", 1)[-1]
    return (int(digits) if digits.isascii() and digits.isdigit() else 0, path.name)


def timing(folder: Path) -> list[dict[str, Any]]:
    """Seconds by part, in the order the run reached each: the roles by name, the rest in three groups."""
    try:
        files = sorted(folder.glob("*.json"), key=stamp)[:TIMING_FILES]
    except OSError:
        return []
    entries = []  # (label, seconds, start, end, inner): start and end in nanoseconds, or None when the name has no stamp
    for path in files:
        entry = saved(path)
        part = words(entry.get("part"), 60) if isinstance(entry, dict) else ""
        seconds = number(entry.get("seconds")) if isinstance(entry, dict) else None
        if not part or seconds is None or seconds < 0 or seconds > LONGEST:
            continue
        inner = part.startswith(("hook", "reader"))
        if part.startswith("role "):
            label = part[5:]
        elif part.startswith("hook"):
            label = "Code checks"
        elif part.startswith("data step"):
            label = "Data steps"
        elif part.startswith("reader"):
            label = "Price reader"
        else:
            label = part[:1].upper() + part[1:]
        end = stamp(path)[0] or None
        entries.append((label, float(seconds), end - seconds * 1e9 if end else None, end, inner))
    totals: dict[str, float] = {}
    for label, seconds, _, _, _ in entries:
        totals[label] = totals.get(label, 0.0) + seconds
    # A code check or a price read is timed inside the role or data step that asked for it. Its seconds are taken
    # out of that part, so every second is in one bar only and the bars add up to the time recorded.
    outer = [entry for entry in entries if not entry[4] and entry[3] is not None]
    for label, seconds, start, end, inner in entries:
        if not inner or end is None:
            continue
        holder = next((o for o in outer if o[2] - SLACK <= start and end <= o[3] + SLACK), None)
        if holder is not None:
            totals[holder[0]] = max(0.0, totals[holder[0]] - seconds)
    return [{"part": label, "seconds": round(seconds, 1)} for label, seconds in totals.items()]


def summary(report: Path) -> dict[str, Any]:
    """What the page shows above this final report. Sections the run did not save are None or empty."""
    folder = report.parent
    state = saved(folder / "desk_run.json")
    state = state if isinstance(state, dict) else {}
    facts = saved(folder / "facts.json")
    calculated = saved(folder / "calculated_facts.json")
    view = saved(folder / "view.json")
    return {
        "company": words(facts.get("company")) if isinstance(facts, dict) else "",
        "ticker": words(state.get("ticker") or (facts.get("ticker") if isinstance(facts, dict) else ""), 16),
        "report_period": words(facts.get("report_period"), 10) if isinstance(facts, dict) else "",
        # A group-desk final report leaves out the claims its Verifier did not mark correct; an older report does not.
        "group_desk": state.get("final_report") == report.name,
        "status": words(state.get("status"), 24),
        "started_at": words(state.get("started_at"), 40),
        "model": words(state.get("model"), 80),
        "view": words(view.get("direction"), 24) if isinstance(view, dict) else "",
        "filing_time": words(view.get("filing_time"), 40) if isinstance(view, dict) else "",
        "tiles": tiles(calculated, facts) if isinstance(calculated, dict) or isinstance(facts, dict) else [],
        "annual": annual(facts),
        "marks": marks(report),
        "timing": timing(folder / "timings"),
    }
