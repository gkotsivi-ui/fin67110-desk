"""A worksheet whose latest fiscal year has 53 weeks and ends in early January (audit finding S3-01).

A filer whose year ends on the Saturday nearest December 31 had years ended January 3, 2026, December 28, 2024 and
December 30, 2023. The worksheet's reader (statements.py) counts years 350 to 380 days apart as consecutive and averages
the three; until 2026-12-01 the hook required year numbers one apart, refused the owner cash flow, the value range and
the deciding number, and the worksheet part stopped after the team part had finished. The 10-K, the judgment and the
closes reader (which has no close) are made up: no company, no network and no model.
"""
import importlib.util,json,shutil,sys,tempfile,unittest
from datetime import datetime
from pathlib import Path
from unittest.mock import Mock

ROOT=Path(__file__).resolve().parents[3]
spec=importlib.util.spec_from_file_location('worksheet_fifty_three_week_year',ROOT/'skills/spinoff-worksheet/scripts/worksheet.py')
w=importlib.util.module_from_spec(spec);sys.modules[spec.name]=w;spec.loader.exec_module(w)
if str(ROOT/'hooks') not in sys.path:sys.path.insert(0,str(ROOT/'hooks'))
from worksheet_numbers import Auditor  # the hook's line check of a worksheet, as desk_hook.py runs it

NOW=datetime.fromisoformat('2026-03-02T12:00:00-05:00')
YEARS=['Fiscal Year Ended','January 3, 2026','December 28, 2024','December 30, 2023','(in thousands)']
TEN_K=['The number of shares outstanding of the registrant’s common stock as of February 20, 2026, was','10,000,000','.',
       'CONSOLIDATED STATEMENTS OF OPERATIONS',*YEARS,'Net income','$','50,000','$','45,000','$','31,000',
       'CONSOLIDATED STATEMENTS OF CASH FLOWS',*YEARS,'Net income','$','50,000','$','45,000','$','31,000',
       'Depreciation and amortization','20,000','21,000','22,000',
       'Purchases of property and equipment','(','11,000',')','(','12,000',')','(','13,000',')',
       'NOTES TO CONSOLIDATED FINANCIAL STATEMENTS']
JUDGED={'judgment':'Not the forced-seller story here; the earnings are established [fact:after_tax_earnings].',
        'next_filing_trigger':'The next annual report could change the earnings.',
        'insight':'Reported depreciation adds to owner cash flow [fact:depreciation_and_amortization].'}


class FiftyThreeWeekYear(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp=tempfile.TemporaryDirectory();cls.folder=Path(cls.tmp.name);cls.inputs=cls.folder/'inputs';cls.inputs.mkdir()
        for name in ('spinoff-rules.md','persona-why-cheap.md'):shutil.copyfile(ROOT/name,cls.inputs/name)
        (cls.folder/'facts.json').write_text(json.dumps({'ticker':'ZZZ','cik':'101','facts':{}}),encoding='utf-8')
        (cls.folder/'filing_time.json').write_text(json.dumps({'edgar_accepted':'2026-02-25T16:05:00-05:00'}),encoding='utf-8')
        (cls.folder/'10-K.txt').write_text('\n'.join(TEN_K)+'\n',encoding='utf-8')
        reader=Mock();reader.daily_closes_and_volumes.return_value='not available';reader.last_close_before.return_value='not available'
        config=w.load_worksheet(cls.inputs/'spinoff-rules.md',NOW)
        cls.result=w.build(cls.folder,config,(cls.inputs/'persona-why-cheap.md').read_text(encoding='utf-8'),{'candidates':{}},reader,Mock(return_value=dict(JUDGED)),now=NOW)
        cls.path=cls.result['files']['markdown'];cls.text=cls.path.read_text(encoding='utf-8')

    @classmethod
    def tearDownClass(cls):cls.tmp.cleanup()

    def test_the_reader_averages_the_three_years(self):
        self.assertEqual([x['period'] for x in self.result['owner_cash_flow']['annual_inputs']],
                         ['Fiscal year ended 2026-01-03','Fiscal year ended 2024-12-28','Fiscal year ended 2023-12-30'])
        self.assertEqual(self.result['owner_cash_flow']['value'],51000000)

    def test_the_hook_passes_it_and_refuses_one_amount_changed_by_one(self):
        self.assertEqual([str(failure) for failure in Auditor(self.folder,self.inputs).check(self.path)],[])
        lines=self.text.splitlines()
        number=next(i for i,line in enumerate(lines) if line.startswith('Owner cash flow: 51000000;'))
        lines[number]=lines[number].replace('Owner cash flow: 51000000;','Owner cash flow: 51000001;',1)
        seeded=self.folder/'Spinoff worksheet, ZZZ, seeded.md'
        seeded.write_text('\n'.join(lines)+'\n',encoding='utf-8');shutil.copyfile(self.result['files']['json'],seeded.with_suffix('.json'))
        failures=Auditor(self.folder,self.inputs).check(seeded)
        self.assertEqual({failure.line for failure in failures},{number+1},[str(failure) for failure in failures])


if __name__=='__main__':unittest.main()
