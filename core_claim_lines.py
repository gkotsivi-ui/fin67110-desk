"""The filing's own printed line for each core claim: core_claim_lines.py

The course's reader spot-checks one core claim of a report against the filing: the claim must carry a line the
filing contains. The desk reads the eight annual claims from the 10-K's XBRL data, so until 2026-12-06 its report
named a tag for each and no printed line (audit finding L7-06), and it named the two release claims by the line
numbers of a saved text file, without the line itself.

This file finds, in the 10-K text the run saved, the row that prints a fact: a label, then this year's figure and
the prior year's figure in the cells that follow. Both figures are in the run's saved facts, so the row is found by
the two together: no list of line names, and no company's wording. A label only orders rows that print the same
two figures. A filing whose basic and diluted earnings per share are equal prints them on two rows, and there the
row that names dilution is the one quoted; a year's repayments of debt can equal the debt's current portion, and
there the row that says "current" is; and a row labelled with the one word "Total" comes after every row that
says what it totals. The desk saves what it finds as core_claim_lines.json before it composes the
final report, and the final report's core table prints each line beside the claim's source
(desk_hook.Hook.compose). The hook finds the lines again from the saved files and refuses a saved file that
differs.

A line is an aid to the reader and decides nothing. A fact whose row is not found keeps its claim and its source
as they were, and the table says nothing more about it; no claim is left out or changed for want of a line. The
team's report (report.md, verified_report.md) and everything a role or the Verifier reads are unchanged: only the
final report carries the lines.
"""
from __future__ import annotations

import json
import re
from decimal import Decimal, InvalidOperation
from pathlib import Path

NAME = "core_claim_lines.json"
FILE = "10-K.txt"

# The facts of facts.json whose printed rows the core claims rest on, and whether each is a per-share figure.
FACTS = {"revenue": False, "operating_income": False, "net_income_attributable_to_parent": False, "diluted_eps": True,
         "stockholders_equity": False, "long_term_debt": False, "current_portion_of_long_term_debt": False,
         "cash_from_operations": False, "additions_to_property_and_equipment": False}
# What each computed claim is computed from (the metric's name in calculated_facts.json -> those facts).
INPUTS = {"revenue_growth": ("revenue",), "operating_margin": ("operating_income", "revenue"),
          "return_on_average_equity": ("net_income_attributable_to_parent", "stockholders_equity"),
          "debt_to_equity": ("long_term_debt", "current_portion_of_long_term_debt", "stockholders_equity"),
          "free_cash_flow": ("cash_from_operations", "additions_to_property_and_equipment")}

# Where two rows print the same two figures, a row whose label holds one of these words is the fact's own: basic
# and diluted earnings per share can be equal, and a year's repayments of debt can equal its current portion.
LABEL_WORDS = {"diluted_eps": ("dilut",), "current_portion_of_long_term_debt": ("current", "short", "within one year")}

# The saved text holds one table cell on each line. A currency sign, a bracket or a percent sign that the filing
# sets in a cell of its own is not a cell of the row. Some filings set a cell that prints nothing between two
# others: a zero-width space or another character that is not seen. Such a cell is passed over like an empty line.
MARKS = {"$", "(", ")", "%"}
UNSEEN = dict.fromkeys(map(ord, "\u200b\u200c\u200d\u2060\ufeff\u00ad"))
FIGURE = re.compile(r"\(?\s*[-\u2212\u2013]?\s*\$?\s*(\d[\d,]*(?:\.\d+)?)\s*\)?\s*(%?)")
DASH = re.compile(r"[-\u2212\u2013\u2014]+")
# How a statement may print an amount: (the unit it is in, the decimals it prints). Millions, whole or with one
# decimal ("8,194.6"); thousands; dollars.
PRINTED = ((1_000_000, 0), (1_000_000, 1), (1_000, 0), (1, 0))
NOTE = re.compile(r"\([^()]*\)")  # a cell of words set in one pair of brackets, such as "(in thousands)", is no label
LONGEST_LABEL = 200               # a row's label is a few words; a longer line is a sentence
WIDEST_ROW = 12                   # cells from the label to the row's last figure, marks included
FEWEST_DIGITS = 4                 # significant digits the two figures must hold between them


def seen(line: str) -> str:
    """What a cell prints: the line without the characters that are not seen, and without the space around it."""
    return line.translate(UNSEEN).strip()


