"""A worksheet whose 10-K prints another currency in its notes, after the last statement (audit finding S3-01).

The worksheet's reader (statements.py) ends a statement at the notes and reads the cash-flow rows as dollars. Until
2026-12-01 the hook read the last statement on to the end of the filing, through the notes, and refused every cash-flow
row of such a 10-K as a statement in another currency: the worksheet part stopped after the team part had finished,
and a resume met the same refusals. The reader and the hook now end a statement at the same line. The 10-K is made up
in the shape of the one that stopped (operations, equity, cash flows as the last statement, then notes that price an
acquisition in euros), and so are the model's judgment and the closes reader, which has no close: no company, no
network and no model.
"""
import importlib.util,json,shutil,sys,tempfile,unittest
from datetime import datetime
from pathlib import Path
from unittest.mock import Mock

ROOT=Path(__file__).resolve().parents[3]
spec=importlib.util.spec_from_file_location('worksheet_notes_after_statements',ROOT/'skills/spinoff-worksheet/scripts/worksheet.py')
w=importlib.util.module_from_spec(spec);sys.modules[spec.name]=w;spec.loader.exec_module(w)
if str(ROOT/'hooks') not in sys.path:sys.path.insert(0,str(ROOT/'hooks'))
from worksheet_numbers import Auditor  # the hook's line check of a worksheet, as desk_hook.py runs it

NOW=datetime.fromisoformat('2026-12-01T12:00:00-05:00')
YEARS=['Fiscal Year Ended','September 26, 2026','September 27, 2025','September 28, 2024']
TEN_K=['The number of shares outstanding of the registrant’s common stock as of November 18, 2026, was','10,000,000','.',
       'CONSOLIDATED STATEMENTS OF OPERATIONS',*YEARS,'(in thousands, except per share amounts)',
       'Net income attributable to the registrant','$','50,000','$','45,000','$','31,000','See notes to consolidated financial statements.',
       'CONSOLIDATED STATEMENTS OF EQUITY','Balance, September 30, 2023','$','700,000','See notes to consolidated financial statements.',
       'CONSOLIDATED STATEMENTS OF CASH FLOWS',*YEARS,'(in thousands)','Cash flows from operating activities:',
       'Net income','$','50,100','$','45,300','$','30,400','Depreciation and amortization','20,000','21,000','22,000',
       'Cash flows from investing activities:','Additions to property, plant and equipment','(','11,000',')','(','12,000',')','(','13,000',')',
       'See notes to consolidated financial statements.',
       'NOTES TO CONSOLIDATED FINANCIAL STATEMENTS','Pending Acquisition',
       'Under the purchase agreement, the Company will pay a total consideration of up to €','400','million.']
JUDGED={'judgment':'Not the forced-seller story here; the earnings are established [fact:after_tax_earnings].',
        'next_filing_trigger':'The next annual report could change the earnings.',
        'insight':'Reported depreciation adds to owner cash flow [fact:depreciation_and_amortization].'}


class NotesAfterStatements(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp=tempfile.TemporaryDirectory();cls.folder=Path(cls.tmp.name);cls.inputs=cls.folder/'inputs';cls.inputs.mkdir()
        for name in ('spinoff-rules.md','persona-why-cheap.md'):shutil.copyfile(ROOT/name,cls.inputs/name)
        (cls.folder/'facts.json').write_text(json.dumps({'ticker':'ZZZ','cik':'101','facts':{}}),encoding='utf-8')
        (cls.folder/'filing_time.json').write_text(json.dumps({'edgar_accepted':'2026-11-23T16:15:00-05:00'}),encoding='utf-8')
        (cls.folder/'10-K.txt').write_text('\n'.join(TEN_K)+'\n',encoding='utf-8')
        reader=Mock();reader.daily_closes_and_volumes.return_value='not available';reader.last_close_before.return_value='not available'
        config=w.load_worksheet(cls.inputs/'spinoff-rules.md',NOW)
        cls.result=w.build(cls.folder,config,(cls.inputs/'persona-why-cheap.md').read_text(encoding='utf-8'),{'candidates':{}},reader,Mock(return_value=dict(JUDGED)),now=NOW)
        cls.path=cls.result['files']['markdown'];cls.text=cls.path.read_text(encoding='utf-8')

    @classmethod
    def tearDownClass(cls):cls.tmp.cleanup()

    def test_the_reader_reads_the_cash_flow_rows_as_dollars(self):
        self.assertIsNone(self.result['model_error_type'],self.result['model_error_message'])
        rows=[(x['period'],x['unit'],[ob['value'] for ob in x['inputs']]) for x in self.result['owner_cash_flow']['annual_inputs']]
        self.assertEqual(rows,[('Fiscal year ended 2026-09-26','USD',[50000000,20000000,11000000]),
                               ('Fiscal year ended 2025-09-27','USD',[45000000,21000000,12000000]),
                               ('Fiscal year ended 2024-09-28','USD',[31000000,22000000,13000000])])
        self.assertEqual(self.result['owner_cash_flow']['value'],51000000)

    def test_the_hook_passes_it_and_refuses_one_amount_changed_by_one(self):
        self.assertEqual([str(failure) for failure in Auditor(self.folder,self.inputs).check(self.path)],[])
        lines=self.text.splitlines()
        number=next(i for i,line in enumerate(lines) if line.startswith('Depreciation and amortization, Fiscal year ended 2026-09-26 | 20000000 USD'))
        lines[number]=lines[number].replace('| 20000000 USD','| 20000001 USD',1)
        seeded=self.folder/'Spinoff worksheet, ZZZ, seeded.md'
        seeded.write_text('\n'.join(lines)+'\n',encoding='utf-8');shutil.copyfile(self.result['files']['json'],seeded.with_suffix('.json'))
        failures=Auditor(self.folder,self.inputs).check(seeded)
        self.assertEqual({failure.line for failure in failures},{number+1},[str(failure) for failure in failures])


if __name__=='__main__':unittest.main()
