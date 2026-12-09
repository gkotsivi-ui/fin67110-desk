"""The portfolio check: what the desk's rating of one stock means in one client's portfolio.

A client gives the holdings they own, their cash and the date those values are as of. This program reads one
finished group-desk run (read only), the limits file that people write (portfolio-limits.md) and the industry code
that SEC gives each holding, and applies a fixed table in code: buy, add, hold, trim, sell or leave it alone, each
with its reasons. Two risk flags compare the desk's own leverage and cash numbers, as its code saved them, with the
limits file; a raised flag stops a buy. No model is called, and nothing the desk wrote changes: the stock's rating
stays the desk's.

The client's holdings and every result stay on this computer, under runs/portfolio/, which .gitignore keeps out of
git and check_public.py refuses. The README's section "Checking a portfolio" lists the action table, the limits
fields and what this check does not consider.

    python portfolio_fit.py RUN_FOLDER --holdings FILE --cash 'AMOUNT' --as-of YYYY-MM-DD [--limits FILE]
    python portfolio_fit.py --check "runs/portfolio/live/RUN/fit 1.json"
"""
from __future__ import annotations

import argparse
import csv
from datetime import date, datetime
from decimal import Decimal, ROUND_CEILING, ROUND_FLOOR, ROUND_HALF_UP
import hashlib
import io
import json
import math
import os
from pathlib import Path, PurePosixPath
import re
import subprocess
import time
from zoneinfo import ZoneInfo

import requests

import desk_sources
from desk_rules import FOOTER_FIRST, FOOTER_LAST

ROOT = Path(__file__).resolve().parent
EASTERN = ZoneInfo('America/New_York')
TOOLS = 'Claude Code'  # the tools that wrote this check's code: the footer's middle line names them
MAX_ROWS = 200
SEC_GAP = 0.5  # seconds between two SEC requests of this program; the desk's own requests are 0.23 s apart
BUSY = 'another portfolio check is running; if none is, delete runs/portfolio/.lock'
USAGE = ("usage: python portfolio_fit.py RUN_FOLDER --holdings FILE --cash 'AMOUNT' --as-of YYYY-MM-DD "
         "[--limits FILE], or python portfolio_fit.py --check FILE")
TICKERS_URL = 'https://www.sec.gov/files/company_tickers.json'
SUBMISSIONS_URL = 'https://data.sec.gov/submissions/CIK{}.json'
COLUMNS = ('ticker', 'value', 'cost_basis', 'bought', 'locked')
TICKER = re.compile(r'[A-Z][A-Z0-9-]{0,15}')
AMOUNT = re.compile(r'\$?((?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d{1,2})?)')
DAY = re.compile(r'\d{4}-\d{2}-\d{2}')
SIC = re.compile(r'\d{1,4}')
NUMBERED = re.compile(r'(?:input|limits|fit) ([1-9][0-9]*)(?: rejected)?\.(?:json|md)')
SAVED = re.compile(r'fit [1-9][0-9]*\.md')  # the only result names the page lists or serves
UNFILLED = ('FILL', '[FILL]')
HEADING = re.compile(r'#{1,3}\s+Investment Recommendation\s*')
QUALIFIES = re.compile(r'(Rating|Recommendation)\s*:\s*(Buy|Hold|Sell)', re.I)
NOT_CONSIDERED = ("Correlations, volatility, betas and drawdowns; valuation against the stock's own history or its "
                  'peers; exposure to interest rates, inflation, currencies, the economic cycle and regulation; '
                  'competition, management and events such as lawsuits; short interest and ownership; what is inside '
                  'a fund; taxes owed (only the gain and the one-year mark are shown); trading costs; share counts and '
                  'prices (the result is in dollars); prices after the as-of date; accounts not listed.')
RISK_CLOSING = ('A raised flag changes the action only when the desk rates the stock Buy: the check then holds instead '
                "of buying (rows 4 and 6). The desk's rating stays as it is.")

# The limits file's fields: each label, and the forms its value may take (matched whole, in any case). The README
# lists the same forms; people write the values and a "Source:" line under each.
NAMES = r'[a-z][a-z -]*(?:, [a-z][a-z -]*)*'
CODES = r'\d{1,4}(?:, \d{1,4})*'
SYMBOLS = r'[a-z][a-z0-9./-]{0,15}(?:, [a-z][a-z0-9./-]{0,15})*'
FIELDS = (
    ('Industry level', r'([234]) digits'),
    ('Shared industries', r'(no|yes)'),
    ('Limit per position', r'(\d{1,3}(?:\.\d)?)%'),
    ('Cash kept aside', r'\$((?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d{1,2})?)|(\d{1,3}(?:\.\d)?)% of the total'),
    ('Positions cap', r'([1-9]\d{0,3})|none'),
    ('Not-classified holdings count as positions', r'(yes|no)'),
    ('Fund rule', rf'none|entity types (none|{NAMES}); SIC codes (none|{CODES})'),
    ('Exclusions', rf'none|tickers (none|{SYMBOLS}); SIC codes (none|{CODES})'),
    ('Debt to equity limit', r'(\d{1,3}(?:\.\d{1,2})?)|none'),
    ('Free cash flow floor', r'(\d{1,3}(?:\.\d)?)% of net income|none'),
    ('Short-term flag', r'(no|yes)'),
)
WHEN_SHORT_TERM = (
    ('Anniversary', r'a sale on the anniversary of the bought date is held (one year or less|more than one year)'),
    ('Leap day', r'the anniversary of February 29 is (February 28|March 1)'),
)


class Refused(ValueError):
    """A table, file or folder that the check will not read. Its text gives the row, the column and the rule, never
    a cell's text, so that no holding reaches a terminal, a log or the page."""

    def __init__(self, rule, row=None, column=None):
        self.rule, self.row, self.column = rule, row, column
        where = ([f'row {row}' if isinstance(row, int) else str(row)] if row is not None else [])
        where += [f'column {column}'] if column is not None else []
        super().__init__(', '.join(where) + ': ' + rule if where else rule)


class Busy(RuntimeError):
    """Another portfolio check holds runs/portfolio/.lock."""


class MissingUserAgent(RuntimeError):
    """A holding's SEC submissions must be fetched, and SEC_USER_AGENT is in neither the environment nor .env."""


class NotComputed(Exception):
    """Row 0: a reason decided before any SEC request."""

    def __init__(self, reason):
        super().__init__(reason)
        self.reason = reason


class CheckFailed(ValueError):
    """--check: a saved file is missing or changed, or the recomputed result differs from the saved one."""


class Usage(Exception):
    """A missing or unknown argument. argparse would print the arguments' text and exit 2, a failed check's code."""


# ----- Amounts, dates and tickers

def money(text, row, column, rule):
    """Dollars as a Decimal, never a float: an optional $, commas only between groups of three digits, at most two
    decimals, and no sign."""
    match = AMOUNT.fullmatch(text)
    if not match:
        raise Refused(rule, row, column)
    return Decimal(match[1].replace(',', ''))


def day(text, row, column, rule='a date must be YYYY-MM-DD'):
    if DAY.fullmatch(text):
        try:
            return date.fromisoformat(text)
        except ValueError:
            pass
    raise Refused(rule, row, column)


def normal_ticker(text):
    """A ticker as SEC's list writes it: upper case, with a dash for a share class (ZZZZ.A, ZZZZ/A and ZZZZ A are
    all ZZZZ-A)."""
    return re.sub(r'[./ ]', '-', text.upper())


def dollars(amount):
    """Whole dollars, rounded half up, with thousands separators. A negative amount, as a stockholders' deficit or a
    net loss, starts with a minus sign; one that rounds to $0 prints as $0."""
    whole = amount.quantize(Decimal(1), ROUND_HALF_UP)
    return f'-${whole.copy_abs():,}' if whole < 0 else f'${whole.copy_abs():,}'


