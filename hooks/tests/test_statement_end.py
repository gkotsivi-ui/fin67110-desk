"""Where the hook ends a statement: where the worksheet's statement reader ends it (audit finding S3-01).

The reader (skills/spinoff-worksheet/scripts/statements.py, parse) reads a statement from its heading to the next
statement or balance-sheet heading, or to the notes. Until 2026-12-01 the hook read it on to the next income or
cash-flow heading, and read the last one to the end of the filing, through every note. In one 10-K the cash-flow
statement was the last statement and a note priced a pending acquisition in euros: the hook refused every cash-flow
row as a statement in another currency, and the worksheet part stopped after the team part had finished; a resume
met the same refusals. The filing below is made up in the shape of that 10-K. No company, no network.
"""
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from worksheet_format import WorksheetFormat

YEARS = ['Fiscal Year Ended', 'September 26, 2026', 'September 27, 2025', 'September 28, 2024']
CONTENTS = ['Consolidated Balance Sheets', 'Consolidated Statements of Operations', 'Consolidated Statements of Equity',
            'Consolidated Statements of Cash Flows', 'Notes to Consolidated Financial Statements']
OPERATIONS = ['CONSOLIDATED STATEMENTS OF OPERATIONS', *YEARS, '(in thousands, except per share amounts)',
              'Net sales', '$', '900,000', '$', '950,000', '$', '1,000,000',
              'Net income attributable to the registrant', '$', '50,000', '$', '45,000', '$', '30,000',
              'See notes to consolidated financial statements.']
EQUITY = ['CONSOLIDATED STATEMENTS OF EQUITY', 'Balance, September 30, 2023', '$', '700,000',
          'See notes to consolidated financial statements.']
CASH_FLOWS = ['CONSOLIDATED STATEMENTS OF CASH FLOWS', *YEARS, '(in thousands)', 'Cash flows from operating activities:',
              'Net income', '$', '50,100', '$', '45,300', '$', '30,400',
              'Depreciation and amortization', '20,000', '21,000', '22,000',
              'Net cash provided by operating activities', '90,000', '80,000', '70,000',
              'Cash flows from investing activities:',
              'Additions to property, plant and equipment', '(', '11,000', ')', '(', '12,000', ')', '(', '13,000', ')',
              'See notes to consolidated financial statements.']
NOTES = ['NOTES TO CONSOLIDATED FINANCIAL STATEMENTS', 'Pending Acquisition',
         'Under the purchase agreement, the Company will pay a total consideration of up to €', '400',
         'million, with an upfront consideration of approximately €', '340', 'million paid in cash at closing.']
# The note's own table repeats the statement's labels and columns; a citation of it is not a citation of the statement.
NOTE_TABLE = ['NOTES TO CONSOLIDATED FINANCIAL STATEMENTS', 'Segment Information', *YEARS, '(in thousands)',
              'Depreciation and amortization', '20,000', '21,000', '22,000']
SECTION = 'section CONSOLIDATED STATEMENTS OF CASH FLOWS; year ended 2026-09-26; units 1000; '


def ten_k(*parts):
    return [*CONTENTS, *OPERATIONS, *EQUITY, *parts]


class StatementEnd(unittest.TestCase):
    def read(self, filing, citation):
        """The hook's check of one citation, on a saved 10-K text of the given lines."""
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        run = Path(tmp.name)
        (run / '10-K.txt').write_text('\n'.join(filing) + '\n', encoding='utf-8')
        audit = WorksheetFormat(run, run, run / 'w.md', '')
        audit.read_sources(1, citation)
        return audit

    def depreciation(self, filing, amount='2e+07', label='Depreciation and amortization', start=0):
        return f'[10-K.txt:L{filing.index(label, start) + 1}] {SECTION}{label} = {amount}'

    def spending(self, filing, amount='-1.1e+07'):
        label = 'Additions to property, plant and equipment'
        return f'[10-K.txt:L{filing.index(label) + 1}] {SECTION}{label} = {amount}; spending = -({amount}) = {amount[1:]}'

    def test_the_last_statements_rows_pass_when_a_note_prints_another_currency(self):
        filing = ten_k(*CASH_FLOWS, *NOTES)
        found = self.read(filing, self.depreciation(filing))
        self.assertEqual((found.errors, [s['value'] for s in found.sources.values()]), ({}, [20000000]))
        found = self.read(filing, self.spending(filing))
        self.assertEqual((found.errors, [s['value'] for s in found.sources.values()]), ({}, [-11000000]))
        self.assertIn(11000000, found.approved)  # the spending, as the worksheet's owner cash flow subtracts it

    def test_each_heading_the_reader_stops_at_ends_the_statement(self):
        for ending in ('NOTES TO CONSOLIDATED FINANCIAL STATEMENTS', 'CONSOLIDATED STATEMENTS OF COMPREHENSIVE INCOME',
                       'CONSOLIDATED BALANCE SHEETS', 'COMBINED STATEMENTS OF EQUITY'):
            with self.subTest(ending=ending):
                filing = ten_k(*CASH_FLOWS, ending, 'A contract priced in £', '25', 'million.')
                self.assertEqual(self.read(filing, self.spending(filing)).errors, {})

    def test_one_amount_changed_by_one_is_still_refused(self):
        filing = ten_k(*CASH_FLOWS, *NOTES)
        self.assertTrue(self.read(filing, self.depreciation(filing, '2.0001e+07')).errors)
        self.assertTrue(self.read(filing, self.spending(filing, '-1.1001e+07')).errors)

    def test_another_currency_inside_the_statement_is_still_refused(self):
        inside = CASH_FLOWS[:-1] + ['Payment of contingent consideration of €', '(', '5,000', ')', CASH_FLOWS[-1]]
        filing = ten_k(*inside, *NOTES)
        errors = self.read(filing, self.spending(filing)).errors
        self.assertIn('Filing statement currency is incompatible with the printed USD inputs', errors.get(1, []))

    def test_a_row_of_the_notes_is_not_a_row_of_the_statement(self):
        # Before 2026-12-01 a note with the statement's labels and columns passed as the statement when no note
        # printed another currency, and was refused only by that currency when one did. Both are refused now.
        for notes in (NOTE_TABLE, NOTE_TABLE + NOTES[1:]):
            with self.subTest(euro='€' in ''.join(notes)):
                filing = ten_k(*CASH_FLOWS, *notes)
                note_row = self.depreciation(filing, start=filing.index('Segment Information'))
                self.assertNotEqual(note_row, self.depreciation(filing))
                self.assertTrue(self.read(filing, note_row).errors)


if __name__ == '__main__':
    unittest.main()
