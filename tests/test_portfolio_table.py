"""portfolio_fit.py's action table: each row, the reasons, the lines that belong to no row, the rounding and the
one-year mark.

Every ticker, CIK, SIC code, amount and limit here is made up. The run's company is ZZZZ-A, whose CIK it shares
with ZZZZ-B; ZZZF is a fund; ZZZQ is in no ticker list. With $100,000 in all and 8 positions, a full position is
$12,500, the made-up limit of 20% is $20,000, and the target is $12,500.
"""
from datetime import date
from decimal import Decimal
import json
import unittest

import portfolio_fit as fit

TICKERS = {'ZZZZ-A': '0000999999', 'ZZZZ-B': '0000999999', 'ZZZA': '0000999991', 'ZZZB': '0000999992',
           'ZZZC': '0000999994', 'ZZZD': '0000999995', 'ZZZE': '0000999996', 'ZZZF': '0000999993'}
SIC = {'0000999991': '5812', '0000999992': '7372', '0000999994': '5813', '0000999995': '2834', '0000999996': '',
       '0000999993': '6726'}
# Made up for tests, chosen only to exercise each rule: these are not the team's limits.
LIMITS = {'level': 2, 'shared': False, 'limit': Decimal('0.2'), 'aside_kind': 'dollars', 'aside': Decimal(0),
          'cap': None, 'not_classified_count': False, 'fund_types': ['fund'], 'fund_codes': ['67'],
          'exclude_tickers': [], 'exclude_codes': [], 'debt_limit': None, 'cash_floor': None, 'short_term': False,
          'anniversary_is_short': None, 'leap_day': None}
# The desk's own numbers behind the two risk flags, as a run saves them; None is a number the run did not save.
NO_RISK = {'debt': None, 'equity': None, 'ratio': None, 'cash_flow': None, 'net_income': None, 'period': None,
           'cash_period': None}


def sheet(buyable=True, size='125000.0'):
    tested = buyable is not None
    return {'conviction': 'low', 'conviction_reason': 'made up', 'view': 'not computed', 'price_vs_low': 'not computed',
            'purchase_size': size if tested else None, 'buyable': buyable,
            'reason': 'not known' if tested else 'Reader closes and volumes are not available'}


def decided(text, cash='0', rating='Buy', sic='5814', limits=None, worksheet=None, failed=(), risk=None):
    """decide() for the made-up company ZZZZ-A (CIK 0000999999), on a made-up table as of 2026-12-01."""
    limits = {**LIMITS, **(limits or {})}
    info = {'ticker': 'ZZZZ-A', 'cik': '0000999999', 'rating': rating, 'rating_line': 3, 'positions_count': 8,
            'purchase_size': Decimal('125000'), 'tickers': TICKERS, 'sic': sic, 'entity': 'operating',
            'worksheet': worksheet or sheet(), 'risk': {**NO_RISK, **(risk or {})}}
    table = fit.read_table(text, cash, '2026-12-01', date(2026, 12, 8))
    holdings = fit.group(table['rows'], TICKERS)

    def lookup(cik):
        if cik in failed:
            return None
        return json.dumps({'sic': SIC[cik], 'entityType': 'fund' if cik == '0000999993' else 'operating'}).encode()
    fit.classify(holdings, info, limits, lookup)
    return fit.decide(table, info, limits, holdings)