def saved_number(value):
    """A number as a run saved it, an integer, a float or its text, or None: never a boolean, NaN or infinity."""
    if isinstance(value, bool) or not isinstance(value, (int, float, str)):
        return None
    try:
        number = Decimal(str(value).strip())
    except ArithmeticError:  # the text of no number, as "None"
        return None
    return number if number.is_finite() else None


def about(amount, up=False, cap=None):
    """An "about" amount, to $100: down for a buy or an add, so that it never passes its cap; up for a trim, but
    never above the unlocked rows' value (cap)."""
    rounded = (amount / 100).to_integral_value(ROUND_CEILING if up else ROUND_FLOOR) * 100
    if cap is not None and rounded > cap:
        rounded = cap.to_integral_value(ROUND_FLOOR)
    return max(rounded, Decimal(0))


def percent(share, limit=None):
    """A share of the total as a percent, to one decimal, rounded half up. A share above the limit that would print
    as the limit prints to two decimals."""
    shown = (share * 100).quantize(Decimal('0.1'), ROUND_HALF_UP)
    if limit is not None and share > limit and shown == (limit * 100).quantize(Decimal('0.1'), ROUND_HALF_UP):
        return str((share * 100).quantize(Decimal('0.01'), ROUND_HALF_UP))
    return str(shown)


def cents(amount):
    return str(amount.quantize(Decimal('0.01'), ROUND_HALF_UP))


def join(items):
    items = list(items)
    if len(items) < 2:
        return ''.join(items)
    return ', '.join(items[:-1]) + ' and ' + items[-1]


# ----- The client's table

def read_table(text, cash, as_of, today):
    """The client's table, cash and as-of date (README, "The holdings"). Every refusal is decided here, before
    anything is read from a run, looked up or saved."""
    # The as-of date and the cash are fields, not columns: their refusals name the field in the rule.
    as_of = as_of.strip()
    if not as_of:
        raise Refused('the as-of date is missing')
    as_of = day(as_of, None, None, 'the as-of date must be YYYY-MM-DD')
    if as_of > today:
        raise Refused('the as-of date must be on or before today')
    cash = cash.strip()
    cash = money(cash, None, None, 'cash must be dollars, $0 or more') if cash else Decimal(0)
    try:
        # Spaces after a comma are skipped, so that a quoted value still reads as one cell in 'ZZZA, "$1,250"'.
        lines = [[cell.strip() for cell in line] for line in csv.reader(io.StringIO(text), skipinitialspace=True)]
    except csv.Error:
        raise Refused('the table cannot be read as comma-separated text') from None
    lines = [line for line in lines if any(line)]
    rows, seen = [], set()
    if lines:
        header = [name.lower() for name in lines[0]]
        for place, name in enumerate(header, 1):
            if name not in COLUMNS:
                raise Refused('an unknown column name; the columns are ticker, value, cost_basis, bought and locked',
                              'the header', place)
            if header.count(name) > 1:
                raise Refused('a column named twice', 'the header', name)
        for name in ('ticker', 'value'):
            if name not in header:
                raise Refused('a required column is missing', 'the header', name)
        if len(lines) - 1 > MAX_ROWS:
            raise Refused(f'more than {MAX_ROWS} rows')
        for number, cells in enumerate(lines[1:], 1):
            if len(cells) > len(header):
                raise Refused('more cells than the header: a value with commas must be in double quotes', number)
            if len(cells) < len(header):
                raise Refused('fewer cells than the header', number)
            cell = dict(zip(header, cells))
            ticker = normal_ticker(cell['ticker'])
            if not TICKER.fullmatch(ticker):
                raise Refused('a ticker starts with a letter and holds at most 16 letters, digits and dashes',
                              number, 'ticker')
            value = money(cell['value'], number, 'value', 'a value must be dollars above $0')
            if value <= 0:
                raise Refused('a value must be dollars above $0', number, 'value')
            cost = cell.get('cost_basis', '')
            cost = money(cost, number, 'cost_basis', 'a cost basis must be dollars, $0 or more') if cost else None
            bought = cell.get('bought', '')
            bought = day(bought, number, 'bought') if bought else None
            if bought is not None and bought > as_of:
                raise Refused('a bought date must be on or before the as-of date', number, 'bought')
            locked = cell.get('locked', '').lower()
            if locked not in ('', 'yes', 'no'):
                raise Refused('locked must be yes, no or empty', number, 'locked')
            key = (ticker, value, cost, bought, locked == 'yes')
            if key in seen:
                raise Refused('the same as an earlier row in every column', number)
            seen.add(key)
            rows.append({'row': number, 'ticker': ticker, 'value': value, 'cost_basis': cost, 'bought': bought,
                         'locked': locked == 'yes'})
    if not rows and cash == 0:
        raise Refused('there are no holdings and no cash')
    return {'rows': rows, 'cash': cash, 'as_of': as_of}


def group(rows, tickers):
    """Rows are lots. A holding is every row whose ticker has one CIK in the run's ticker list or, for a ticker that
    is not in the list, every row with that ticker."""
    found = {}
    for row in rows:
        cik = tickers.get(row['ticker'])
        holding = found.setdefault(('cik', cik) if cik else ('ticker', row['ticker']),
                                   {'tickers': [], 'cik': cik, 'rows': []})
        if row['ticker'] not in holding['tickers']:
            holding['tickers'].append(row['ticker'])
        holding['rows'].append(row)
    holdings = []
    for holding in found.values():
        lots = holding['rows']
        holding['name'] = '/'.join(holding['tickers'])
        holding['value'] = sum((lot['value'] for lot in lots), Decimal(0))
        given = all(lot['cost_basis'] is not None for lot in lots)
        holding['cost_basis'] = sum((lot['cost_basis'] for lot in lots), Decimal(0)) if given else None
        holding['locked'] = all(lot['locked'] for lot in lots)  # every row marked as one the client cannot sell
        holding['partly_locked'] = any(lot['locked'] for lot in lots) and not holding['locked']
        holding['sold_in_full'] = not any(lot['locked'] for lot in lots)
        holding['unlocked'] = sum((lot['value'] for lot in lots if not lot['locked']), Decimal(0))
        holdings.append(holding)
    return holdings


# ----- The limits file

def read_limits(text):
    """portfolio-limits.md, as people write it: the fields as a dict, or the reason the check is not computed.
    Only a line that starts with a field's label is read, only when its whole value fits one of the field's forms,
    and only when the next line starts with "Source:". No other line is ever read as a value."""
    if text is None:
        return 'the limits file is missing'
    lines = [' '.join(line.split()) for line in text.splitlines()]
    found = {}

    def read(label, form):
        unreadable = f"the limits file's {label} field cannot be read"
        places = [i for i, line in enumerate(lines) if line.lower().startswith(label.lower() + ':')]
        if len(places) != 1:
            return unreadable
        place = places[0]
        value = lines[place][len(label) + 1:].strip()
        source = lines[place + 1] if place + 1 < len(lines) else ''
        said = source[len('Source:'):].strip() if source.lower().startswith('source:') else None
        if value.upper() in UNFILLED or (said or '').upper() in UNFILLED:
            return f'the limits file has an unfilled FILL field: {label}'
        match = re.fullmatch(form, value, re.I)
        if not match or not said:
            return unreadable
        found[label] = (match, said)
        return None

    for label, form in FIELDS:
        problem = read(label, form)
        if problem:
            return problem
    short_term = found['Short-term flag'][0][1].lower() == 'yes'
    if short_term:
        for label, form in WHEN_SHORT_TERM:
            problem = read(label, form)
            if problem:
                return problem

    def unreadable(label):
        return f"the limits file's {label} field cannot be read"

    def listed(text, normal=lambda item: item):
        return [] if text is None or text.lower() == 'none' else [normal(item.strip()) for item in text.split(',')]

    shared = found['Shared industries'][0][1].lower() == 'yes'
    # A yes replaces spinoff-rules.md's sentence that the positions are in different industries: its source says so.
    if shared and 'spinoff-rules.md' not in found['Shared industries'][1].lower():
        return unreadable('Shared industries')
    limit = Decimal(found['Limit per position'][0][1]) / 100
    if not 0 < limit <= 1:
        return unreadable('Limit per position')
    aside = found['Cash kept aside'][0]
    if aside[1] is not None:
        aside_kind, aside_amount = 'dollars', Decimal(aside[1].replace(',', ''))
    else:
        aside_kind, aside_amount = 'percent', Decimal(aside[2]) / 100
        if aside_amount > 1:
            return unreadable('Cash kept aside')
    cap = found['Positions cap'][0][1]
    fund, exclusions = found['Fund rule'][0], found['Exclusions'][0]
    excluded = listed(exclusions[1], normal_ticker)
    if not all(TICKER.fullmatch(item) for item in excluded):
        return unreadable('Exclusions')
    debt_limit, floor = found['Debt to equity limit'][0][1], found['Free cash flow floor'][0][1]
    cash_floor = None if floor is None else Decimal(floor) / 100
    if cash_floor is not None and cash_floor > 1:
        return unreadable('Free cash flow floor')
    return {'level': int(found['Industry level'][0][1]), 'shared': shared, 'limit': limit,
            'aside_kind': aside_kind, 'aside': aside_amount, 'cap': int(cap) if cap else None,
            'not_classified_count': found['Not-classified holdings count as positions'][0][1].lower() == 'yes',
            'fund_types': listed(fund[1], str.casefold), 'fund_codes': listed(fund[2]),
            'exclude_tickers': excluded, 'exclude_codes': listed(exclusions[2]),
            'debt_limit': None if debt_limit is None else Decimal(debt_limit), 'cash_floor': cash_floor,
            'short_term': short_term,
            # No default and no tax rule of this program's own: with the flag at no, neither form is read.
            'anniversary_is_short': found['Anniversary'][0][1].lower() == 'one year or less' if short_term else None,
            'leap_day': found['Leap day'][0][1].title() if short_term else None}