def figure(line: str) -> str | None:
    """The figure a cell prints, without its sign, brackets and currency ("41,525", "7.80"); "" for a dash, which
    prints no figure; None for a cell of words. A share keeps its percent sign ("14.7%"): it is a figure of its
    row, and never an amount."""
    text = seen(line)
    if DASH.fullmatch(text):
        return ""
    found = FIGURE.fullmatch(text)
    return found.group(1) + found.group(2) if found else None


def significant_digits(text: str) -> int:
    """How many digits of a printed figure carry information: "4,000" has one, "37,895" five, "0.72" two."""
    return len(text.replace(",", "").replace(".", "").strip("0"))


def printed_pairs(value: object, prior: object, per_share: bool) -> list[tuple[str, str]]:
    """Each way a statement may print this year's figure and the prior year's: per share to the cent; an amount in
    millions, whole or with one decimal ("8,194.6"), in thousands or in dollars, wherever both figures are stated
    exactly that way. Nothing is rounded: a pair is looked for only as the two exact amounts. No pair for a
    missing, zero or unreadable value, and none when the two figures together are too round to tell their row
    from another one. A value that is no amount at all, one too large for the arithmetic included, gives no pair
    and no error: looking for a row never stops a run."""
    try:
        now, before = Decimal(str(value)), Decimal(str(prior))
        if isinstance(value, bool) or isinstance(prior, bool) or not now.is_finite() or not before.is_finite() or not now or not before:
            return []
        if per_share:
            pairs = [(f"{abs(now):.2f}", f"{abs(before):.2f}")]
        else:
            pairs = []
            for unit, places in PRINTED:
                step = Decimal(unit) / 10 ** places
                if now % step == 0 and before % step == 0:
                    pairs.append((f"{abs(now) / unit:,.{places}f}", f"{abs(before) / unit:,.{places}f}"))
    except (ArithmeticError, ValueError, TypeError):
        return []
    return [pair for pair in pairs if significant_digits(pair[0]) + significant_digits(pair[1]) >= FEWEST_DIGITS]


def row_of(lines: list[str], pairs: list[tuple[str, str]], words: tuple[str, ...] = ()) -> tuple[int, int, str] | None:
    """The row that prints one of the pairs: (its first line, its last line, its text), lines counted from 1 as
    every citation of the desk counts them. A row is a label of words and, right after it, the two years' figures
    in one of the shapes statements use:

      0  this year, prior year                      "Total revenues | 9,216 | 8,143"
      1  prior year, this year                      a statement that prints the older year first; one more figure,
                                                    the year before, may stand ahead of the two
      2  this year, one other figure, prior year    a statement that prints each year's share of sales beside it

    Marks and cells that print nothing are passed over. A cell of words set in one pair of brackets, such as
    "(in thousands)", is a note: the label is then the cell before it, and the row is quoted from there. A figure
    printed with a percent sign, in its own cell or in the next one, is a share: it may stand in a row, and it is
    never one of the two amounts.

    Where the two years' figures are equal, shape 1 says nothing that shape 0 does not, and it is not looked for:
    a figure ahead of two equal ones may be any column of another row.

    Of several rows, the lowest shape wins, and the first row within a shape. Before the shape, two things about
    the label count: with words, a row whose label holds one of them comes before every row whose label holds
    none; and a row labelled with the one word "Total" comes after every row whose label says more."""
    wanted = dict(pairs)
    printed = [(number, seen(text)) for number, text in enumerate(lines)]
    printed = [(number, text) for number, text in printed if text]
    place = {number: at for at, (number, _) in enumerate(printed)}
    cells = []
    for at, (number, text) in enumerate(printed):
        if text in MARKS:
            continue
        value = figure(text)
        if value and not value.endswith("%") and at + 1 < len(printed) and printed[at + 1][1] == "%":
            value += "%"
        cells.append((number, text, value))

    def figure_at(at: int) -> str | None:
        return cells[at][2] if 0 <= at < len(cells) else None

    def label_at(at: int) -> int | None:
        """The place of the row's label, for figures that begin right after this place."""
        for back in (at, at - 1):
            if back < 0 or cells[back][2] is not None:
                return None
            text = cells[back][1]
            if NOTE.fullmatch(text):
                continue
            return back if any(char.isalpha() for char in text) and len(text) <= LONGEST_LABEL else None
        return None

    best = None
    for at in range(len(cells)):
        this_year = cells[at][2]
        if this_year not in wanted:
            continue
        prior = wanted[this_year]
        shapes = []                                 # (shape, the place before the row's first figure, its last figure's place)
        if figure_at(at + 1) == prior:
            shapes.append((0, at - 1, at + 1))
        if prior != this_year and figure_at(at - 1) == prior:
            shapes.append((1, at - 2, at))
            if figure_at(at - 2) is not None:
                shapes.append((1, at - 3, at))
        if figure_at(at + 1) is not None and figure_at(at + 2) == prior:
            shapes.append((2, at - 1, at + 2))
        for shape, before, last in shapes:
            label = label_at(before)
            if label is None:
                continue
            first, final = cells[label][0], cells[last][0]
            if place[final] - place[first] >= WIDEST_ROW:
                continue
            # A bracket that the filing sets in a cell of its own closes the last figure: "( 594 ) ( 658 )".
            after = place[final] + 1
            end = after if after < len(printed) and printed[after][1] == ")" else place[final]
            row = first + 1, printed[end][0] + 1, "\n".join(text for _, text in printed[place[first]:end + 1])
            named = cells[label][1].lower()
            order = (bool(words) and not any(word in named for word in words), named.rstrip(":").strip() == "total", shape)
            if order == (False, False, 0):
                return row
            if best is None or order < best[0]:
                best = order, row
    return best[1] if best else None


