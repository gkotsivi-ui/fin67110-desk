"""portfolio_fit.py's readers: the client's table, the limits file, the rating line and the worksheet's results.

Every ticker, CIK, amount, date and limit here is made up. ZZZZ-A and ZZZZ-B share the CIK 0000999999, ZZZF is a
fund, and the other ZZZ tickers belong to no one.
"""
from datetime import date
from decimal import Decimal
import unittest

import portfolio_fit as fit

TODAY = date(2026, 12, 8)
TICKERS = {'ZZZZ-A': '0000999999', 'ZZZZ-B': '0000999999', 'ZZZA': '0000999991', 'ZZZB': '0000999992',
           'ZZZF': '0000999993'}
# Made up for tests, chosen only to exercise each rule: these are not the team's limits. The guidance line holds a
# field's label inside it, and must never be read as a value.
LIMITS = '''# Limits made up for a test

Guidance: write each value in a form the README lists, for example Industry level: 4 digits.
Industry level: 2 digits
Source: made up for a test
Shared industries: no
Source: made up for a test
Limit per position: 20%
Source: made up for a test
Cash kept aside: $1,000
Source: made up for a test
Positions cap: none
Source: made up for a test
Not-classified holdings count as positions: no
Source: made up for a test
Fund rule: entity types Fund, other; SIC codes 67, 6798
Source: made up for a test
Exclusions: tickers zzzz.b; SIC codes 58
Source: made up for a test
Debt to equity limit: 1.5
Source: made up for a test
Free cash flow floor: 80% of net income
Source: made up for a test
Short-term flag: no
Source: made up for a test
'''


def table(text, cash='', as_of='2026-12-01'):
    return fit.read_table(text, cash, as_of, TODAY)