def one_year_or_less(bought, as_of, limits):
    """Held one year or less on the as-of date, by the limits file's two forms: whether a sale on the anniversary of
    the bought date counts as one year or less, and which day is the anniversary of February 29."""
    try:
        mark = bought.replace(year=bought.year + 1)
    except ValueError:  # February 29
        mark = date(bought.year + 1, 2, 28) if limits['leap_day'] == 'February 28' else date(bought.year + 1, 3, 1)
    return as_of <= mark if limits['anniversary_is_short'] else as_of < mark


# ----- The run

def rating_lines(text):
    """The Advisor's rating as (word, line number) for every line that qualifies. The section starts at its
    "Investment Recommendation" heading and ends before the next heading of level 1 or 2 (a "### Criteria" stays
    inside). A line qualifies when, without its * and _, its outer spaces and one final period, it is exactly
    "Rating: X" or "Recommendation: X", in any case. Exactly one line must qualify."""
    found, inside = [], False
    for number, line in enumerate(text.splitlines(), 1):
        if not inside:
            inside = bool(HEADING.fullmatch(line))
            continue
        if re.match(r'#{1,2}\s', line):
            break
        bare = line.replace('*', '').replace('_', '').strip()
        bare = bare[:-1] if bare.endswith('.') else bare
        match = QUALIFIES.fullmatch(bare)
        if match:
            found.append((match[2].capitalize(), number))
    return found


def worksheet_view(data):
    """The seven keys this check copies from the worksheet's results, each read with a default: the view and the
    price against the low case say "not computed" when missing, the conviction "no conviction", the rest "not
    known". The size and "Can you buy it" exist only when the worksheet's liquidity test ran."""
    data = data if isinstance(data, dict) else {}

    def part(key):
        value = data.get(key)
        return value if isinstance(value, dict) else {}

    liquidity = part('liquidity')
    size, buyable = liquidity.get('purchase_size'), liquidity.get('buyable')
    number = isinstance(size, (int, float)) and not isinstance(size, bool) and math.isfinite(size)
    return {'conviction': str(data.get('conviction') or 'no conviction'),
            'conviction_reason': str(data.get('conviction_reason') or 'not known'),
            'view': str(part('view').get('direction') or 'not computed'),
            'price_vs_low': str(part('price_vs_low').get('comparison') or 'not computed'),
            'purchase_size': str(size) if number else None,
            'buyable': buyable if isinstance(buyable, bool) else None,
            'reason': str(liquidity.get('reason') or 'not known')}


def as_text(data):
    """A saved file's text as Path.read_text gives it to the desk: UTF-8, with universal newlines (a run made on
    Windows can hold CR LF)."""
    return data.decode('utf-8', 'replace').replace('\r\n', '\n').replace('\r', '\n')


def licensed(path):
    """True for a path with a sources/licensed folder in it: raw rows of a licensed price source, which this check
    never opens, hashes or copies (AGENTS.md rule 2). desk.py's artifacts.json never lists them either."""
    parts = [part.casefold() for part in PurePosixPath(str(path).replace('\\', '/')).parts]
    return any(parts[i:i + 2] == ['sources', 'licensed'] for i in range(len(parts) - 1))


def rules_parser():
    # The worksheet skill's own reader of spinoff-rules.md: the positions count lives in one rule, read in one place.
    return desk_sources.load_module('portfolio_markdown_rules', ROOT / 'skills/spinoff-worksheet/scripts/markdown_rules.py')


