"""portfolio_fit.py end to end, on a made-up run folder in a temporary repository root: the SEC lookups through a
test transport (never the network), the lock, the saved files, --check, the command and what it prints.

Every ticker, CIK, SIC code, amount, rule and limit here is made up. The run's company is ZZZZ-A (CIK 0000999999,
shared with ZZZZ-B); ZZZQ is in no ticker list. No test reads runs/live/, runs/practice/ or a real .env.
"""
from contextlib import redirect_stdout
from datetime import datetime
import hashlib
import io
import json
import os
from pathlib import Path
import subprocess
import tempfile
import time
import unittest
from unittest.mock import patch

import requests

import desk_sources
import portfolio_fit as fit

NOW = datetime.fromisoformat('2026-12-08T10:00:00-05:00')
RUN = 'ZZZZ-A_2026-11-17_09-12-13.123456'
WORKSHEET = 'Spinoff worksheet, ZZZZ-A, 2026-11-17, 09-12-13.123456.md'
AGENT = 'Made-up Test Agent test@example.invalid'
# Made up for tests, chosen only to exercise the parser: these are not the team's worksheet rules.
RULES = '\n'.join([
    'Owner cash flow: after-tax earnings plus depreciation and amortization, the average of the last 3 fiscal years.',
    'Negative owner cash flow: Low case = net cash.',
    'Low case: owner cash flow ÷ 11%', 'Mid case: owner cash flow ÷ 8%',
    'Client portfolio: $80,000', 'Purchase size: $80,000 ÷ 8 positions = $10,000',
    'Liquidity: median daily dollar volume over the last 30 trading days; purchase size ≤ 4% of it, completed within 5 trading days.',
    'Price at or below the low case.', 'No conviction: otherwise.']) + '\n'
# Made up for tests, chosen only to exercise each rule: these are not the team's limits.
LIMITS = '\n'.join(['Limits made up for a test', '',
                    'Industry level: 2 digits', 'Source: made up', 'Shared industries: no', 'Source: made up',
                    'Limit per position: 20%', 'Source: made up', 'Cash kept aside: $0', 'Source: made up',
                    'Positions cap: none', 'Source: made up', 'Not-classified holdings count as positions: no',
                    'Source: made up', 'Fund rule: none', 'Source: made up', 'Exclusions: none', 'Source: made up',
                    'Debt to equity limit: none', 'Source: made up', 'Free cash flow floor: none', 'Source: made up',
                    'Short-term flag: no', 'Source: made up']) + '\n'
# Made up for tests: the desk's leverage and cash numbers, saved as a run saves them in calculated_facts.json and
# facts.json. No run saved these numbers.
CALCULATED = {'metrics': {'debt_to_equity': {'formula': '(30000000 + 0) / 20000000', 'value': 1.5, 'unit': 'ratio'},
                          'long_term_debt_with_current_portion': {'formula': '30000000 + 0', 'value': 30000000, 'unit': 'USD'},
                          'free_cash_flow': {'formula': '9000000 - 2000000', 'value': 7000000, 'unit': 'USD'}},
              'quarter_results': {}}
FACTS = {'stockholders_equity': {'value': 20000000, 'period_end': '2026-06-30'},
         'net_income': {'value': 10000000, 'period_end': '2026-06-30'},
         'cash_from_operations': {'value': 9000000, 'period_end': '2026-06-30'}}
TICKER_LIST = {'0': {'cik_str': 999999, 'ticker': 'ZZZZ-A', 'title': 'Made Up Stores'},
               '1': {'cik_str': 999999, 'ticker': 'ZZZZ-B', 'title': 'Made Up Stores'},
               '2': {'cik_str': 999991, 'ticker': 'ZZZA', 'title': 'Made Up Diner'},
               '3': {'cik_str': 999992, 'ticker': 'ZZZB', 'title': 'Made Up Software'},
               '4': {'cik_str': 999996, 'ticker': 'ZZZE', 'title': 'Made Up Empty'}}
ANSWERS = {fit.SUBMISSIONS_URL.format('0000999991'): {'sic': '5812', 'entityType': 'operating'},
           fit.SUBMISSIONS_URL.format('0000999992'): {'sic': '7372', 'entityType': 'operating'},
           fit.SUBMISSIONS_URL.format('0000999996'): {'sic': '', 'entityType': 'operating'}}