class TheClientsTable(unittest.TestCase):
    def refused(self, text, cash='', as_of='2026-12-01'):
        with self.assertRaises(fit.Refused) as caught:
            table(text, cash, as_of)
        return str(caught.exception)

    def test_quoted_and_unquoted_values_trimmed_cells_and_blank_lines(self):
        rows = table('Ticker , VALUE,cost_basis\n\n zzza , "$1,250,000.50" , 900000\n  \nZZZB,250,\n')['rows']
        self.assertEqual([(r['row'], r['ticker'], r['value'], r['cost_basis']) for r in rows],
                         [(1, 'ZZZA', Decimal('1250000.50'), Decimal('900000')), (2, 'ZZZB', Decimal('250'), None)])

    def test_a_share_class_is_written_with_a_dash(self):
        rows = table('ticker,value\nzzzz.a,1\nZZZZ/B,2\nZZZZ C,3\n')['rows']
        self.assertEqual([r['ticker'] for r in rows], ['ZZZZ-A', 'ZZZZ-B', 'ZZZZ-C'])

    def test_cash_dates_and_locked_rows(self):
        given = table('ticker,value,bought,locked\nZZZA,100,2026-01-02,Yes\nZZZB,100,,NO\nZZZF,100,,\n', cash='$2,000.25')
        self.assertEqual((given['cash'], given['as_of']), (Decimal('2000.25'), date(2026, 12, 1)))
        self.assertEqual([(r['bought'], r['locked']) for r in given['rows']],
                         [(date(2026, 1, 2), True), (None, False), (None, False)])
        self.assertEqual(table('', cash='5')['rows'], [])
        self.assertEqual(table('ticker,value\nZZZA,1\n', cash='')['cash'], Decimal(0))

    def test_each_refusal_names_the_row_the_column_and_the_rule_never_the_cell(self):
        cases = [
            ('ticker,value,secret\nZZZA,1,x\n', 'the header, column 3: an unknown column name'),
            ('ticker,value,value\nZZZA,1,2\n', 'the header, column value: a column named twice'),
            ('value\n100\n', 'the header, column ticker: a required column is missing'),
            ('ticker,value\nZZZA,1,250\n', 'row 1: more cells than the header: a value with commas must be in double quotes'),
            ('ticker,value,locked\nZZZA,1\n', 'row 1: fewer cells than the header'),
            ('ticker,value\nZZZA,0\n', 'row 1, column value: a value must be dollars above $0'),
            ('ticker,value\nZZZA,-5\n', 'row 1, column value: a value must be dollars above $0'),
            ('ticker,value\nZZZA,12.345\n', 'row 1, column value: a value must be dollars above $0'),
            ('ticker,value\nZZZA,"1,25"\n', 'row 1, column value: a value must be dollars above $0'),
            ('ticker,value,cost_basis\nZZZA,1,-3\n', 'row 1, column cost_basis: a cost basis must be dollars, $0 or more'),
            ('ticker,value,bought\nZZZA,1,12/01/2026\n', 'row 1, column bought: a date must be YYYY-MM-DD'),
            ('ticker,value,bought\nZZZA,1,2026-02-30\n', 'row 1, column bought: a date must be YYYY-MM-DD'),
            ('ticker,value,bought\nZZZA,1,2026-12-02\n', 'row 1, column bought: a bought date must be on or before the as-of date'),
            ('ticker,value,locked\nZZZA,1,maybe\n', 'row 1, column locked: locked must be yes, no or empty'),
            ('ticker,value\n9ZZ,1\n', 'row 1, column ticker: a ticker starts with a letter'),
            ('ticker,value\nZZZA$,1\n', 'row 1, column ticker: a ticker starts with a letter'),
            ('ticker,value\nzzza,1\nZZZA,1.00\n', 'row 2: the same as an earlier row in every column'),
            ('ticker,value\n' + ''.join(f'ZZZA,{n}\n' for n in range(1, 202)), 'more than 200 rows'),
            ('ticker,value\n', 'there are no holdings and no cash'),
            ('', 'there are no holdings and no cash'),
        ]
        for text, expected in cases:
            with self.subTest(expected=expected):
                message = self.refused(text)
                self.assertTrue(message.startswith(expected), message)
                for cell in ('secret', 'ZZZA', '12.345', '1,25', '-3', '-5', '12/01', 'maybe', '9ZZ', '250'):
                    self.assertNotIn(cell, message)

    def test_the_as_of_date_and_the_cash(self):
        rows = 'ticker,value\nZZZA,1\n'
        self.assertEqual(self.refused(rows, as_of=''), 'the as-of date is missing')
        self.assertEqual(self.refused(rows, as_of='2026-12-09'), 'the as-of date must be on or before today')
        self.assertEqual(self.refused(rows, as_of='12/01/2026'), 'the as-of date must be YYYY-MM-DD')
        self.assertEqual(self.refused(rows, as_of='2026-02-29'), 'the as-of date must be YYYY-MM-DD')
        self.assertEqual(self.refused(rows, cash='-1'), 'cash must be dollars, $0 or more')
        self.assertEqual(self.refused(rows, cash='1,0000'), 'cash must be dollars, $0 or more')
        self.assertEqual(table(rows, as_of='2026-12-08')['as_of'], TODAY)


class HoldingsAndLots(unittest.TestCase):
    def test_rows_with_one_cik_or_one_unlisted_ticker_are_one_holding(self):
        rows = table('ticker,value,cost_basis,locked\nZZZZ-A,100,60,yes\nZZZZ-B,50,40,\nZZZQ,10,,\nzzzq,20,5,\n'
                     'ZZZA,30,,yes\n')['rows']
        found = {holding['name']: holding for holding in fit.group(rows, TICKERS)}
        self.assertEqual(sorted(found), ['ZZZA', 'ZZZQ', 'ZZZZ-A/ZZZZ-B'])
        classes = found['ZZZZ-A/ZZZZ-B']
        self.assertEqual((classes['value'], classes['cost_basis'], classes['cik'], len(classes['rows'])),
                         (Decimal(150), Decimal(100), '0000999999', 2))
        self.assertEqual((classes['locked'], classes['partly_locked'], classes['sold_in_full'], classes['unlocked']),
                         (False, True, False, Decimal(50)))
        unlisted = found['ZZZQ']
        self.assertEqual((unlisted['value'], unlisted['cost_basis'], unlisted['cik']), (Decimal(30), None, None))
        self.assertEqual((unlisted['locked'], unlisted['partly_locked'], unlisted['sold_in_full']), (False, False, True))
        self.assertEqual((found['ZZZA']['locked'], found['ZZZA']['partly_locked'], found['ZZZA']['unlocked']),
                         (True, False, Decimal(0)))