class EachRow(unittest.TestCase):
    def assertRow(self, result, row, action, reasons, change):
        self.assertEqual((result['row'], result['action']), (row, action))
        self.assertEqual(result['reasons'], reasons)
        self.assertEqual(result['changes'][0], change)

    def test_row_1_not_held_and_excluded(self):
        self.assertRow(decided('ticker,value\nZZZB,50000\n', '50000', limits={'exclude_tickers': ['ZZZZ-B']}), 1,
                       'Not for this account', ['not held, and your limits exclude ZZZZ-B (row 1)'],
                       'This changes if your limits no longer exclude ZZZZ-B.')
        result = decided('ticker,value\nZZZB,50000\n', '50000', rating='Hold', limits={'exclude_codes': ['58', '7']})
        self.assertEqual(result['reasons'], ['not held, and your limits exclude SIC 58 (row 1)'])

    def test_row_2_sells_the_unlocked_rows(self):
        result = decided('ticker,value,cost_basis,locked\nZZZZ-A,8000,5000,\nZZZZ-B,2000,2500,yes\nZZZB,40000,,\n', '50000', 'Sell')
        self.assertRow(result, 2, 'Sell the unlocked rows: $8,000, their value.',
                       ['held at 10.0% of the total, with rows you can sell; the desk rates the stock Sell (row 2)'],
                       'This changes if a later run of the desk no longer rates the stock Sell.')
        self.assertEqual(result['details'], ['The rows you marked as ones you cannot sell stay: $2,000.',
                                             'ZZZZ-A, your row 1: $8,000; cost basis $5,000; gain $3,000'])
        both = decided('ticker,value\nZZZZ-A,8000\n', '92000', 'Sell', limits={'exclude_tickers': ['ZZZZ-A']})
        self.assertEqual(both['reasons'], ['held at 8.0% of the total, with rows you can sell; the desk rates the stock '
                                           'Sell, and your limits exclude ZZZZ-A (row 2)'])
        self.assertEqual(both['changes'][0], 'This changes if a later run of the desk no longer rates the stock Sell and '
                                             'your limits no longer exclude ZZZZ-A.')

    def test_row_3_keeps_a_position_marked_as_one_you_cannot_sell(self):
        self.assertRow(decided('ticker,value,locked\nZZZZ-A,8000,yes\n', '92000', 'Hold', limits={'exclude_codes': ['5']}),
                       3, 'Hold: you marked it as one you cannot sell',
                       ['held at 8.0% of the total, and you marked every row as one you cannot sell; your limits '
                        'exclude SIC 5 (row 3)'], 'This changes if your limits no longer exclude SIC 5.')

    def test_row_4_no_action(self):
        for rating in ('Sell', 'Hold'):
            self.assertRow(decided('ticker,value\nZZZB,10000\n', '90000', rating), 4, 'No action',
                           [f'not held, and the desk rates the stock {rating} (row 4)'],
                           'This changes if a later run of the desk rates the stock Buy.')

    def test_row_5_trims_to_the_limit(self):
        self.assertRow(decided('ticker,value\nZZZZ-A,30000\n', '70000'), 5,
                       'Trim to the limit: sell about $10,000 from the unlocked rows.',
                       ['held at 30.0% of the total, above your limit of 20.0% (row 5)'],
                       'This changes if the position is at or below your limit of 20.0% of the total, or if a later run '
                       'rates the stock Sell.')
        short = decided('ticker,value,locked\nZZZZ-A,25000,yes\nZZZZ-B,5000,\n', '70000', 'Hold')
        self.assertRow(short, 5, 'Trim to the limit: sell about $5,000 from the unlocked rows.',
                       ['held at 30.0% of the total, above your limit of 20.0% (row 5)'],
                       'This changes if your limit changes, or if a later run rates the stock Sell.')
        self.assertEqual(short['details'], ['They cannot reach the limit: after that sale the position stays at 25.0% of '
                                            'the total, above your limit of 20.0%.',
                                            'ZZZZ-B, your row 2: $5,000; cost basis not given'])

    def test_row_6_holds(self):
        self.assertRow(decided('ticker,value\nZZZZ-A,10000\n', '90000', 'Hold'), 6, 'Hold',
                       ['held at 10.0% of the total, and the desk rates the stock Hold (row 6)'],
                       'This changes if a later run rates the stock Buy or Sell. It also changes if the position grows '
                       'above your limit of 20.0% of the total.')
        locked = decided('ticker,value,locked\nZZZZ-A,30000,yes\n', '70000', 'Hold')
        self.assertEqual((locked['row'], locked['changes'][0]), (6, 'This changes if a later run rates the stock Buy or Sell.'))
        self.assertEqual(locked['lines'], ['above your limit; not trimmed because you marked it as one you cannot sell'])

    def test_row_7_already_at_the_target(self):
        self.assertRow(decided('ticker,value\nZZZZ-A,15000\n', '85000'), 7, 'Hold: already at your target',
                       ['held at $15,000, at or above your target of $12,500 (row 7)'],
                       'This changes if the position falls below your target of $12,500, or if a later run rates the '
                       'stock Sell.')

    def test_row_8_not_buyable_at_your_size(self):
        result = decided('ticker,value\nZZZB,10000\n', '90000', worksheet=sheet(False, '10000.0'))
        self.assertRow(result, 8, "Not buyable at your size: the worksheet's liquidity test said no at $10,000",
                       ["the worksheet's liquidity test said no at $10,000, and your buy amount, $12,500, is $10,000 or "
                        'more (row 8)'], 'This changes if a later run\'s worksheet says yes to "Can you buy it" at $10,000.')
        self.assertEqual(result['worksheet'][1], 'Can you buy it: no, tested at $10,000; not buyable at your size (your '
                                                 'buy amount, $12,500).')
        larger = decided('ticker,value\nZZZB,10000\n', '90000', worksheet=sheet(False, '20000.0'))
        self.assertEqual((larger['row'], larger['worksheet'][1]),
                         (13, 'Can you buy it: no, tested at $20,000; not tested at your size (your buy amount, $12,500).'))

    def test_row_9_adds_or_holds(self):
        self.assertRow(decided('ticker,value\nZZZZ-A,5000\n', '95000'), 9,
                       "Add about $7,500: the smaller of (the target − the position's value) and the free cash.",
                       ['held at $5,000, below your target of $12,500 (row 9)'],
                       'This changes when the position reaches your target of $12,500, or if a later run rates the '
                       'stock Hold or Sell.')
        no_cash = decided('ticker,value\nZZZZ-A,5000\nZZZB,94950\n', '50')
        self.assertEqual((no_cash['row'], no_cash['action'], no_cash['changes'][0]),
                         (9, 'Hold', 'This changes when you have free cash to add.'))
        close = decided('ticker,value\nZZZZ-A,12450\n', '87550')
        self.assertEqual((close['row'], close['action']), (9, 'Hold'))
        self.assertTrue(close['changes'][0].startswith('This changes when the position reaches your target'))

    def test_row_10_shared_industries(self):
        self.assertRow(decided('ticker,value\nZZZA,10000\n', '90000'), 10,
                       'Buy only by replacing ZZZA (SIC 58): every position in that industry.',
                       ['not held; ZZZA shares its industry, SIC 58, and your limits do not allow shared industries (row 10)'],
                       'This changes if your limits allow shared industries, or when you no longer hold a position in SIC 58.')
        locked = decided('ticker,value,locked\nZZZA,10000,yes\nZZZC,5000,\n', '85000')
        self.assertRow(locked, 10, 'Not for this account while you hold ZZZA, which has rows you marked as ones you cannot sell',
                       ['not held; ZZZA and ZZZC share its industry, SIC 58, and your limits do not allow shared '
                        'industries (row 10)'], 'This changes if your limits allow shared industries.')
        self.assertEqual(decided('ticker,value\nZZZA,10000\n', '90000', limits={'shared': True})['row'], 13)
        self.assertEqual(decided('ticker,value\nZZZA,10000\n', '90000', limits={'level': 4})['row'], 13)
        self.assertEqual(decided('ticker,value\nZZZF,10000\n', '90000', sic='6726')['row'], 13)

    def test_row_11_the_positions_cap(self):
        self.assertRow(decided('ticker,value\nZZZB,10000\nZZZD,10000\n', '80000', limits={'cap': 2}), 11,
                       'Buy only by selling a position first.',
                       ['not held; you hold 2 positions, and your positions cap is 2 (row 11)'],
                       'This changes when you hold fewer than 2 positions, or if your positions cap changes.')
        locked = decided('ticker,value,locked\nZZZB,10000,yes\nZZZD,10000,yes\n', '80000', limits={'cap': 2})
        self.assertEqual((locked['action'], locked['changes'][0]),
                         ('Not for this account: no position can be sold in full', 'This changes if your positions cap changes.'))
        self.assertEqual(decided('ticker,value\nZZZB,10000\nZZZQ,10000\n', '80000', limits={'cap': 2})['row'], 13)
        counted = decided('ticker,value\nZZZB,10000\nZZZQ,10000\n', '80000', limits={'cap': 2, 'not_classified_count': True})
        self.assertEqual(counted['reasons'], ['not held; you hold 2 positions, and your positions cap is 2 (row 11)'])

    def test_row_12_free_cash_below_the_target(self):
        self.assertRow(decided('ticker,value\nZZZB,95000\n', '5000'), 12, 'Buy about $5,000, the free cash.',
                       ['not held; your free cash, $5,000, is below your target, $12,500 (row 12)'],
                       'This changes when your free cash reaches your target of $12,500.')
        self.assertEqual(decided('ticker,value\nZZZB,99950\n', '50')['action'], 'Buy only by selling or trimming another position.')
        self.assertEqual(decided('ticker,value,locked\nZZZB,99950,yes\n', '50')['action'], 'No free cash, and no position you can sell')
        aside = decided('ticker,value\nZZZB,99500\n', '500', limits={'aside': Decimal(1000)})
        self.assertEqual((aside['row'], aside['lines']), (12, ['your cash is $500 below what you keep aside']))

    def test_row_13_buys_the_target(self):
        self.assertRow(decided('ticker,value\nZZZB,50000\n', '50000'), 13, 'Buy about $12,500, the target',
                       ['not held, and the desk rates the stock Buy (row 13)'],
                       'This changes if a later run rates the stock Hold or Sell, or if your free cash falls below your '
                       'target of $12,500.')