class RunReader:
    """Reads one finished run's files, each only after its sha256 matches the run's artifacts.json, and keeps the
    path and sha256 of every file it read, for the result and for --check. It never reads sources/licensed/."""

    def __init__(self, root, run):
        self.root, self.run = root, run
        self.files, self.sealed, self.state, self.company, self.run_date = [], {}, None, None, None

    def keep(self, path, data):
        self.files.append({'path': path.relative_to(self.root).as_posix(), 'sha256': hashlib.sha256(data).hexdigest()})

    def sealed_bytes(self, relative):
        """One file of the run, read only when artifacts.json lists it, and recorded as read. A file that
        artifacts.json does not list, sources/licensed/ included, is never opened."""
        relative = str(relative)
        problem = f"the run's {relative} does not match its artifacts.json"
        expected = self.sealed.get(relative)
        if not isinstance(expected, str) or licensed(relative):
            raise NotComputed(problem)
        try:
            path = desk_sources.inside(self.run, relative)
            data = path.read_bytes()
        except (OSError, ValueError):
            raise NotComputed(problem) from None
        self.keep(path, data)
        if hashlib.sha256(data).hexdigest() != expected:
            raise NotComputed(problem)
        return data

    def sealed_json(self, relative, problem):
        try:
            return json.loads(self.sealed_bytes(relative))
        except ValueError:
            raise NotComputed(problem) from None

    def read(self, now):
        """Everything the check needs from the run, or NotComputed with row 0's first reason, in this order: the run,
        its rating, its inputs."""
        path = self.run / 'desk_run.json'
        if not path.is_file():
            raise NotComputed('the portfolio check reads group-desk runs only')
        try:
            raw = path.read_bytes()
        except OSError:
            raise NotComputed("the run's desk_run.json cannot be read") from None
        self.keep(path, raw)
        try:
            state = json.loads(raw)
            if not isinstance(state, dict):
                raise ValueError('not an object')
        except ValueError:
            raise NotComputed("the run's desk_run.json cannot be read") from None
        self.state = state
        started = str(state.get('started_at') or '')[:10]
        self.run_date = started if DAY.fullmatch(started) else None
        status = state.get('status')
        if status != 'complete':
            shown = status if isinstance(status, str) and re.fullmatch(r'[a-z]{1,20}', status) else 'something else'
            raise NotComputed(f'the run is not complete: its desk_run.json says {shown}')
        worksheet = state.get('worksheet')
        if state.get('final_report') != 'final_report.md' or not (isinstance(worksheet, str) and worksheet.endswith('.md')):
            raise NotComputed("the run's desk_run.json names no final report or no worksheet")
        seal = self.run / 'artifacts.json'
        try:
            raw_seal = seal.read_bytes()
        except OSError:
            raise NotComputed('the run has no artifacts.json') from None
        self.keep(seal, raw_seal)
        try:
            sealed = json.loads(raw_seal)['files']
            if not isinstance(sealed, dict):
                raise ValueError('not an object')
        except (ValueError, KeyError, TypeError):
            raise NotComputed("the run's artifacts.json cannot be read") from None
        self.sealed = sealed
        if sealed.get('desk_run.json') != hashlib.sha256(raw).hexdigest():
            raise NotComputed("the run's desk_run.json does not match its artifacts.json")

        found = rating_lines(as_text(self.sealed_bytes('verified_report.md')))
        if len(found) != 1:
            raise NotComputed(f"the run's verified report has no single rating line ({len(found)} lines qualify)")
        (rating, line), = found

        rules_text = as_text(self.sealed_bytes('inputs/spinoff-rules.md'))
        try:
            rules = rules_parser().load(rules_text, now=now)
            count, size = int(rules['positions_count']), Decimal(str(rules['liquidity']['purchase_size']))
            if count < 1 or not size.is_finite():
                raise ValueError('no positions or no purchase size')
        except Exception:
            raise NotComputed("the run's inputs/spinoff-rules.md cannot be read") from None

        facts = self.sealed_json('facts.json', "the run's facts.json cannot be read")
        cik = str(facts.get('cik', '')) if isinstance(facts, dict) else ''
        ticker = facts.get('ticker') if isinstance(facts, dict) else None
        if not (re.fullmatch(r'\d{1,10}', cik) and isinstance(ticker, str) and ticker):
            raise NotComputed("the run's facts.json cannot be read")
        cik = cik.zfill(10)
        company = facts.get('company') if isinstance(facts.get('company'), str) and facts.get('company') else ticker
        self.company = f'{company} ({ticker})'

        sources = self.sealed_json('sources.json', "the run's sources.json cannot be read")
        responses = sources.get('responses') if isinstance(sources, dict) else None
        if not isinstance(responses, dict):
            raise NotComputed("the run's sources.json cannot be read")
        saved = responses.get(TICKERS_URL)
        if not (isinstance(saved, dict) and isinstance(saved.get('path'), str)):
            raise NotComputed('the run saved no ticker list')
        listed = self.sealed_json(saved['path'], "the run's ticker list cannot be read")
        entries = listed.values() if isinstance(listed, dict) else listed if isinstance(listed, list) else []
        tickers = {}
        for entry in entries:
            if isinstance(entry, dict) and isinstance(entry.get('ticker'), str) and isinstance(entry.get('cik_str'), int):
                tickers.setdefault(normal_ticker(entry['ticker']), str(entry['cik_str']).zfill(10))
        if not tickers:
            raise NotComputed("the run's ticker list cannot be read")
        saved = responses.get(SUBMISSIONS_URL.format(cik))
        if not (isinstance(saved, dict) and isinstance(saved.get('path'), str)):
            raise NotComputed('the run saved no SEC submissions for the company')
        answer = submissions(self.sealed_bytes(saved['path']))
        if answer is None:
            raise NotComputed("the run's SEC submissions for the company cannot be read")
        sic, entity = answer

        results = PurePosixPath(worksheet).with_suffix('.json').as_posix()
        view = worksheet_view(self.sealed_json(results, "the run's worksheet results cannot be read"))
        return {'ticker': ticker, 'cik': cik, 'rating': rating, 'rating_line': line, 'positions_count': count,
                'purchase_size': size, 'tickers': tickers, 'sic': sic, 'entity': entity, 'worksheet': view,
                'risk': self.risk(facts)}

    def risk(self, facts):
        """The desk's own numbers behind the two risk flags, as its code saved them: long-term debt with its current
        portion, debt to equity and free cash flow from calculated_facts.json; stockholders' equity, net income and
        the periods of net income and cash from operations from facts.json. A number the run did not save is None,
        and so is every number of a calculated_facts.json that the run's artifacts.json does not list."""
        metrics = {}
        if 'calculated_facts.json' in self.sealed:
            saved = self.sealed_json('calculated_facts.json', "the run's calculated_facts.json cannot be read")
            metrics = saved.get('metrics') if isinstance(saved, dict) and isinstance(saved.get('metrics'), dict) else {}
        reported = facts.get('facts') if isinstance(facts.get('facts'), dict) else {}

        def value(entry):
            return saved_number(entry.get('value')) if isinstance(entry, dict) else None

        def period(entry):
            end = entry.get('period_end') if isinstance(entry, dict) else None
            return end if isinstance(end, str) and DAY.fullmatch(end) else None

        return {'debt': value(metrics.get('long_term_debt_with_current_portion')),
                'ratio': value(metrics.get('debt_to_equity')), 'cash_flow': value(metrics.get('free_cash_flow')),
                'equity': value(reported.get('stockholders_equity')), 'net_income': value(reported.get('net_income')),
                'period': period(reported.get('net_income')),
                'cash_period': period(reported.get('cash_from_operations'))}


def submissions(content):
    """(SIC code or None, entityType or None) from one SEC submissions answer; None when it cannot be read. A SIC
    code is usable only when it is a string of one to four digits."""
    if content is None:
        return None
    try:
        data = json.loads(content)
    except ValueError:
        return None
    if not isinstance(data, dict):
        return None
    sic, entity = data.get('sic'), data.get('entityType')
    return (sic if isinstance(sic, str) and SIC.fullmatch(sic) else None, entity if isinstance(entity, str) else None)


# ----- SEC lookups

LAST_REQUEST = [float('-inf')]  # when this process last asked SEC, by time.monotonic(): the page runs many checks


def spaced(transport, gap=SEC_GAP, clock=None, sleep=None, last=None):
    """The transport, with at least `gap` seconds between two requests of this process, so that a check beside a
    desk run stays well under SEC's ten requests a second. desk_sources.Sources keeps its own spacing on top,
    unchanged. Tests pass their own clock, sleep and last request."""
    last = LAST_REQUEST if last is None else last

    def send(url, **options):
        wait = last[0] + gap - (clock or time.monotonic)()
        if wait > 0:
            (sleep or time.sleep)(wait)
        last[0] = (clock or time.monotonic)()
        return transport(url, **options)
    return send


class Lookups:
    """Each holding's SEC submissions, through one store under runs/portfolio/sec/: fetched once, never refreshed,
    and never saved in a run folder. It records, for the result, each answer's URL, file and sha256, or only the
    type of the error when a lookup failed: an error's text holds the URL, which names the holding."""

    def __init__(self, root, transport, user_agent):
        self.root, self.transport, self.user_agent = root, transport, user_agent
        self.sources, self.records = None, []

    def __call__(self, cik):
        url = SUBMISSIONS_URL.format(cik)
        if self.sources is None:
            self.sources = desk_sources.Sources(self.root / 'runs/portfolio/sec', self.user_agent,
                                                transport=spaced(self.transport or requests.Session().get))
        if url not in self.sources.data['responses'] and not self.user_agent:
            raise MissingUserAgent('SEC_USER_AGENT is not set')
        try:
            content = self.sources.response(url).content
            saved = self.sources.data['responses'][url]
            path = (self.sources.run / saved['path']).relative_to(self.root).as_posix()
        except Exception as error:
            self.records.append({'url': url, 'failed': type(error).__name__})
            return None
        self.records.append({'url': url, 'path': path, 'sha256': saved['sha256']})
        return content


class Recorded:
    """--check's lookups: the answers a saved result recorded, read by their recorded paths, never fetched."""

    def __init__(self, root, records):
        self.root, self.saved, self.records = root, {record['url']: record for record in records}, []

    def __call__(self, cik):
        record = self.saved.get(SUBMISSIONS_URL.format(cik))
        if record is None:
            raise CheckFailed('the recomputed result asks for an SEC answer that the saved result did not record')
        self.records.append(record)
        return None if 'failed' in record else desk_sources.inside(self.root, record['path']).read_bytes()