class TheLimitsFile(unittest.TestCase):
    def read(self, old='', new=''):
        text = LIMITS.replace(old, new) if old else LIMITS
        self.assertTrue(not old or old in LIMITS, old)
        return fit.read_limits(text)

    def test_every_field_is_read_and_the_guidance_line_is_not(self):
        self.assertEqual(self.read(), {
            'level': 2, 'shared': False, 'limit': Decimal('0.2'), 'aside_kind': 'dollars', 'aside': Decimal(1000),
            'cap': None, 'not_classified_count': False, 'fund_types': ['fund', 'other'], 'fund_codes': ['67', '6798'],
            'exclude_tickers': ['ZZZZ-B'], 'exclude_codes': ['58'], 'debt_limit': Decimal('1.5'),
            'cash_floor': Decimal('0.8'), 'short_term': False, 'anniversary_is_short': None, 'leap_day': None})

    def test_a_missing_file_and_unfilled_fields(self):
        self.assertEqual(fit.read_limits(None), 'the limits file is missing')
        for old, new in (('Positions cap: none', 'Positions cap: FILL'), ('Positions cap: none', 'Positions cap: [fill]'),
                         ('Positions cap: none\nSource: made up for a test', 'Positions cap: none\nSource: FILL')):
            with self.subTest(new=new):
                self.assertEqual(self.read(old, new), 'the limits file has an unfilled FILL field: Positions cap')

    def test_a_field_that_cannot_be_read(self):
        cases = [
            ('Limit per position: 20%\nSource: made up for a test\n', 'Limit per position: 20%\n', 'Limit per position'),
            ('Limit per position: 20%\nSource: made up for a test\n', 'Limit per position: 20%\nSource:\n', 'Limit per position'),
            ('Exclusions: tickers zzzz.b; SIC codes 58\nSource: made up for a test\n', '', 'Exclusions'),
            ('Industry level: 2 digits\n', 'Industry level: 2 digits\nSource: twice\nIndustry level: 3 digits\n', 'Industry level'),
            ('Industry level: 2 digits', '- Industry level: 2 digits', 'Industry level'),
            ('Industry level: 2 digits', 'Industry level: 5 digits', 'Industry level'),
            ('Industry level: 2 digits', 'Industry level: 2 digits, per the README', 'Industry level'),
            ('Shared industries: no', 'Shared industries: maybe', 'Shared industries'),
            ('Shared industries: no', 'Shared industries: yes', 'Shared industries'),
            ('Limit per position: 20%', 'Limit per position: 0%', 'Limit per position'),
            ('Limit per position: 20%', 'Limit per position: 100.5%', 'Limit per position'),
            ('Limit per position: 20%', 'Limit per position: 20.25%', 'Limit per position'),
            ('Cash kept aside: $1,000', 'Cash kept aside: 101% of the total', 'Cash kept aside'),
            ('Cash kept aside: $1,000', 'Cash kept aside: 1,000', 'Cash kept aside'),
            ('Positions cap: none', 'Positions cap: 0', 'Positions cap'),
            ('Not-classified holdings count as positions: no', 'Not-classified holdings count as positions: some',
             'Not-classified holdings count as positions'),
            ('Fund rule: entity types Fund, other; SIC codes 67, 6798', 'Fund rule: SIC codes 67', 'Fund rule'),
            ('Exclusions: tickers zzzz.b; SIC codes 58', 'Exclusions: tickers 9ZZ; SIC codes none', 'Exclusions'),
            ('Short-term flag: no', 'Short-term flag: sometimes', 'Short-term flag'),
            ('Short-term flag: no', 'Short-term flag: yes', 'Anniversary'),
            ('Debt to equity limit: 1.5\nSource: made up for a test\n', '', 'Debt to equity limit'),
            ('Debt to equity limit: 1.5', 'Debt to equity limit: 1.555', 'Debt to equity limit'),
            ('Debt to equity limit: 1.5', 'Debt to equity limit: -1', 'Debt to equity limit'),
            ('Debt to equity limit: 1.5', 'Debt to equity limit: 1,5', 'Debt to equity limit'),
            ('Debt to equity limit: 1.5', 'Debt to equity limit: 1000', 'Debt to equity limit'),
            ('Debt to equity limit: 1.5', 'Debt to equity limit: 1.5 times', 'Debt to equity limit'),
            ('Free cash flow floor: 80% of net income\nSource: made up for a test\n', '', 'Free cash flow floor'),
            ('Free cash flow floor: 80% of net income', 'Free cash flow floor: 80%', 'Free cash flow floor'),
            ('Free cash flow floor: 80% of net income', 'Free cash flow floor: 80% of revenue', 'Free cash flow floor'),
            ('Free cash flow floor: 80% of net income', 'Free cash flow floor: 80.25% of net income', 'Free cash flow floor'),
            ('Free cash flow floor: 80% of net income', 'Free cash flow floor: 100.5% of net income', 'Free cash flow floor'),
        ]
        for old, new, label in cases:
            with self.subTest(new=new):
                self.assertEqual(self.read(old, new), f"the limits file's {label} field cannot be read")

    def test_each_form_of_each_field(self):
        shared = self.read('Shared industries: no\nSource: made up for a test',
                           'Shared industries: yes\nSource: a made-up member replaces the spinoff-rules.md sentence for this check')
        self.assertTrue(shared['shared'])
        self.assertEqual(self.read('Industry level: 2 digits', 'industry level:   4 DIGITS')['level'], 4)
        percent = self.read('Cash kept aside: $1,000', 'Cash kept aside: 2.5% of the total')
        self.assertEqual((percent['aside_kind'], percent['aside']), ('percent', Decimal('0.025')))
        self.assertEqual(self.read('Cash kept aside: $1,000', 'Cash kept aside: $0')['aside'], Decimal(0))
        self.assertEqual(self.read('Positions cap: none', 'Positions cap: 12')['cap'], 12)
        self.assertTrue(self.read('Not-classified holdings count as positions: no',
                                  'Not-classified holdings count as positions: yes')['not_classified_count'])
        none = self.read('Fund rule: entity types Fund, other; SIC codes 67, 6798', 'Fund rule: none')
        self.assertEqual((none['fund_types'], none['fund_codes']), ([], []))
        codes = self.read('Fund rule: entity types Fund, other; SIC codes 67, 6798', 'Fund rule: entity types none; SIC codes 6726')
        self.assertEqual((codes['fund_types'], codes['fund_codes']), ([], ['6726']))
        nothing = self.read('Exclusions: tickers zzzz.b; SIC codes 58', 'Exclusions: none')
        self.assertEqual((nothing['exclude_tickers'], nothing['exclude_codes']), ([], []))
        tickers = self.read('Exclusions: tickers zzzz.b; SIC codes 58', 'Exclusions: tickers ZZZA, zzzz/b; SIC codes none')
        self.assertEqual((tickers['exclude_tickers'], tickers['exclude_codes']), (['ZZZA', 'ZZZZ-B'], []))
        self.assertEqual(self.read('Limit per position: 20%', 'Limit per position: 12.5%')['limit'], Decimal('0.125'))

    def test_the_two_risk_fields_and_their_forms(self):
        for value, expected in (('0', Decimal(0)), ('0.75', Decimal('0.75')), ('999.99', Decimal('999.99')),
                                ('NONE', None)):
            with self.subTest(value=value):
                self.assertEqual(self.read('Debt to equity limit: 1.5', f'Debt to equity limit: {value}')['debt_limit'],
                                 expected)
        for value, expected in (('0% of net income', Decimal(0)), ('100% OF NET INCOME', Decimal(1)),
                                ('12.5% of net income', Decimal('0.125')), ('none', None)):
            with self.subTest(value=value):
                self.assertEqual(self.read('Free cash flow floor: 80% of net income',
                                           f'Free cash flow floor: {value}')['cash_floor'], expected)
        self.assertEqual(self.read('Debt to equity limit: 1.5', 'Debt to equity limit: [FILL]'),
                         'the limits file has an unfilled FILL field: Debt to equity limit')

    def test_the_short_term_flag_and_its_two_forms(self):
        flagged = 'Short-term flag: yes\nSource: made up for a test\nAnniversary: {}\nSource: made up for a test\nLeap day: {}\nSource: made up for a test'
        for anniversary, leap, short, day in (
                ('a sale on the anniversary of the bought date is held one year or less', 'the anniversary of February 29 is February 28', True, 'February 28'),
                ('a sale on the anniversary of the bought date is held more than one year', 'the anniversary of February 29 is March 1', False, 'March 1')):
            with self.subTest(anniversary=anniversary):
                limits = self.read('Short-term flag: no\nSource: made up for a test', flagged.format(anniversary, leap))
                self.assertEqual((limits['short_term'], limits['anniversary_is_short'], limits['leap_day']), (True, short, day))
        missing = self.read('Short-term flag: no\nSource: made up for a test', flagged.format(
            'a sale on the anniversary of the bought date is held one year or less', 'the anniversary of February 29 is February 29'))
        self.assertEqual(missing, "the limits file's Leap day field cannot be read")