class ReasonsAndLines(unittest.TestCase):
    def test_the_conditions_of_rows_5_8_10_11_and_12_that_also_hold(self):
        self.assertEqual(decided('ticker,value\nZZZZ-A,30000\n', '70000', 'Sell')['reasons'],
                         ['held at 30.0% of the total, with rows you can sell; the desk rates the stock Sell (row 2)',
                          'held at 30.0% of the total, above your limit of 20.0% (row 5)'])
        self.assertEqual(decided('ticker,value\nZZZA,95000\n', '5000', limits={'cap': 1})['reasons'],
                         ['not held; ZZZA shares its industry, SIC 58, and your limits do not allow shared industries (row 10)',
                          'not held; you hold 1 position, and your positions cap is 1 (row 11)',
                          'not held; your free cash, $5,000, is below your target, $12,500 (row 12)'])
        self.assertEqual(decided('ticker,value\nZZZB,95000\n', '5000', limits={'exclude_tickers': ['ZZZZ-A']},
                                 worksheet=sheet(False, '1000.0'))['reasons'],
                         ['not held, and your limits exclude ZZZZ-A (row 1)',
                          "the worksheet's liquidity test said no at $1,000, and your buy amount, $5,000, is $1,000 or more (row 8)",
                          'not held; your free cash, $5,000, is below your target, $12,500 (row 12)'])

    def test_the_lines_that_belong_to_no_row_in_their_order(self):
        result = decided('ticker,value\nZZZB,99500\n', '500', sic=None,
                         limits={'exclude_codes': ['58'], 'aside': Decimal(1000), 'limit': Decimal('0.1')})
        self.assertEqual(result['lines'], [
            "your industry exclusions were not checked: the company's SEC submissions give no SIC code",
            "row 10 could not check the company's industry",
            'your cash is $500 below what you keep aside',
            'your limit of 10.0% of the total ($10,000) is below one full position ($12,500); a member of the desk can '
            'decide whether to change it'])
        self.assertEqual(result['row'], 12)
        failed = decided('ticker,value\nZZZB,10000\nZZZD,5000\n', '85000', failed=('0000999992',))
        self.assertEqual(failed['lines'], ["row 10 could not check ZZZB's industry"])
        self.assertEqual(decided('ticker,value\nZZZB,10000\n', '90000', failed=('0000999992',), limits={'shared': True})['lines'], [])
        self.assertEqual(decided('ticker,value\nZZZB,10000\n', '90000', 'Hold', failed=('0000999992',))['lines'], [])

    def test_other_positions_above_the_limit_are_information_only(self):
        result = decided('ticker,value\nZZZZ-A,10000\nZZZB,30000\n', '60000', 'Hold')
        self.assertEqual(result['changes'][1:], ['ZZZB is 30.0% of the total, above your limit of 20.0%; the desk has no '
                                                 'rating for it, so this is information only.'])

    def test_gains_losses_and_the_short_term_flag(self):
        flag = {'short_term': True, 'anniversary_is_short': True, 'leap_day': 'February 28'}
        result = decided('ticker,value,cost_basis,bought\nZZZZ-A,10000,4000,2026-06-01\nZZZZ-A,8000,5000,\n'
                         'ZZZZ-B,5000,6000,2026-01-01\nZZZZ-B,2000,2000,2025-01-01\nZZZZ-A,1000,500,2024-06-01\n',
                         '74000', limits=flag)
        self.assertEqual(result['action'], 'Trim to the limit: sell about $6,000 from the unlocked rows.')
        self.assertEqual(result['details'], [
            'ZZZZ-A, your row 1: $10,000; cost basis $4,000; gain $6,000; held one year or less as of 2026-12-01',
            'ZZZZ-A, your row 2: $8,000; cost basis $5,000; gain $3,000; held one year or less: not known (no bought date)',
            'ZZZZ-B, your row 3: $5,000; cost basis $6,000; loss $1,000',
            'ZZZZ-B, your row 4: $2,000; cost basis $2,000; no gain or loss',
            'ZZZZ-A, your row 5: $1,000; cost basis $500; gain $500'])
        unflagged = decided('ticker,value,cost_basis,bought\nZZZZ-A,30000,10000,2026-06-01\n', '70000')
        self.assertEqual(unflagged['details'], ['ZZZZ-A, your row 1: $30,000; cost basis $10,000; gain $20,000'])

    def test_each_anniversary_and_leap_day_form(self):
        on, short, long = date(2026, 3, 10), {'anniversary_is_short': True}, {'anniversary_is_short': False}
        self.assertTrue(fit.one_year_or_less(date(2025, 3, 10), on, short))
        self.assertFalse(fit.one_year_or_less(date(2025, 3, 10), on, long))
        self.assertTrue(fit.one_year_or_less(date(2025, 3, 11), on, long))
        self.assertFalse(fit.one_year_or_less(date(2025, 3, 9), on, short))
        leap = date(2024, 2, 29)
        for anniversary_is_short, leap_day, as_of, expected in (
                (True, 'February 28', date(2025, 2, 28), True), (True, 'February 28', date(2025, 3, 1), False),
                (False, 'February 28', date(2025, 2, 28), False), (True, 'March 1', date(2025, 3, 1), True),
                (False, 'March 1', date(2025, 3, 1), False), (False, 'March 1', date(2025, 2, 28), True)):
            with self.subTest(anniversary_is_short=anniversary_is_short, leap_day=leap_day, as_of=as_of):
                self.assertEqual(fit.one_year_or_less(leap, as_of, {'anniversary_is_short': anniversary_is_short,
                                                                    'leap_day': leap_day}), expected)