def classify(holdings, info, limits, lookup):
    """Each holding's SIC code, from its SEC submissions (the run's own copy for the run's company). A holding is
    not classified when its ticker is not in the run's list, when its submissions give no usable SIC code, or when
    it meets the fund rule; it is never looked through. A lookup that fails leaves it classified, its industry not
    known."""
    for holding in holdings:
        holding.update(classified=False, sic=None, known=True)
        if holding['cik'] is None:
            continue
        if holding['cik'] == info['cik']:
            sic, entity = info['sic'], info['entity']
        else:
            answer = submissions(lookup(holding['cik']))
            if answer is None:
                holding.update(classified=True, known=False)
                continue
            sic, entity = answer
        fund = (entity is not None and entity.casefold() in limits['fund_types']) or (
            sic is not None and any(sic.zfill(4).startswith(code) for code in limits['fund_codes']))
        if sic is not None and not fund:
            holding.update(classified=True, sic=sic)


# ----- The action table

def risk_flags(risk, limits):
    """The two risk flags: the desk's own leverage and cash numbers, as its code saved them, against the limits file.
    Each is raised (True), not raised (False), or not used or not evaluated (None), with the line the result prints,
    the amount it compared and what would clear it. Each compares amounts, never a ratio, so a stockholders' deficit
    or a net loss needs no rule of its own: any debt is above a multiple of a deficit, and a floor on a loss is below
    $0. A number the run did not save leaves its flag not evaluated, and it stops nothing."""
    flags = []
    limit, debt, equity = limits['debt_limit'], risk['debt'], risk['equity']
    if limit is None:
        flags.append({'name': 'debt to equity', 'raised': None,
                      'line': 'Debt to equity: not used: your limits file says none.'})
    elif debt is None or equity is None:
        missing = 'long-term debt with its current portion' if debt is None else "stockholders' equity"
        flags.append({'name': 'debt to equity', 'raised': None,
                      'line': f'Debt to equity: not evaluated: the run saved no {missing}.'})
    else:
        most = limit * equity + 0  # + 0: a limit of 0 times a deficit is $0, never -$0
        raised = debt > most
        shape = (', a deficit' if equity < 0 else
                 f", a ratio of {risk['ratio'].quantize(Decimal('0.01'), ROUND_HALF_UP)}"
                 if equity > 0 and risk['ratio'] is not None else '')
        flags.append({'name': 'debt to equity', 'raised': raised, 'amount': most,
                      'clear': f'debt at or below {limit} times equity',
                      'line': (f"Debt to equity: the desk's long-term debt with its current portion is {dollars(debt)} "
                               f"and its stockholders' equity {dollars(equity)}{shape}. Your limit: {limit} times "
                               f'equity, {dollars(most)}. ' + ('Raised: the debt is above it.' if raised else 'Not raised.'))})
    floor, cash, income = limits['cash_floor'], risk['cash_flow'], risk['net_income']
    if floor is None:
        flags.append({'name': 'free cash flow', 'raised': None,
                      'line': 'Free cash flow: not used: your limits file says none.'})
    elif cash is None or income is None:
        missing = 'free cash flow' if cash is None else 'net income'
        flags.append({'name': 'free cash flow', 'raised': None,
                      'line': f'Free cash flow: not evaluated: the run saved no {missing}.'})
    elif risk['period'] is None or risk['period'] != risk['cash_period']:
        flags.append({'name': 'free cash flow', 'raised': None,
                      'line': "Free cash flow: not evaluated: the run's net income and free cash flow are not for one "
                              'period.'})
    else:
        least = floor * income + 0
        raised = cash < least
        flags.append({'name': 'free cash flow', 'raised': raised, 'amount': least,
                      'clear': f'free cash flow at or above {percent(floor)}% of net income',
                      'line': (f"Free cash flow: the desk's free cash flow is {dollars(cash)} and net income "
                               f"{dollars(income)}{', a loss' if income < 0 else ''}, for the period ended "
                               f"{risk['period']}. Your floor: {percent(floor)}% of net income, {dollars(least)}. "
                               + ('Raised: free cash flow is below it.' if raised else 'Not raised.'))})
    return flags