MARKER = 'made-up-failure-text'


class Transport:
    """Made-up SEC answers for the made-up CIKs. It records each URL it is asked for and the time it was asked."""

    def __init__(self, fail=()):
        self.fail, self.urls, self.times = fail, [], []

    def __call__(self, url, **options):
        self.urls.append(url)
        self.times.append(time.monotonic())
        if url in self.fail:
            raise ConnectionError(f'{MARKER} {url}')
        response = requests.Response()
        response.url = url
        response.status_code = 200 if url in ANSWERS else 404
        response._content = json.dumps(ANSWERS.get(url, {})).encode()
        return response


def reseal(run):
    """artifacts.json again after a test changed the made-up run: the sha256 of every other file in it."""
    seal = {path.relative_to(run).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
            for path in sorted(run.rglob('*')) if path.is_file() and path.name != 'artifacts.json'}
    (run / 'artifacts.json').write_text(json.dumps({'files': seal}), encoding='utf-8')


def make_run(root, rating_lines=('**Rating: Buy**',), state=None, sic='5814', kind='live', calculated=CALCULATED):
    """A made-up complete group-desk run, sealed as desk.py seals one: artifacts.json holds every file's sha256.
    With calculated=None the run has no calculated_facts.json, as a run that never computed its metrics."""
    run = root / 'runs' / kind / RUN
    files = {
        'desk_run.json': json.dumps({'status': 'complete', 'final_report': 'final_report.md', 'worksheet': WORKSHEET,
                                     'started_at': '2026-11-17T09:12:13.123456-05:00', 'tools': 'Made-up tools',
                                     'model': 'made-up-model', **(state or {})}),
        'facts.json': json.dumps({'ticker': 'ZZZZ-A', 'cik': '0000999999', 'company': 'Made Up Stores', 'facts': FACTS}),
        'verified_report.md': '\n'.join(['# Made Up Stores', '', '## Investment Recommendation', '', *rating_lines, '', '## Risks', '']),
        'final_report.md': 'A made-up report.\n',
        'inputs/spinoff-rules.md': RULES,
        WORKSHEET: 'A made-up worksheet.\n',
        WORKSHEET[:-3] + '.json': json.dumps({'conviction': 'low', 'conviction_reason': 'made up', 'view': {'direction': 'not computed'},
                                              'price_vs_low': {'comparison': 'not computed'},
                                              'liquidity': {'purchase_size': 10000.0, 'buyable': True, 'reason': None}}),
    }
    responses = {}
    for url, answer in ((fit.TICKERS_URL, TICKER_LIST),
                        (fit.SUBMISSIONS_URL.format('0000999999'), {'sic': sic, 'entityType': 'operating'})):
        path = 'sources/http/' + hashlib.sha256(url.encode()).hexdigest() + '.bin'
        files[path] = json.dumps(answer)
        responses[url] = {'path': path, 'sha256': hashlib.sha256(files[path].encode()).hexdigest(), 'parts': ['data']}
    files['sources.json'] = json.dumps({'responses': responses, 'filings': {}})
    if calculated is not None:
        files['calculated_facts.json'] = json.dumps(calculated)
    for name, text in files.items():
        (run / name).parent.mkdir(parents=True, exist_ok=True)
        (run / name).write_bytes(text.encode('utf-8'))
    seal = {name: hashlib.sha256(text.encode('utf-8')).hexdigest() for name, text in files.items()}
    (run / 'artifacts.json').write_text(json.dumps({'files': seal}), encoding='utf-8')
    return run