class NumbersAndRounding(unittest.TestCase):
    def test_amounts_weights_and_about(self):
        self.assertEqual((fit.dollars(Decimal('1234.50')), fit.dollars(Decimal('1234.49')), fit.dollars(Decimal('0.4'))),
                         ('$1,235', '$1,234', '$0'))
        self.assertEqual((fit.about(Decimal('7599.99')), fit.about(Decimal('7501'), up=True),
                          fit.about(Decimal('7501'), up=True, cap=Decimal('7550.75')), fit.about(Decimal('99.99'))),
                         (Decimal(7500), Decimal(7600), Decimal(7550), Decimal(0)))
        self.assertEqual((fit.percent(Decimal('0.1225')), fit.percent(Decimal('0.20004'), Decimal('0.2')),
                          fit.percent(Decimal('0.2004'), Decimal('0.2')), fit.percent(Decimal('0.2'), Decimal('0.2'))),
                         ('12.3', '20.00', '20.04', '20.0'))

    def test_a_trim_rounds_up_but_never_above_the_unlocked_rows(self):
        result = decided('ticker,value,locked\nZZZZ-A,20000,yes\nZZZZ-B,50.40,\n', '79949.60')
        self.assertEqual((result['row'], result['action'], result['details'][:1]),
                         (5, 'Trim to the limit: sell about $50 from the unlocked rows.',
                          ['ZZZZ-B, your row 2: $50; cost basis not given']))

    def test_the_numbers_behind_it_and_the_worksheet(self):
        result = decided('ticker,value\nZZZB,50000\nZZZD,40000\nZZZQ,1000\nZZZF,500\nZZZE,500\n', '8000',
                         limits={'aside': Decimal(500)})
        self.assertEqual(result['numbers'], [
            'Total: $100,000: your holdings, $92,000, and your cash, $8,000.',
            'Cash kept aside: $500. Free cash: $7,500.',
            "Positions count, from the run's spinoff-rules.md: 8. Positions cap: none. Positions you hold: 2.",
            'A full position: $12,500. Your target: $12,500.',
            "The company's industry: SIC 58, the first 2 digits of SIC 5814. Positions that share it: none.",
            'Effective number of positions: 2.0.',
            'Largest position: ZZZB ($50,000, 50.0% of the total). Your limit: 20.0% of the total ($20,000).',
            'Not classified: ZZZQ, ZZZF and ZZZE. Check the spelling; a share class is written with a dash, as in ZZZZ-A.'])
        self.assertEqual(result['changes'][1:], [
            'ZZZB is 50.0% of the total, above your limit of 20.0%; the desk has no rating for it, so this is information only.',
            'ZZZD is 40.0% of the total, above your limit of 20.0%; the desk has no rating for it, so this is information only.'])
        self.assertEqual(result['worksheet'], [
            'View: not computed. The low case is not computed. Conviction: low (made up). These never change the action.',
            'Can you buy it: yes, tested at $125,000; buyable at your size (your buy amount, $7,500).'])
        untested = decided('ticker,value\nZZZB,10000\n', '90000', 'Hold', worksheet=sheet(None))
        self.assertEqual(untested['worksheet'][1], "Can you buy it: not tested (Reader closes and volumes are not "
                                                   "available). The rules' purchase size: $125,000.")
        hold = decided('ticker,value\nZZZB,10000\n', '90000', 'Hold')
        self.assertEqual(hold['worksheet'][1], 'Can you buy it: yes, tested at $125,000; buyable at your size (your '
                                               'target, $12,500).')

    def test_no_positions_and_a_tie(self):
        cash_only = decided('', '1000', 'Hold')
        self.assertIn('Effective number of positions: not computed: no positions.', cash_only['numbers'])
        self.assertIn('Largest position: none. Your limit: 20.0% of the total ($200).', cash_only['numbers'])
        tie = decided('ticker,value\nZZZB,1000\nZZZD,1000\n', '0', 'Hold')
        self.assertIn('Largest position: ZZZB and ZZZD ($1,000, 50.0% of the total). Your limit: 20.0% of the total ($400).',
                      tie['numbers'])