def decide(table, info, limits, holdings):
    """The action table, in order: the first row whose condition holds sets the action. Every condition uses
    unrounded Decimal values; only printing rounds, with one exception: an "about" amount that rounds down to $0
    counts as $0. Returns the action, its reasons, the lines that belong to no row, the numbers behind it, the
    worksheet's lines and what would change it, all as the Markdown prints them."""
    rating, cash, count, level = info['rating'], table['cash'], info['positions_count'], limits['level']
    total = sum((holding['value'] for holding in holdings), Decimal(0)) + cash
    full = total / count
    limit = limits['limit']
    limit_amount = limit * total
    target = min(full, limit_amount)
    aside = limits['aside'] if limits['aside_kind'] == 'dollars' else limits['aside'] * total
    free = max(Decimal(0), cash - aside)
    counted = [holding for holding in holdings if holding['classified'] or limits['not_classified_count']]
    company = next((holding for holding in holdings if holding['cik'] == info['cik']), None)
    held = company is not None
    value = company['value'] if held else Decimal(0)
    unlocked = company['unlocked'] if held else Decimal(0)
    locked = held and company['locked']
    sic = info['sic']
    industry = sic.zfill(4)[:level] if sic else None
    sharing = [holding for holding in holdings if holding is not company and holding['sic']
               and holding['sic'].zfill(4)[:level] == industry]
    not_known = [holding for holding in holdings if holding['classified'] and not holding['known']]
    by_ticker = [item for item in limits['exclude_tickers'] if info['tickers'].get(item) == info['cik']]
    by_code = [code for code in limits['exclude_codes'] if sic and sic.zfill(4).startswith(code)]
    excluded = bool(by_ticker or by_code)
    match = join(by_ticker + [f'SIC {code}' for code in by_code])
    gap = target - value if held else target
    buy = gap if about(free) == 0 else min(gap, free)
    sheet = info['worksheet']
    tested = sheet['buyable'] is not None and sheet['purchase_size'] is not None
    size = Decimal(sheet['purchase_size']) if tested else info['purchase_size']
    above = held and value > limit_amount
    need = value - limit_amount
    stuck = [holding for holding in sharing if not holding['sold_in_full']]
    flags = risk_flags(info['risk'], limits)
    raised = [flag for flag in flags if flag['raised']]
    capped = rating == 'Buy' and bool(raised)  # a raised flag stops a buy: rows 4 and 6 apply as to a Hold
    flagged, clears = join(flag['name'] for flag in raised), join(flag['clear'] for flag in raised)

    def weight(amount):
        return percent(amount / total, limit)

    holds = {
        1: not held and excluded,
        2: held and not locked and (rating == 'Sell' or excluded),
        3: held and locked and (rating == 'Sell' or excluded),
        4: not held and (rating in ('Sell', 'Hold') or capped),
        5: above and not locked,
        6: held and (rating == 'Hold' or capped),
        7: held and rating == 'Buy' and value >= target,
        8: rating == 'Buy' and tested and sheet['buyable'] is False and buy >= size,
        9: held and rating == 'Buy' and value < target,
        10: not held and rating == 'Buy' and bool(sharing) and not limits['shared'],
        11: not held and rating == 'Buy' and limits['cap'] is not None and len(counted) >= limits['cap'],
        12: not held and rating == 'Buy' and free < target,
        13: not held and rating == 'Buy',
    }
    row = next(number for number, holding in holds.items() if holding)
    limit_text = percent(limit)
    cause = ('the desk rates the stock Sell, and your limits exclude ' + match if rating == 'Sell' and excluded
             else 'the desk rates the stock Sell' if rating == 'Sell' else 'your limits exclude ' + match)

    def reason(number):
        if number == 1:
            return f'not held, and your limits exclude {match} (row 1)'
        if number == 2:
            return f'held at {weight(value)}% of the total, with rows you can sell; {cause} (row 2)'
        if number == 3:
            return f'held at {weight(value)}% of the total, and you marked every row as one you cannot sell; {cause} (row 3)'
        if number == 4:
            return (f'not held; the desk rates the stock Buy, but a risk flag is raised: {flagged} (row 4)' if capped
                    else f'not held, and the desk rates the stock {rating} (row 4)')
        if number == 5:
            return f'held at {weight(value)}% of the total, above your limit of {limit_text}% (row 5)'
        if number == 6:
            return (f'held at {weight(value)}% of the total; the desk rates the stock Buy, but a risk flag is raised: '
                    f'{flagged} (row 6)' if capped else
                    f'held at {weight(value)}% of the total, and the desk rates the stock Hold (row 6)')
        if number == 7:
            return f'held at {dollars(value)}, at or above your target of {dollars(target)} (row 7)'
        if number == 8:
            return (f"the worksheet's liquidity test said no at {dollars(size)}, and your buy amount, {dollars(buy)}, "
                    f'is {dollars(size)} or more (row 8)')
        if number == 9:
            return f'held at {dollars(value)}, below your target of {dollars(target)} (row 9)'
        if number == 10:
            return (f"not held; {join(h['name'] for h in sharing)} {'shares' if len(sharing) == 1 else 'share'} its "
                    f'industry, SIC {industry}, and your limits do not allow shared industries (row 10)')
        if number == 11:
            return (f"not held; you hold {len(counted)} {'position' if len(counted) == 1 else 'positions'}, and your "
                    f"positions cap is {limits['cap']} (row 11)")
        if number == 12:
            return f'not held; your free cash, {dollars(free)}, is below your target, {dollars(target)} (row 12)'
        return 'not held, and the desk rates the stock Buy (row 13)'

    reasons = [reason(row)] + [reason(number) for number in (5, 8, 10, 11, 12) if number != row and holds[number]]

    def lot_line(lot):
        text = f"{lot['ticker']}, your row {lot['row']}: {dollars(lot['value'])}; "
        if lot['cost_basis'] is None:
            return text + 'cost basis not given'
        change = lot['value'] - lot['cost_basis']
        text += f"cost basis {dollars(lot['cost_basis'])}; " + (
            f'gain {dollars(change)}' if change > 0 else f'loss {dollars(-change)}' if change < 0 else 'no gain or loss')
        if limits['short_term'] and change > 0:
            if lot['bought'] is None:
                text += '; held one year or less: not known (no bought date)'
            elif one_year_or_less(lot['bought'], table['as_of'], limits):
                text += f"; held one year or less as of {table['as_of'].isoformat()}"
        return text

    details, add = [], Decimal(0)
    if row == 1:
        action = 'Not for this account'
    elif row == 2:
        action = f'Sell the unlocked rows: {dollars(unlocked)}, their value.'
        if company['partly_locked']:
            details.append(f'The rows you marked as ones you cannot sell stay: {dollars(value - unlocked)}.')
    elif row == 3:
        action = 'Hold: you marked it as one you cannot sell'
    elif row == 4:
        action = 'No action: a risk flag is raised' if capped else 'No action'
    elif row == 5:
        action = f'Trim to the limit: sell about {dollars(about(need, up=True, cap=unlocked))} from the unlocked rows.'
        if need > unlocked:
            details.append(f'They cannot reach the limit: after that sale the position stays at '
                           f'{weight(value - unlocked)}% of the total, above your limit of {limit_text}%.')
    elif row == 6:
        action = 'Hold: a risk flag is raised' if capped else 'Hold'
    elif row == 7:
        action = 'Hold: already at your target'
    elif row == 8:
        action = f"Not buyable at your size: the worksheet's liquidity test said no at {dollars(size)}"
    elif row == 9:
        add = about(min(target - value, free))
        action = (f"Add about {dollars(add)}: the smaller of (the target − the position's value) and the free cash."
                  if add else 'Hold')
    elif row == 10:
        action = (f"Not for this account while you hold {join(h['name'] for h in stuck)}, which "
                  f"{'has' if len(stuck) == 1 else 'have'} rows you marked as ones you cannot sell" if stuck else
                  f"Buy only by replacing {join(h['name'] for h in sharing)} (SIC {industry}): every position in that industry.")
    elif row == 11:
        action = ('Buy only by selling a position first.' if any(h['sold_in_full'] for h in counted)
                  else 'Not for this account: no position can be sold in full')
    elif row == 12:
        cash_buy = about(free)
        action = (f'Buy about {dollars(cash_buy)}, the free cash.' if cash_buy
                  else 'Buy only by selling or trimming another position.' if any(h['unlocked'] for h in holdings)
                  else 'No free cash, and no position you can sell')
    else:
        action = f'Buy about {dollars(about(target))}, the target'
    if row in (2, 5):
        # Row 2 sells every unlocked row; row 5 lists them all, and the client chooses which to sell.
        details += [lot_line(lot) for lot in company['rows'] if not lot['locked']]

    lines = []
    if above and locked:
        lines.append('above your limit; not trimmed because you marked it as one you cannot sell')
    if limits['exclude_codes'] and not sic:
        lines.append("your industry exclusions were not checked: the company's SEC submissions give no SIC code")
    if rating == 'Buy' and not held and not limits['shared']:
        lines += (["row 10 could not check the company's industry"] if not sic
                  else [f"row 10 could not check {h['name']}'s industry" for h in not_known])
    if aside > cash:
        lines.append(f'your cash is {dollars(aside - cash)} below what you keep aside')
    if limit_amount < full:
        lines.append(f'your limit of {limit_text}% of the total ({dollars(limit_amount)}) is below one full position '
                     f'({dollars(full)}); a member of the desk can decide whether to change it')

    no_longer = ('a later run of the desk no longer rates the stock Sell and your limits no longer exclude ' + match
                 if rating == 'Sell' and excluded else 'a later run of the desk no longer rates the stock Sell'
                 if rating == 'Sell' else 'your limits no longer exclude ' + match)
    if row == 1:
        change = f'This changes if your limits no longer exclude {match}.'
    elif row in (2, 3):
        change = f'This changes if {no_longer}.'
    elif row == 4:
        change = (f'This changes if a later run of the desk rates the stock Buy with no risk flag raised: {clears}.'
                  if capped else 'This changes if a later run of the desk rates the stock Buy.')
    elif row == 5:
        change = ('This changes if your limit changes, or if a later run rates the stock Sell.' if need > unlocked else
                  f'This changes if the position is at or below your limit of {limit_text}% of the total, or if a '
                  f'later run rates the stock Sell.')
    elif row == 6:
        change = (f'This changes if a later run rates the stock Buy with no risk flag raised ({clears}), or rates it '
                  f'Sell.' if capped else 'This changes if a later run rates the stock Buy or Sell.') + (
            f' It also changes if the position grows above your limit of {limit_text}% of the total.' if unlocked else '')
    elif row == 7:
        change = (f'This changes if the position falls below your target of {dollars(target)}, or if a later run '
                  f'rates the stock Sell.')
    elif row == 8:
        change = f'This changes if a later run\'s worksheet says yes to "Can you buy it" at {dollars(size)}.'
    elif row == 9:
        change = ('This changes when you have free cash to add.' if not add and about(free) == 0 else
                  f'This changes when the position reaches your target of {dollars(target)}, or if a later run '
                  f'rates the stock Hold or Sell.')
    elif row == 10:
        change = ('This changes if your limits allow shared industries.' if stuck else
                  f'This changes if your limits allow shared industries, or when you no longer hold a position in '
                  f'SIC {industry}.')
    elif row == 11:
        change = ('This changes if your positions cap changes.' if not any(h['sold_in_full'] for h in counted) else
                  f"This changes when you hold fewer than {limits['cap']} positions, or if your positions cap changes.")
    elif row == 12:
        change = f'This changes when your free cash reaches your target of {dollars(target)}.'
    else:
        change = (f'This changes if a later run rates the stock Hold or Sell, or if your free cash falls below your '
                  f'target of {dollars(target)}.')
    information = [f"{h['name']} is {weight(h['value'])}% of the total, above your limit of {limit_text}%; the desk "
                   f'has no rating for it, so this is information only.'
                   for h in holdings if h is not company and h['value'] > limit_amount]

    values = [h['value'] for h in counted]
    effective = (str((sum(values) ** 2 / sum(v * v for v in values)).quantize(Decimal('0.1'), ROUND_HALF_UP))
                 if values else 'not computed: no positions')
    top = max((h['value'] for h in holdings), default=Decimal(0))
    tops = [h['name'] for h in holdings if h['value'] == top]  # a tie names every holding that shares the top value
    largest = f'{join(tops)} ({dollars(top)}, {weight(top)}% of the total)' if holdings else 'none'
    numbers = [f'Total: {dollars(total)}: your holdings, {dollars(total - cash)}, and your cash, {dollars(cash)}.',
               f'Cash kept aside: {dollars(aside)}. Free cash: {dollars(free)}.',
               f"Positions count, from the run's spinoff-rules.md: {count}. Positions cap: "
               f"{limits['cap'] if limits['cap'] is not None else 'none'}. Positions you hold: {len(counted)}.",
               f'A full position: {dollars(full)}. Your target: {dollars(target)}.']
    if held:
        numbers.append(f"{company['name']} held: {dollars(value)}, {weight(value)}% of the total.")
    numbers.append(f"The company's industry: SIC {industry}, the first {level} digits of SIC {sic.zfill(4)}. Positions "
                   f"that share it: {join(h['name'] for h in sharing) or 'none'}." if sic else
                   "The company's industry: not known (its SEC submissions give no SIC code).")
    numbers += [f'Effective number of positions: {effective}.',
                f'Largest position: {largest}. Your limit: {limit_text}% of the total ({dollars(limit_amount)}).']
    unclassified = [h['name'] for h in holdings if not h['classified']]
    if unclassified:
        numbers.append(f'Not classified: {join(unclassified)}. Check the spelling; a share class is written with a '
                       f'dash, as in ZZZZ-A.')

    worksheet = [f"View: {sheet['view']}. The low case is {sheet['price_vs_low']}. Conviction: {sheet['conviction']} "
                 f"({sheet['conviction_reason']}). These never change the action."]
    if tested:
        compared, label = (buy, 'your buy amount') if rating == 'Buy' and buy > 0 else (target, 'your target')
        fits = ('buyable at your size' if sheet['buyable'] and size >= compared else
                'not buyable at your size' if not sheet['buyable'] and size <= compared else 'not tested at your size')
        worksheet.append(f"Can you buy it: {'yes' if sheet['buyable'] else 'no'}, tested at {dollars(size)}; "
                         f'{fits} ({label}, {dollars(compared)}).')
    else:
        worksheet.append(f"Can you buy it: not tested ({sheet['reason']}). The rules' purchase size: {dollars(size)}.")

    amounts = {'total': total, 'cash': cash, 'holdings': total - cash, 'cash_kept_aside': aside, 'free_cash': free,
               'full_position': full, 'target': target, 'limit_amount': limit_amount, 'buy_amount': buy,
               'purchase_size': size, 'company_value': value}
    risk = info['risk']
    # The run's numbers behind the flags and the amounts they were compared with; None where there is none.
    compared = {'debt': risk['debt'], 'equity': risk['equity'], 'debt_limit_amount': flags[0].get('amount'),
                'free_cash_flow': risk['cash_flow'], 'net_income': risk['net_income'],
                'cash_floor_amount': flags[1].get('amount')}
    return {'row': row, 'action': action, 'reasons': reasons, 'lines': lines, 'details': details, 'numbers': numbers,
            'risks': [flag['line'] for flag in flags] + [RISK_CLOSING], 'worksheet': worksheet,
            'changes': [change] + information,
            'values': {**{name: cents(amount) for name, amount in amounts.items()},
                       **{name: None if amount is None else cents(amount + 0) for name, amount in compared.items()}}}