class TheRatingLine(unittest.TestCase):
    def rating(self, *lines):
        return fit.rating_lines('\n'.join(lines))

    def test_one_line_with_emphasis_a_final_period_and_any_case(self):
        for line in ('**Rating: Hold**', 'Rating: Hold', 'Rating: Hold.', 'Recommendation: Hold', '__rating : hold__.',
                     'RATING:HOLD', '  *Rating: Hold*  '):
            with self.subTest(line=line):
                self.assertEqual(self.rating('# Report', '## Investment Recommendation', 'Prose that says Buy and Sell.',
                                             line), [('Hold', 4)])

    def test_no_line_two_lines_and_lines_in_another_section(self):
        heading = '## Investment Recommendation'
        self.assertEqual(self.rating(heading, 'We rate the stock a Buy.'), [])
        self.assertEqual(self.rating(heading, 'Rating: Buy', 'Recommendation: Sell'), [('Buy', 2), ('Sell', 3)])
        self.assertEqual(self.rating(heading, '- Rating: Buy', 'Rating: Buy now', 'Rating: Strong Buy', 'Rating: Buy..'), [])
        self.assertEqual(self.rating('## Summary', 'Rating: Buy', heading, 'No rating here.', '## Risks', 'Rating: Sell'), [])
        self.assertEqual(self.rating('#### Investment Recommendation', 'Rating: Buy'), [])

    def test_a_criteria_heading_stays_inside_the_section(self):
        self.assertEqual(self.rating('### Investment Recommendation', '### Criteria', 'Rating: Sell.', '# Appendix', 'Rating: Buy'),
                         [('Sell', 3)])