# Made up for tests, chosen only to exercise each rule: these are not the team's limits, and no run saved these numbers.
RISK_LIMITS = {'debt_limit': Decimal('1.5'), 'cash_floor': Decimal('0.7')}
AT_THE_LIMITS = {'debt': Decimal(30000000), 'equity': Decimal(20000000), 'ratio': Decimal('1.5'),
                 'cash_flow': Decimal(7000000), 'net_income': Decimal(10000000), 'period': '2026-06-30',
                 'cash_period': '2026-06-30'}
CLOSING = ('A raised flag changes the action only when the desk rates the stock Buy: the check then holds instead of '
           "buying (rows 4 and 6). The desk's rating stays as it is.")


class TheRiskFlags(unittest.TestCase):
    """The desk's own leverage and cash numbers against the limits file. A raised flag stops a buy: rows 4 and 6 then
    apply to a stock the desk rates Buy, as they do to one it rates Hold."""

    def assertRow(self, result, row, action, reasons, change):
        self.assertEqual((result['row'], result['action']), (row, action))
        self.assertEqual(result['reasons'], reasons)
        self.assertEqual(result['changes'][0], change)

    def test_a_number_at_a_limit_raises_no_flag(self):
        result = decided('ticker,value\nZZZB,10000\n', '90000', limits=RISK_LIMITS, risk=AT_THE_LIMITS)
        self.assertEqual((result['row'], result['action']), (13, 'Buy about $12,500, the target'))
        self.assertEqual(result['risks'], [
            "Debt to equity: the desk's long-term debt with its current portion is $30,000,000 and its stockholders' "
            'equity $20,000,000, a ratio of 1.50. Your limit: 1.5 times equity, $30,000,000. Not raised.',
            "Free cash flow: the desk's free cash flow is $7,000,000 and net income $10,000,000, for the period ended "
            '2026-06-30. Your floor: 70.0% of net income, $7,000,000. Not raised.',
            CLOSING])

    def test_a_raised_flag_stops_a_buy_not_held(self):
        risk = {**AT_THE_LIMITS, 'debt': Decimal(30000001), 'ratio': Decimal('1.50000005')}
        result = decided('ticker,value\nZZZB,10000\n', '90000', limits=RISK_LIMITS, risk=risk)
        self.assertRow(result, 4, 'No action: a risk flag is raised',
                       ['not held; the desk rates the stock Buy, but a risk flag is raised: debt to equity (row 4)'],
                       'This changes if a later run of the desk rates the stock Buy with no risk flag raised: debt at or '
                       'below 1.5 times equity.')
        self.assertEqual(result['risks'][0], "Debt to equity: the desk's long-term debt with its current portion is "
                         "$30,000,001 and its stockholders' equity $20,000,000, a ratio of 1.50. Your limit: 1.5 times "
                         'equity, $30,000,000. Raised: the debt is above it.')

    def test_a_raised_flag_stops_an_add_when_held(self):
        risk = {**AT_THE_LIMITS, 'debt': Decimal(30000001), 'cash_flow': Decimal(6999999)}
        result = decided('ticker,value\nZZZZ-A,5000\n', '95000', limits=RISK_LIMITS, risk=risk)
        self.assertRow(result, 6, 'Hold: a risk flag is raised',
                       ['held at 5.0% of the total; the desk rates the stock Buy, but a risk flag is raised: debt to '
                        'equity and free cash flow (row 6)'],
                       'This changes if a later run rates the stock Buy with no risk flag raised (debt at or below 1.5 '
                       'times equity and free cash flow at or above 70.0% of net income), or rates it Sell. It also '
                       'changes if the position grows above your limit of 20.0% of the total.')
        self.assertTrue(result['risks'][1].endswith('Your floor: 70.0% of net income, $7,000,000. Raised: free cash '
                                                    'flow is below it.'))

    def test_a_flag_never_sells_trims_more_or_changes_a_hold(self):
        risk = {**AT_THE_LIMITS, 'debt': Decimal(30000001)}
        trim = decided('ticker,value\nZZZZ-A,30000\n', '70000', limits=RISK_LIMITS, risk=risk)
        self.assertEqual((trim['row'], trim['action']), (5, 'Trim to the limit: sell about $10,000 from the unlocked rows.'))
        held = decided('ticker,value\nZZZZ-A,10000\n', '90000', 'Hold', limits=RISK_LIMITS, risk=risk)
        self.assertRow(held, 6, 'Hold', ['held at 10.0% of the total, and the desk rates the stock Hold (row 6)'],
                       'This changes if a later run rates the stock Buy or Sell. It also changes if the position grows '
                       'above your limit of 20.0% of the total.')
        self.assertTrue(held['risks'][0].endswith('Raised: the debt is above it.'))
        not_held = decided('ticker,value\nZZZB,10000\n', '90000', 'Sell', limits=RISK_LIMITS, risk=risk)
        self.assertEqual((not_held['row'], not_held['action']), (4, 'No action'))
        excluded = decided('ticker,value\nZZZB,10000\n', '90000', limits={**RISK_LIMITS, 'exclude_codes': ['58']}, risk=risk)
        self.assertEqual((excluded['row'], excluded['action']), (1, 'Not for this account'))

    def test_a_deficit_and_a_loss_need_no_rule_of_their_own(self):
        deficit = {**AT_THE_LIMITS, 'debt': Decimal(5000000), 'equity': Decimal(-2000000), 'ratio': Decimal('-2.5')}
        self.assertEqual(decided('', '100000', limits=RISK_LIMITS, risk=deficit)['risks'][0],
                         "Debt to equity: the desk's long-term debt with its current portion is $5,000,000 and its "
                         "stockholders' equity -$2,000,000, a deficit. Your limit: 1.5 times equity, -$3,000,000. "
                         'Raised: the debt is above it.')
        no_debt = decided('', '100000', limits=RISK_LIMITS, risk={**deficit, 'debt': Decimal(0), 'ratio': Decimal(0)})
        self.assertTrue(no_debt['risks'][0].endswith('Raised: the debt is above it.'))
        loss = {**AT_THE_LIMITS, 'cash_flow': Decimal(-9000000), 'net_income': Decimal(-10000000)}
        self.assertEqual(decided('', '100000', limits=RISK_LIMITS, risk=loss)['risks'][1],
                         "Free cash flow: the desk's free cash flow is -$9,000,000 and net income -$10,000,000, a loss, "
                         'for the period ended 2026-06-30. Your floor: 70.0% of net income, -$7,000,000. Raised: free '
                         'cash flow is below it.')
        cash_despite_a_loss = decided('', '100000', limits=RISK_LIMITS, risk={**loss, 'cash_flow': Decimal(1000000)})
        self.assertTrue(cash_despite_a_loss['risks'][1].endswith('Not raised.'))

    def test_a_number_the_run_did_not_save_is_not_evaluated_and_stops_nothing(self):
        cases = (
            (NO_RISK, ['Debt to equity: not evaluated: the run saved no long-term debt with its current portion.',
                       'Free cash flow: not evaluated: the run saved no free cash flow.']),
            ({**AT_THE_LIMITS, 'equity': None, 'net_income': None},
             ["Debt to equity: not evaluated: the run saved no stockholders' equity.",
              'Free cash flow: not evaluated: the run saved no net income.']),
            ({**AT_THE_LIMITS, 'debt': Decimal(30000001), 'equity': None, 'cash_period': '2025-06-30'},
             ["Debt to equity: not evaluated: the run saved no stockholders' equity.",
              "Free cash flow: not evaluated: the run's net income and free cash flow are not for one period."]),
            ({**AT_THE_LIMITS, 'equity': None, 'period': None, 'cash_period': None},
             ["Debt to equity: not evaluated: the run saved no stockholders' equity.",
              "Free cash flow: not evaluated: the run's net income and free cash flow are not for one period."]),
        )
        for risk, lines in cases:
            with self.subTest(lines=lines):
                result = decided('ticker,value\nZZZB,10000\n', '90000', limits=RISK_LIMITS, risk=risk)
                self.assertEqual((result['row'], result['risks']), (13, lines + [CLOSING]))

    def test_a_limit_of_none_is_not_used(self):
        result = decided('ticker,value\nZZZB,10000\n', '90000', risk={**AT_THE_LIMITS, 'debt': Decimal(10 ** 12)})
        self.assertEqual((result['row'], result['risks']), (13, [
            'Debt to equity: not used: your limits file says none.',
            'Free cash flow: not used: your limits file says none.', CLOSING]))


if __name__ == '__main__':
    unittest.main()