# ----- One result: computed, written as JSON and Markdown, and checked

def footer(state):
    """The course's three lines. The middle one names the tools behind this check, the desk's code and the model
    whose rating it reads, and claims no human source verification."""
    middle = f"AI assistance: {TOOLS} (this check's code); "
    if isinstance(state, dict):
        middle += (f"{state.get('tools') or 'tools the run did not record'} (the desk's code); "
                   f"{state.get('model') or 'a model the run did not record'} (the rating this check reads); ")
    return [FOOTER_FIRST, middle + 'no model was called for this check. No human source verification is claimed.',
            FOOTER_LAST]


def compute(root, run, given, limits_bytes, lookup, now, recorded=None):
    """One result from the client's input and the saved or given files. The check's first run and --check both call
    it, so --check recomputes exactly what was saved."""
    table = read_table(given['holdings'], given['cash'], given['as_of'], now.date())
    reader = RunReader(root, run)
    try:
        info = reader.read(now)
        limits = read_limits(None if limits_bytes is None else as_text(limits_bytes))
        if isinstance(limits, str):
            raise NotComputed(limits)
        holdings = group(table['rows'], info['tickers'])
        classify(holdings, info, limits, lookup)
        decided = decide(table, info, limits, holdings)
        rating = (f"The desk's rating of the stock: {info['rating']} (unchanged; verified_report.md, line "
                  f"{info['rating_line']}; " + (f'run of {reader.run_date})' if reader.run_date else f'run {run.name})'))
    except NotComputed as stop:
        decided, rating = {'row': 0, 'action': f'Not computed: {stop.reason}'}, None
    recorded = recorded or {}
    return {'schema': 2, 'run': run.relative_to(root).as_posix(), 'clock': given['clock'],
            'as_of': table['as_of'].isoformat(), 'title': f'Portfolio check: {reader.company or run.name}',
            'subtitle': f'Run {run.name}' + (f', of {reader.run_date}' if reader.run_date else '')
                        + f". Holdings as of {table['as_of'].isoformat()}.",
            'rating': rating, **decided, 'footer': footer(reader.state), 'files': reader.files,
            'sec': lookup.records, 'input': recorded.get('input'), 'limits': recorded.get('limits')}


def to_json(result):
    return json.dumps(result, indent=2, ensure_ascii=False) + '\n'


def markdown(result):
    """The client's result. A row-0 result prints only the title, the action, "Not considered" and the footer."""
    out = [f"# {result['title']}", '', result['subtitle'], '']
    if result['row']:
        out += [result['rating'], '']
    out += [f"For your portfolio: {result['action']}", '']
    if result['row']:
        out += [f'- {line}' for line in result['reasons'] + result['lines']] + ['']
        if result['details']:
            out += [f'- {line}' for line in result['details']] + ['']
        for heading, key in (('The numbers behind it', 'numbers'), ('Risk flags', 'risks'),
                             ('The worksheet', 'worksheet'), ('What would change this', 'changes')):
            out += [f'## {heading}', ''] + [f'- {line}' for line in result[key]] + ['']
    out += ['## Not considered', '', NOT_CONSIDERED, '']
    out += [result['footer'][0], '', result['footer'][1], '', result['footer'][2]]
    return '\n'.join(out) + '\n'


def run_folder(root, folder):
    """('live' or 'practice', the run's folder): only a direct child of this repository's runs/live or
    runs/practice is read. Any other folder, a folder inside a run or output/ included, is refused."""
    run = Path(folder).resolve()
    for kind in ('live', 'practice'):
        if run.parent == (Path(root) / 'runs' / kind).resolve() and run.is_dir():
            return kind, run
    raise Refused('the run folder must be a direct child of runs/live or runs/practice')


def private_file(root, path):
    """True when a client's file may be read: outside this repository, or inside it, not tracked by git and ignored
    by it. Any other answer, no git included, refuses it."""
    root, path = Path(root).resolve(), Path(path).resolve()
    if not path.is_relative_to(root):
        return True
    try:
        tracked = subprocess.run(['git', 'ls-files', '--error-unmatch', '--', str(path)], cwd=root, capture_output=True)
        ignored = subprocess.run(['git', 'check-ignore', '-q', '--', str(path)], cwd=root, capture_output=True)
    except OSError:
        return False
    return tracked.returncode != 0 and ignored.returncode == 0