def find(run: str | Path) -> dict:
    """The printed row of each fact, from the run's saved facts.json and 10-K text. A fact with no row found, a run
    with no 10-K text and a run with no saved facts give fewer lines or none, and never an error."""
    run = Path(run)
    found: dict[str, dict] = {}
    try:
        facts = json.loads((run / "facts.json").read_text(encoding="utf-8")).get("facts") or {}
        lines = (run / FILE).read_text(encoding="utf-8").splitlines()
    except (OSError, ValueError, AttributeError):
        return {"file": FILE, "lines": found}
    for name, per_share in FACTS.items():
        item = facts.get(name) if isinstance(facts, dict) else None
        if not isinstance(item, dict):
            continue
        row = row_of(lines, printed_pairs(item.get("value"), item.get("prior_value"), per_share), LABEL_WORDS.get(name, ()))
        if row:
            found[name] = {"first_line": row[0], "last_line": row[1], "quote": row[2]}
    return {"file": FILE, "lines": found}


def save(run: str | Path) -> dict:
    """Find the lines and save them in the run folder, before the final report is composed from them."""
    from desk_sources import write_json
    data = find(run)
    write_json(Path(run) / NAME, data)
    return data


def saved(run: str | Path) -> dict | None:
    """The run's saved lines, or None for a run that saved none: every run before 2026-12-06, whose final report
    is then composed as it was."""
    try:
        data = json.loads((Path(run) / NAME).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) else None


def check(run: str | Path, data: object) -> None:
    """The saved lines must be the ones the saved 10-K prints for the saved facts: found again here, and compared.
    A line that was edited, or that a changed filing text no longer holds, is refused."""
    if data != find(run):
        raise ValueError("Saved core claim lines differ from the rows the saved 10-K text prints for the saved facts")


def shown(data: dict | None, name: str) -> str:
    """One fact's line as the final report prints it: 10-K.txt:L12-L16: "Total revenues $ 9,200 $ 8,100"; '' when
    none was saved."""
    lines = data.get("lines") if isinstance(data, dict) else None
    row = lines.get(name) if isinstance(lines, dict) else None
    if not isinstance(row, dict) or not row.get("quote"):
        return ""
    return f'{data.get("file") or FILE}:L{row.get("first_line")}-L{row.get("last_line")}: "{" ".join(str(row["quote"]).split())}"'


def release_line(source: object) -> str:
    """A release claim's saved source with its quoted line kept: 'file:L3-L4; quote: "Total revenues\\n9,200"'
    becomes 'file:L3-L4: "Total revenues 9,200"'. A source with no quote is returned as it is. A cell of the release
    that prints nothing leaves nothing in the line."""
    place, mark, quote = str(source or "").partition("; quote: ")
    if not mark:
        return place
    try:
        text = json.loads(quote)
    except ValueError:
        text = quote.strip('"')
    return f'{place}: "{" ".join(str(text).translate(UNSEEN).split())}"'