class Check(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.run = make_run(self.root)
        self.limits = self.root / 'portfolio-limits.md'
        self.limits.write_text(LIMITS, encoding='utf-8')
        self.transport = Transport()
        # No real waits: SEC's spacing and its retries would only slow these tests. One test turns waits back on.
        self.sleeping = patch('time.sleep')
        self.sleeping.start()
        self.addCleanup(self.sleeping.stop)

    def fit(self, holdings='ticker,value\nZZZB,10000\n', cash='90000', folder=None, transport=None, agent=AGENT, limits=None):
        return fit.fit(self.root, folder or self.run, holdings, cash, '2026-12-01', limits or self.limits,
                       transport or self.transport, agent, NOW)

    def saved(self, n=1, kind='live'):
        where = self.root / 'runs/portfolio' / kind / RUN
        return where, json.loads((where / f'fit {n}.json').read_text(encoding='utf-8')), (where / f'fit {n}.md').read_text(encoding='utf-8')

    def files_under_portfolio(self):
        return sorted(path.relative_to(self.root).as_posix() for path in (self.root / 'runs/portfolio').rglob('*') if path.is_file())


class SavedResults(Check):
    def test_a_result_is_saved_checked_and_numbered(self):
        row, path, passed = self.fit('ticker,value\nZZZA,10000\n')
        self.assertEqual((row, passed, path.name), (10, True, 'fit 1.md'))
        where, data, text = self.saved()
        self.assertEqual(sorted(p.name for p in where.iterdir()), ['fit 1.json', 'fit 1.md', 'input 1.json', 'limits 1.md'])
        self.assertEqual((where / 'limits 1.md').read_bytes(), self.limits.read_bytes())
        given = json.loads((where / 'input 1.json').read_text(encoding='utf-8'))
        self.assertEqual(given, {'holdings': 'ticker,value\nZZZA,10000\n', 'cash': '90000', 'as_of': '2026-12-01',
                                 'clock': NOW.isoformat()})
        self.assertEqual(data['sec'], [{'url': fit.SUBMISSIONS_URL.format('0000999991'),
                                        'path': 'runs/portfolio/sec/sources/http/'
                                                + hashlib.sha256(fit.SUBMISSIONS_URL.format('0000999991').encode()).hexdigest() + '.bin',
                                        'sha256': hashlib.sha256(json.dumps(ANSWERS[fit.SUBMISSIONS_URL.format('0000999991')]).encode()).hexdigest()}])
        self.assertIn(f'runs/live/{RUN}/desk_run.json', [record['path'] for record in data['files']])
        self.assertFalse(any('licensed' in record['path'] for record in data['files']))
        self.assertTrue(text.startswith(f'# Portfolio check: Made Up Stores (ZZZZ-A)\n\nRun {RUN}, of 2026-11-17. Holdings as of '
                                        '2026-12-01.\n\nThe desk\'s rating of the stock: Buy (unchanged; verified_report.md, '
                                        'line 5; run of 2026-11-17)\n\nFor your portfolio: Buy only by replacing ZZZA (SIC 58): '
                                        'every position in that industry.\n\n- not held; ZZZA shares its industry'))
        self.assertTrue(text.endswith('This is a learning exercise, not financial advice.\n\nAI assistance: Claude Code (this '
                                      "check's code); Made-up tools (the desk's code); made-up-model (the rating this check "
                                      'reads); no model was called for this check. No human source verification is claimed.'
                                      '\n\nAny remaining errors are my own.\n'))
        self.assertIsNone(fit.check(self.root, where / 'fit 1.json'))
        self.assertEqual(self.fit()[1].name, 'fit 2.md')
        self.assertFalse((self.root / 'runs/portfolio/.lock').exists())
        self.assertEqual(list(self.run.rglob('*portfolio*')), [])

    def test_a_raised_risk_flag_is_saved_printed_and_checked(self):
        # Made up for a test, chosen only to raise the flag: not the team's limit.
        self.limits.write_text(LIMITS.replace('Debt to equity limit: none', 'Debt to equity limit: 1.2'), encoding='utf-8')
        row, path, passed = self.fit('ticker,value\nZZZB,10000\n')
        self.assertEqual((row, passed), (4, True))
        where, data, text = self.saved()
        self.assertIn('\n\nFor your portfolio: No action: a risk flag is raised\n\n', text)
        self.assertIn("\n\n## Risk flags\n\n- Debt to equity: the desk's long-term debt with its current portion is "
                      "$30,000,000 and its stockholders' equity $20,000,000, a ratio of 1.50. Your limit: 1.2 times equity, "
                      '$24,000,000. Raised: the debt is above it.\n- Free cash flow: not used: your limits file says none.\n',
                      text)
        self.assertEqual([data['values'][name] for name in ('debt', 'equity', 'debt_limit_amount', 'cash_floor_amount')],
                         ['30000000.00', '20000000.00', '24000000.00', None])
        self.assertIn(f'runs/live/{RUN}/calculated_facts.json', [record['path'] for record in data['files']])
        self.assertIsNone(fit.check(self.root, where / 'fit 1.json'))

    def test_a_run_without_calculated_facts_evaluates_no_flag_and_stops_nothing(self):
        (self.run / 'calculated_facts.json').unlink()
        make_run(self.root, calculated=None)
        self.limits.write_text(LIMITS.replace('Debt to equity limit: none', 'Debt to equity limit: 1.2'), encoding='utf-8')
        row, path, passed = self.fit('ticker,value\nZZZB,10000\n')
        self.assertEqual((row, passed), (13, True))
        self.assertIn('\n- Debt to equity: not evaluated: the run saved no long-term debt with its current portion.\n',
                      self.saved()[2])

    def test_an_answer_is_fetched_once_and_requests_are_spaced(self):
        self.sleeping.stop()  # real waits: the two lookups of one check are at least half a second apart
        self.fit('ticker,value\nZZZA,10000\nZZZB,1000\n')
        self.assertEqual(len(self.transport.times), 2)
        self.assertGreaterEqual(self.transport.times[1] - self.transport.times[0], 0.45)
        self.fit('ticker,value\nZZZA,10000\nZZZB,2000\n')
        self.assertEqual(sorted(self.transport.urls), sorted([fit.SUBMISSIONS_URL.format('0000999991'),
                                                             fit.SUBMISSIONS_URL.format('0000999992')]))

    def test_the_spacing_waits_only_for_what_is_left_of_half_a_second(self):
        now, waits, sent = [100.0], [], []
        send = fit.spaced(lambda url, **options: sent.append(url), clock=lambda: now[0], sleep=waits.append,
                          last=[float('-inf')])
        send('first')
        now[0] += 0.1
        send('second')
        now[0] += 2
        send('third')
        self.assertEqual(sent, ['first', 'second', 'third'])
        self.assertEqual(len(waits), 1)
        self.assertAlmostEqual(waits[0], 0.4)

    def test_a_failed_lookup_leaves_the_industry_not_known_and_keeps_no_error_text(self):
        failing = Transport(fail=(fit.SUBMISSIONS_URL.format('0000999992'),))
        output = io.StringIO()
        with redirect_stdout(output):
            row, path, passed = self.fit('ticker,value\nZZZB,10000\nZZZE,5000\n', transport=failing)
        where, data, text = self.saved()
        self.assertEqual((row, passed), (13, True))
        self.assertIn("- row 10 could not check ZZZB's industry", text)
        self.assertIn('Not classified: ZZZE.', text)
        self.assertEqual(data['sec'][0], {'url': fit.SUBMISSIONS_URL.format('0000999992'), 'failed': 'ConnectionError'})
        for name in os.listdir(where):
            self.assertNotIn(MARKER, (where / name).read_text(encoding='utf-8'))
        self.assertNotIn(MARKER, output.getvalue())

    def test_row_0_is_decided_before_any_sec_request(self):
        self.limits.unlink()
        row, path, passed = self.fit('ticker,value\nZZZA,10000\n')
        where, data, text = self.saved()
        self.assertEqual((row, passed, self.transport.urls), (0, True, []))
        self.assertEqual(sorted(os.listdir(where)), ['fit 1.json', 'fit 1.md', 'input 1.json'])
        self.assertIsNone(data['limits'])
        self.assertEqual(text, f'# Portfolio check: Made Up Stores (ZZZZ-A)\n\nRun {RUN}, of 2026-11-17. Holdings as of 2026-12-01.\n\n'
                               'For your portfolio: Not computed: the limits file is missing\n\n## Not considered\n\n'
                               + fit.NOT_CONSIDERED + '\n\nThis is a learning exercise, not financial advice.\n\nAI assistance: '
                               "Claude Code (this check's code); Made-up tools (the desk's code); made-up-model (the rating "
                               'this check reads); no model was called for this check. No human source verification is '
                               'claimed.\n\nAny remaining errors are my own.\n')
        self.limits.write_text(LIMITS.replace('Positions cap: none', 'Positions cap: FILL'), encoding='utf-8')
        self.assertEqual(self.fit('ticker,value\nZZZA,10000\n')[0], 0)
        self.assertIn('For your portfolio: Not computed: the limits file has an unfilled FILL field: Positions cap',
                      self.saved(2)[2])
        self.assertEqual(self.transport.urls, [])

    def test_row_0_reasons_from_the_run(self):
        cases = [
            (lambda run: (run / 'desk_run.json').unlink(), 'the portfolio check reads group-desk runs only'),
            (lambda run: (run / 'desk_run.json').write_text('{', encoding='utf-8'), "the run's desk_run.json cannot be read"),
            (lambda run: (run / 'artifacts.json').unlink(), 'the run has no artifacts.json'),
            (lambda run: (run / 'verified_report.md').write_text('changed', encoding='utf-8'),
             "the run's verified_report.md does not match its artifacts.json"),
            (lambda run: (run / 'inputs/spinoff-rules.md').unlink(),
             "the run's inputs/spinoff-rules.md does not match its artifacts.json"),
            (lambda run: (run / 'calculated_facts.json').write_text('{}', encoding='utf-8'),
             "the run's calculated_facts.json does not match its artifacts.json"),
        ]
        for change, reason in cases:
            with self.subTest(reason=reason):
                make_run(self.root)
                change(self.run)
                self.fit('ticker,value\nZZZA,10000\n')
                where = self.root / 'runs/portfolio/live' / RUN
                newest = max(int(name.split()[1].split('.')[0]) for name in os.listdir(where) if name.startswith('fit '))
                self.assertIn(f'For your portfolio: Not computed: {reason}\n', self.saved(newest)[2])
        self.assertEqual(self.transport.urls, [])

    def test_row_0_reasons_from_the_run_state_and_the_rating(self):
        for state, lines, reason in (
                ({'status': 'failed'}, ('Rating: Buy',), 'the run is not complete: its desk_run.json says failed'),
                ({'worksheet': None}, ('Rating: Buy',), "the run's desk_run.json names no final report or no worksheet"),
                ({}, ('Rating: Buy', 'Rating: Sell'), "the run's verified report has no single rating line (2 lines qualify)"),
                ({}, ('We rate it a Buy.',), "the run's verified report has no single rating line (0 lines qualify)")):
            with self.subTest(reason=reason):
                make_run(self.root, rating_lines=lines, state=state)
                row, path, passed = self.fit()
                self.assertEqual((row, passed), (0, True))
                self.assertIn(f'For your portfolio: Not computed: {reason}\n', path.read_text(encoding='utf-8'))

    def test_a_run_saved_with_windows_line_endings_reads_the_same(self):
        for name in ('verified_report.md', 'inputs/spinoff-rules.md'):
            (self.run / name).write_bytes((self.run / name).read_bytes().replace(b'\n', b'\r\n'))
        reseal(self.run)
        row, path, passed = self.fit('ticker,value\nZZZZ-B,1000\n', cash='99000')
        self.assertEqual((row, passed), (9, True))
        self.assertIn('verified_report.md, line 5;', path.read_text(encoding='utf-8'))

    def test_rules_the_worksheet_parser_refuses_give_row_0(self):
        (self.run / 'inputs/spinoff-rules.md').write_bytes(RULES.replace('÷ 8 positions', '÷ 0 positions').encode('utf-8'))
        reseal(self.run)
        self.assertIn("For your portfolio: Not computed: the run's inputs/spinoff-rules.md cannot be read\n",
                      self.fit()[1].read_text(encoding='utf-8'))
        self.assertEqual(self.transport.urls, [])

    def test_a_run_without_desk_run_json_has_the_short_footer(self):
        (self.run / 'desk_run.json').unlink()
        text = self.fit()[1].read_text(encoding='utf-8')
        self.assertIn(f'# Portfolio check: {RUN}\n\nRun {RUN}. Holdings as of 2026-12-01.\n', text)
        self.assertIn("AI assistance: Claude Code (this check's code); no model was called for this check. No human source "
                      'verification is claimed.', text)

    def test_refused_folders_and_tables_save_nothing(self):
        (self.root / 'output/ZZZZ').mkdir(parents=True)
        for folder in (self.run / 'inputs', self.root / 'output/ZZZZ', self.root / 'runs/live/missing', self.root):
            with self.subTest(folder=folder), self.assertRaises(fit.Refused) as caught:
                self.fit(folder=folder)
            self.assertEqual(str(caught.exception), 'the run folder must be a direct child of runs/live or runs/practice')
        with self.assertRaises(fit.Refused):
            self.fit('ticker,value\nZZZA,0\n')
        self.assertFalse((self.root / 'runs/portfolio').exists())

    def test_a_file_under_sources_licensed_is_never_opened(self):
        # Made up: a run whose sources.json points its ticker list into sources/licensed/, and whose artifacts.json
        # lists that file, which desk.py never does. The check must refuse it by its folder, before opening it.
        licensed = 'sources/licensed/' + 'a' * 64 + '.json'
        (self.run / licensed).parent.mkdir(parents=True)
        (self.run / licensed).write_text(json.dumps(TICKER_LIST), encoding='utf-8')
        sources = json.loads((self.run / 'sources.json').read_text(encoding='utf-8'))
        sources['responses'][fit.TICKERS_URL]['path'] = licensed
        (self.run / 'sources.json').write_text(json.dumps(sources), encoding='utf-8')
        reseal(self.run)
        opened, real = [], Path.read_bytes

        def read_bytes(path):
            opened.append(path.as_posix())
            return real(path)
        with patch.object(Path, 'read_bytes', read_bytes):
            row, path, passed = self.fit()
        self.assertEqual((row, passed), (0, True))
        self.assertIn(f"For your portfolio: Not computed: the run's {licensed} does not match its artifacts.json\n",
                      path.read_text(encoding='utf-8'))
        self.assertTrue(opened)
        self.assertEqual([name for name in opened if 'licensed' in name], [])

    def test_the_lock_refuses_a_second_check_and_saves_nothing(self):
        (self.root / 'runs/portfolio').mkdir(parents=True)
        (self.root / 'runs/portfolio/.lock').write_text('', encoding='utf-8')
        with self.assertRaises(fit.Busy) as caught:
            self.fit()
        self.assertEqual(str(caught.exception), fit.BUSY)
        self.assertEqual(self.files_under_portfolio(), ['runs/portfolio/.lock'])

    def test_a_lookup_without_a_user_agent_stops_and_releases_the_lock(self):
        with self.assertRaises(fit.MissingUserAgent):
            self.fit('ticker,value\nZZZA,10000\n', agent='')
        self.assertEqual(self.files_under_portfolio(), [])
        self.assertEqual(self.fit('ticker,value\nZZZZ-B,10000\n', agent='')[0], 9)  # the run's own company needs no lookup


class TheCheck(Check):
    def setUp(self):
        super().setUp()
        self.fit('ticker,value,cost_basis\nZZZA,10000,9000\nZZZZ-A,5000,6000\n')
        self.where = self.root / 'runs/portfolio/live' / RUN
        self.json, self.md = self.where / 'fit 1.json', self.where / 'fit 1.md'

    def failed(self):
        with self.assertRaises(fit.CheckFailed) as caught:
            fit.check(self.root, self.json)
        return str(caught.exception)

    def test_a_pass_reads_no_clock_and_fetches_nothing(self):
        class NoClock(datetime):
            @classmethod
            def now(cls, tz=None):
                raise AssertionError('the check read the clock')
        before = list(self.transport.urls)
        with patch.object(fit, 'datetime', NoClock), patch.object(fit, 'Lookups', side_effect=AssertionError('a lookup')):
            self.assertIsNone(fit.check(self.root, self.json))
        self.assertEqual(self.transport.urls, before)

    def test_changing_one_number_fails_the_check(self):
        for path, old, new in ((self.json, '"total": "105000.00"', '"total": "105001.00"'), (self.md, '$13,125', '$13,126')):
            with self.subTest(path=path.name):
                original = path.read_bytes()
                text = original.decode('utf-8')
                self.assertIn(old, text)
                path.write_bytes(text.replace(old, new, 1).encode('utf-8'))
                self.assertIn(path.name, self.failed())
                path.write_bytes(original)
        self.assertIsNone(fit.check(self.root, self.json))

    def test_a_missing_or_changed_file_is_named_by_its_path_and_an_sec_answer_by_its_place(self):
        given = self.where / 'input 1.json'
        original = given.read_bytes()
        given.unlink()
        self.assertEqual(self.failed(), f'runs/portfolio/live/{RUN}/input 1.json is missing or changed')
        given.write_bytes(original)
        facts = self.run / 'facts.json'
        facts.write_bytes(facts.read_bytes() + b' ')
        self.assertEqual(self.failed(), f'runs/live/{RUN}/facts.json is missing or changed')
        facts.write_bytes(facts.read_bytes()[:-1])
        answer = self.root / json.loads(self.json.read_text(encoding='utf-8'))['sec'][0]['path']
        answer.write_bytes(b'{}')
        message = self.failed()
        self.assertEqual(message, 'SEC answer 1 of the result is missing or changed')
        self.assertNotIn(answer.stem, message)

    def test_a_result_that_fails_its_check_after_saving_is_renamed(self):
        with patch.object(fit, 'check', side_effect=fit.CheckFailed('made up')):
            row, path, passed = self.fit()
        self.assertEqual((passed, path.name), (False, 'fit 2 rejected.md'))
        self.assertTrue((self.where / 'fit 2 rejected.json').exists())
        self.assertFalse((self.where / 'fit 2.json').exists())
        self.assertEqual(self.fit()[1].name, 'fit 3.md')


class TheCommand(Check):
    def main(self, *argv):
        output = io.StringIO()
        with redirect_stdout(output), desk_sources.no_fetch(), patch.dict(os.environ, {'SEC_USER_AGENT': AGENT}):
            code = fit.main(list(argv), root=self.root)
        return code, output.getvalue()

    def setUp(self):
        super().setUp()
        self.outside = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()

    def holdings(self, text):
        path = self.outside / f'holdings {len(list(self.outside.iterdir()))}.csv'
        path.write_text(text, encoding='utf-8')
        return str(path)

    def test_a_result_prints_its_row_and_path_only(self):
        self.limits.unlink()  # row 0: no SEC request, so the command's own transport is never used
        code, output = self.main(str(self.run), '--holdings', self.holdings('ticker,value\nZZZA,24680.67\n'),
                                 '--cash', '$9,876', '--as-of', '2026-12-01')
        self.assertEqual((code, output), (0, f'For your portfolio: row 0\nruns/portfolio/live/{RUN}/fit 1.md\n'))
        code, output = self.main('--check', f'runs/portfolio/live/{RUN}/fit 1.json')
        self.assertEqual((code, output), (0, f'check: PASS runs/portfolio/live/{RUN}/fit 1.json\n'))
        path = self.root / f'runs/portfolio/live/{RUN}/fit 1.md'
        path.write_bytes(path.read_bytes() + b'x')
        self.assertEqual(self.main('--check', f'runs/portfolio/live/{RUN}/fit 1.json'),
                         (2, f'check: FAIL runs/portfolio/live/{RUN}/fit 1.json: fit 1.md is missing or differs from the '
                             'result recomputed from the saved files\n'))
        self.assertTrue(path.exists())  # a check run by hand renames nothing

    def test_refusals_usage_and_errors_print_no_holding_amount_or_url(self):
        secret = ('ZZZA', '24680', '9,876', 'data.sec.gov', AGENT)
        cases = [
            (('--holdings',), 1, fit.USAGE + '\n'),
            ((str(self.run), '--holdings', 'x', '--cash', '1', '--as-of', '2026-12-01', '--color', 'ZZZA'), 1, fit.USAGE + '\n'),
            ((str(self.run), '--holdings', self.holdings('ticker,value\nZZZA,-24680\n'), '--cash', '$9,876', '--as-of', '2026-12-01'),
             1, 'refused: row 1, column value: a value must be dollars above $0\n'),
            ((str(self.run), '--holdings', str(self.root / 'ZZZA 24680.csv'), '--cash', '$9,876', '--as-of', '2026-12-01'),
             1, 'refused: a holdings file inside this repository must be git-ignored and not tracked\n'),
            ((str(self.run), '--holdings', str(self.outside / 'missing ZZZA 24680.csv'), '--cash', '$9,876', '--as-of',
              '2026-12-01'), 3, 'error: FileNotFoundError\n'),
            ((str(self.run / 'inputs'), '--holdings', self.holdings('ticker,value\nZZZA,24680\n'), '--cash', '$9,876',
              '--as-of', '2026-12-01'), 1, 'refused: the run folder must be a direct child of runs/live or runs/practice\n'),
            (('--check', f'runs/portfolio/live/{RUN}/fit 9.json'), 2,
             f'check: FAIL runs/portfolio/live/{RUN}/fit 9.json: fit 9.json cannot be read\n'),
        ]
        for argv, code, printed in cases:
            with self.subTest(argv=argv[:2]):
                self.assertEqual(self.main(*argv), (code, printed))
                for text in secret:
                    self.assertNotIn(text, printed)
        self.assertFalse((self.root / 'runs/portfolio').exists())

    def test_a_failed_check_names_a_file_never_a_holding(self):
        self.fit('ticker,value\nZZZA,24680\n', cash='9876')
        where = f'runs/portfolio/live/{RUN}'
        answer = self.root / json.loads((self.root / where / 'fit 1.json').read_text(encoding='utf-8'))['sec'][0]['path']
        answer.write_bytes(b'{}')
        code, output = self.main('--check', f'{where}/fit 1.json')
        self.assertEqual((code, output),
                         (2, f'check: FAIL {where}/fit 1.json: SEC answer 1 of the result is missing or changed\n'))
        for text in ('ZZZA', '24680', '24,680', '9876', '9,876', 'data.sec.gov', answer.stem):
            self.assertNotIn(text, output)

    def test_a_limits_file_is_the_teams_or_a_private_one(self):
        argv = (str(self.run), '--holdings', self.holdings('ticker,value\nZZZZ-B,1000\n'), '--cash', '99000',
                '--as-of', '2026-12-01')
        mine = self.root / 'my limits.md'
        mine.write_text(LIMITS, encoding='utf-8')
        self.assertEqual(self.main(*argv, '--limits', str(mine)),
                         (1, 'refused: a limits file inside this repository must be git-ignored and not tracked\n'))
        self.assertEqual(self.main(*argv, '--limits', str(self.limits))[1].splitlines()[0], 'For your portfolio: row 9')
        outside = self.outside / 'limits.md'
        outside.write_text(LIMITS, encoding='utf-8')
        self.assertEqual(self.main(*argv, '--limits', str(outside)),
                         (0, f'For your portfolio: row 9\nruns/portfolio/live/{RUN}/fit 2.md\n'))

    def test_a_busy_lock_exits_3(self):
        (self.root / 'runs/portfolio').mkdir(parents=True)
        (self.root / 'runs/portfolio/.lock').write_text('', encoding='utf-8')
        self.assertEqual(self.main(str(self.run), '--holdings', self.holdings('ticker,value\nZZZA,1\n'), '--cash', '1',
                                   '--as-of', '2026-12-01'), (3, fit.BUSY + '\n'))


class HoldingsFiles(unittest.TestCase):
    def test_a_file_inside_the_repository_must_be_ignored_and_not_tracked(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        outside = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve() / 'holdings.csv'
        outside.write_text('ticker,value\n', encoding='utf-8')
        self.assertTrue(fit.private_file(root, outside))
        (root / 'loose.csv').write_text('ticker,value\n', encoding='utf-8')
        self.assertFalse(fit.private_file(root, root / 'loose.csv'))  # no git: refused
        subprocess.run(['git', 'init', '--quiet'], cwd=root, check=True, capture_output=True)
        (root / '.gitignore').write_text('/private/\n', encoding='utf-8')
        for name in ('private/holdings.csv', 'private/tracked.csv', 'visible.csv'):
            (root / name).parent.mkdir(parents=True, exist_ok=True)
            (root / name).write_text('ticker,value\n', encoding='utf-8')
        subprocess.run(['git', 'add', '-f', 'private/tracked.csv'], cwd=root, check=True, capture_output=True)
        self.assertTrue(fit.private_file(root, root / 'private/holdings.csv'))
        self.assertFalse(fit.private_file(root, root / 'private/tracked.csv'))
        self.assertFalse(fit.private_file(root, root / 'visible.csv'))
        self.assertTrue(fit.private_file(root, outside))


if __name__ == '__main__':
    unittest.main()