def write_text(path, text):
    with open(path, 'x', encoding='utf-8', newline='\n') as handle:
        handle.write(text)


def fit(root, folder, holdings_text, cash_text, as_of_text, limits_path, transport, user_agent, now):
    """The command's work, and the page's: refuse what cannot be read, take the lock, compute, save the four files,
    run --check on them, and rename the result to "rejected" when that check fails. Returns (row, the result's
    Markdown path, whether the check passed)."""
    root = Path(root).resolve()
    kind, run = run_folder(root, folder)
    read_table(holdings_text, cash_text, as_of_text, now.date())  # every refusal before the lock or any file
    limits_path = Path(limits_path)
    limits_bytes = limits_path.read_bytes() if limits_path.is_file() else None
    portfolio = root / 'runs' / 'portfolio'
    portfolio.mkdir(parents=True, exist_ok=True)
    lock = portfolio / '.lock'
    try:
        open(lock, 'x', encoding='utf-8').close()
    except FileExistsError:
        raise Busy(BUSY) from None
    try:
        given = {'holdings': holdings_text, 'cash': cash_text, 'as_of': as_of_text, 'clock': now.isoformat()}
        result = compute(root, run, given, limits_bytes, Lookups(root, transport, user_agent), now)
        where = portfolio / kind / run.name
        where.mkdir(parents=True, exist_ok=True)
        n = 1 + max((int(match[1]) for name in os.listdir(where) if (match := NUMBERED.fullmatch(name))), default=0)
        write_text(where / f'input {n}.json', json.dumps(given, indent=2, ensure_ascii=False) + '\n')
        result['input'] = {'path': (where / f'input {n}.json').relative_to(root).as_posix(),
                           'sha256': desk_sources.digest(where / f'input {n}.json')}
        if limits_bytes is not None:
            with open(where / f'limits {n}.md', 'xb') as handle:
                handle.write(limits_bytes)
            result['limits'] = {'path': (where / f'limits {n}.md').relative_to(root).as_posix(),
                                'sha256': hashlib.sha256(limits_bytes).hexdigest()}
        write_text(where / f'fit {n}.json', to_json(result))
        write_text(where / f'fit {n}.md', markdown(result))
        try:
            check(root, where / f'fit {n}.json')
        except Exception:
            for suffix in ('.json', '.md'):
                if (where / f'fit {n} rejected{suffix}').exists():
                    raise FileExistsError('a rejected result already has this number') from None
            for suffix in ('.json', '.md'):
                os.rename(where / f'fit {n}{suffix}', where / f'fit {n} rejected{suffix}')
            return result['row'], where / f'fit {n} rejected.md', False
        return result['row'], where / f'fit {n}.md', True
    finally:
        lock.unlink(missing_ok=True)


def check(root, fit_json):
    """Recompute a saved result from its saved files alone and compare bytes: the hook for this result, modeled on
    core_claim_lines.check. A relative path is read from the root, as the command prints it. It reads no clock and
    fetches nothing, and it opens only files inside the root, never one under sources/licensed/. It names a missing
    or changed SEC answer by its place in the result, never by its file name, which is the sha256 of a URL that names
    a holding."""
    root = Path(root).resolve()
    fit_json = Path(fit_json) if Path(fit_json).is_absolute() else root / fit_json
    try:
        saved_bytes = fit_json.read_bytes()
        saved = json.loads(saved_bytes)
        files = list(saved['files']) + [saved['input']] + ([saved['limits']] if saved['limits'] else [])
        answers, run = list(saved['sec']), str(saved['run'])
    except (OSError, ValueError, KeyError, TypeError):
        raise CheckFailed(f'{fit_json.name} cannot be read') from None
    try:
        kind, run = run_folder(root, root / run)
    except Refused:
        raise CheckFailed(f'{run} is missing or is not a run folder') from None

    def unchanged(path, expected):
        try:
            return not licensed(path) and desk_sources.digest(desk_sources.inside(root, path)) == expected
        except (OSError, ValueError):
            return False

    for record in files:
        if not unchanged(record['path'], record['sha256']):
            raise CheckFailed(f"{record['path']} is missing or changed")
    for place, record in enumerate(answers, 1):
        if 'path' in record and not unchanged(record['path'], record['sha256']):
            raise CheckFailed(f'SEC answer {place} of the result is missing or changed')
    given = json.loads(desk_sources.inside(root, saved['input']['path']).read_text(encoding='utf-8'))
    limits = desk_sources.inside(root, saved['limits']['path']).read_bytes() if saved['limits'] else None
    with desk_sources.no_fetch():
        result = compute(root, run, given, limits, Recorded(root, answers), datetime.fromisoformat(given['clock']),
                         {'input': saved['input'], 'limits': saved['limits']})
    if to_json(result).encode('utf-8') != saved_bytes:
        raise CheckFailed(f'{fit_json.name} differs from the result recomputed from the saved files')
    page = fit_json.with_name(fit_json.name[:-len('.json')] + '.md')
    try:
        same = page.read_bytes() == markdown(result).encode('utf-8')
    except OSError:
        same = False
    if not same:
        raise CheckFailed(f'{page.name} is missing or differs from the result recomputed from the saved files')


# ----- The command

def user_agent(root):
    """SEC_USER_AGENT from the environment, else from the .env of this root, as desk.setting reads settings. Never
    printed or saved."""
    value = os.environ.get('SEC_USER_AGENT')
    env = Path(root) / '.env'
    if not value and env.is_file():
        from dotenv import dotenv_values
        value = dotenv_values(env).get('SEC_USER_AGENT')
    return (value or '').strip()


class Arguments(argparse.ArgumentParser):
    def error(self, message):
        raise Usage()


def main(argv=None, root=ROOT):
    """Prints the row and the result's path, a refusal's row, column and rule, or an error's type: never a holding,
    an amount, an SEC URL or an exception's text. Exit codes: 0 saved and checked, "not computed" included;
    1 refused; 2 check failed; 3 any other error, a refused lock included."""
    parser = Arguments(add_help=False)
    parser.add_argument('run_folder', nargs='?')
    for option in ('--holdings', '--cash', '--as-of', '--limits', '--check'):
        parser.add_argument(option)
    try:
        args = parser.parse_args(argv)
        client = (args.run_folder, args.holdings, args.cash, args.as_of, args.limits)
        if args.check is not None and any(item is not None for item in client):
            raise Usage()
        if args.check is None and any(item is None for item in client[:4]):
            raise Usage()
    except Usage:
        print(USAGE)
        return 1
    if args.check is not None:
        try:
            check(root, args.check)
        except Exception as error:
            print(f'check: FAIL {args.check}: ' + (str(error) if isinstance(error, CheckFailed) else type(error).__name__))
            return 2
        print(f'check: PASS {args.check}')
        return 0
    try:
        holdings = Path(args.holdings)
        if not private_file(root, holdings):
            raise Refused('a holdings file inside this repository must be git-ignored and not tracked')
        # The team's file at the root is tracked and holds no real person's limits; a client's own file must be
        # outside the repository or git-ignored, as a holdings file must.
        team = Path(root).resolve() / 'portfolio-limits.md'
        limits = Path(args.limits) if args.limits else team
        if limits.resolve() != team and not private_file(root, limits):
            raise Refused('a limits file inside this repository must be git-ignored and not tracked')
        text = holdings.read_text(encoding='utf-8-sig')
        row, path, passed = fit(root, args.run_folder, text, args.cash, args.as_of, limits, None, user_agent(root),
                                datetime.now(EASTERN))
    except Refused as refused:
        print(f'refused: {refused}')
        return 1
    except Busy:
        print(BUSY)
        return 3
    except Exception as error:
        print(f'error: {type(error).__name__}')
        return 3
    shown = path.relative_to(Path(root).resolve()).as_posix()
    if not passed:
        print(f'check: FAIL {shown}')
        return 2
    print(f'For your portfolio: row {row}')
    print(shown)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