class TheWorksheet(unittest.TestCase):
    def test_the_liquidity_test_ran_and_said_yes_or_no(self):
        for buyable in (True, False):
            with self.subTest(buyable=buyable):
                view = fit.worksheet_view({'conviction': 'low', 'conviction_reason': 'one condition', 'view': {'direction': 'more than the price'},
                                           'price_vs_low': {'comparison': 'more than the price'},
                                           'liquidity': {'purchase_size': 125000.0, 'buyable': buyable, 'reason': None}})
                self.assertEqual(view, {'conviction': 'low', 'conviction_reason': 'one condition', 'view': 'more than the price',
                                        'price_vs_low': 'more than the price', 'purchase_size': '125000.0',
                                        'buyable': buyable, 'reason': 'not known'})

    def test_the_unknown_record_and_the_missing_words(self):
        record = {'value': None, 'source': 'not known', 'kind': 'not known', 'reason': 'Reader closes and volumes are not available'}
        self.assertEqual(fit.worksheet_view({'view': {'direction': 'not computed'}, 'price_vs_low': {'comparison': 'not computed'},
                                             'conviction': 'no conviction', 'conviction_reason': None, 'liquidity': record}),
                         {'conviction': 'no conviction', 'conviction_reason': 'not known', 'view': 'not computed',
                          'price_vs_low': 'not computed', 'purchase_size': None, 'buyable': None,
                          'reason': 'Reader closes and volumes are not available'})
        self.assertEqual(fit.worksheet_view([]), {'conviction': 'no conviction', 'conviction_reason': 'not known',
                                                  'view': 'not computed', 'price_vs_low': 'not computed',
                                                  'purchase_size': None, 'buyable': None, 'reason': 'not known'})


if __name__ == '__main__':
    unittest.main()
