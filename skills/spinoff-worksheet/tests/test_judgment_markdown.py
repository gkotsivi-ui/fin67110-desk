"""Markdown in the worksheet's one model reply is not arithmetic.

On 2026-11-28 and 2026-11-29 two desk runs stopped in the worksheet after the paid team part (audit finding L2-01):
the model bolded the labels of its judgment ("- **Forced seller:** absent.") and wrote no digit, but the check read
every asterisk as multiplication and refused the judgment as numeric, so the run wrote no final report. A digit, a
plus, an equals sign and an asterisk that is not Markdown are still refused. Every input here is made up: no company,
no filing, no network and no model.
"""
import importlib.util,json,shutil,sys,tempfile,unittest
from datetime import datetime
from pathlib import Path
from unittest.mock import Mock

ROOT=Path(__file__).resolve().parents[3]
spec=importlib.util.spec_from_file_location('worksheet_judgment_markdown',ROOT/'skills/spinoff-worksheet/scripts/worksheet.py')
w=importlib.util.module_from_spec(spec);sys.modules[spec.name]=w;spec.loader.exec_module(w)
if str(ROOT/'hooks') not in sys.path:sys.path.insert(0,str(ROOT/'hooks'))
from worksheet_numbers import Auditor  # the hook's line check of a worksheet, as desk_hook.py runs it

# The shape of the two refused replies: a sentence, then list lines whose labels are bold.
BOLD={'judgment':'Not the forced-seller story here, because no parent is named.\n\n'
                 '- **Forced seller:** absent. No index membership was supplied.\n'
                 '* **Insiders buying:** not established. No insider report was saved.\n'
                 '- *Load pushed in:* absent, with nothing quantified.',
      'next_filing_trigger':'A later **annual report** that names a former parent would change the view.'}
NOW=datetime.fromisoformat('2027-02-02T12:00:00-05:00')


def reader():
    """A closes reader with nothing to give, as in a fresh clone with no price source."""
    found=Mock();found.last_close_before.return_value='not available';found.daily_closes_and_volumes.return_value='not available'
    return found


class MarkdownIsNotArithmetic(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.run=Path(self.tmp.name)
        (self.run/'facts.json').write_text(json.dumps({'ticker':'ZZZ','cik':'101','facts':{}}),encoding='utf-8')

    def judged(self,reply):
        return w.build(self.run,{},'Explain the supplied filing facts.',{'candidates':{}},reader(),Mock(return_value=reply),now=NOW)

    def test_bold_italic_and_list_asterisks_are_not_arithmetic(self):
        reply={**BOLD,'insight':'**Insight:** the supplied facts name no parent.'}
        result=self.judged(reply)
        self.assertIsNone(result['model_error_type'],result['model_error_message'])
        self.assertNotIn('model judgment rejected',result['not_known'])
        # The worksheet prints the words without Markdown's asterisks; a "* " list line becomes a "- " one.
        self.assertFalse([value for value in result['judgment'].values() if '*' in value],result['judgment'])
        printed=result['files']['markdown'].read_text(encoding='utf-8')
        for line in ('- Forced seller: absent. No index membership was supplied.','- Insiders buying: not established. No insider report was saved.',
                     '- Load pushed in: absent, with nothing quantified.','Next filing: A later annual report that names a former parent would change the view.',
                     'Insight: the supplied facts name no parent.'):
            self.assertIn(line,printed.splitlines())
        # The saved model output keeps the model's own words.
        saved=next(self.run.glob('Spinoff worksheet*, model output.json'))
        self.assertEqual(json.loads(saved.read_text(encoding='utf-8')),reply)

    def test_a_digit_or_an_arithmetic_sign_is_still_refused(self):
        # A plus alone and an equals sign alone, each in its own reply: the reply that holds both is refused by either.
        for text in ('Worth 999 dollars.','Owner cash flow + growth = value.','The low case is owner cash flow * rate.',
                     'The low case + the mid case decides it.','The low case = the price.',
                     '**Owner cash flow * rate** sets the low case.','The price*shares*count product decides it.',
                     '**Forced seller: absent, with one bold marker and no other.','**Worth 999 dollars.**'):
            with self.subTest(text=text):
                result=self.judged({'judgment':text,'next_filing_trigger':'A later annual report.'})
                self.assertEqual(result['model_error_message'],'Unsupported numeric judgment')
                self.assertIn('model judgment rejected',result['not_known'])


class TheHookPassesTheWorksheetOfABoldReply(unittest.TestCase):
    """The hook checks the worksheet when the skill writes it and again in the final report (desk_hook.py): each line
    by hooks/worksheet_numbers.py with worksheet_format.py, and the saved JSON against the saved worksheet. The team's
    method file and persona are copied into the run's inputs folder, as desk.py copies them."""

    def test_the_worksheet_from_a_bold_reply_passes_the_hook(self):
        with tempfile.TemporaryDirectory() as folder:
            run=Path(folder);inputs=run/'inputs';inputs.mkdir()
            for name in ('spinoff-rules.md','persona-why-cheap.md'):shutil.copyfile(ROOT/name,inputs/name)
            (run/'facts.json').write_text(json.dumps({'ticker':'ZZZ','cik':'101','facts':{}}),encoding='utf-8')
            (run/'filing_time.json').write_text(json.dumps({'edgar_accepted':'2027-02-01T16:30:00-05:00'}),encoding='utf-8')
            config=w.load_worksheet(inputs/'spinoff-rules.md',NOW);persona=(inputs/'persona-why-cheap.md').read_text(encoding='utf-8')
            result=w.build(run,config,persona,{'candidates':{}},reader(),Mock(return_value=BOLD),now=NOW)
            self.assertIsNone(result['model_error_type'],result['model_error_message'])
            worksheet,saved=result['files']['markdown'],result['files']['json']
            text=worksheet.read_text(encoding='utf-8')
            self.assertIn('- Forced seller: absent. No index membership was supplied.',text.splitlines())
            self.assertEqual(w.render(json.loads(saved.read_text(encoding='utf-8'))),text)
            self.assertEqual(Auditor(run,inputs).check(worksheet),[])
            # Nor does the hook read an asterisk as a number: the same worksheet with its bold kept passes too.
            bold=run/'Spinoff worksheet, ZZZ, with bold.md'
            bold.write_text(text.replace('- Forced seller:','- **Forced seller:**'),encoding='utf-8')
            self.assertIn('**Forced seller:**',bold.read_text(encoding='utf-8'))
            self.assertEqual(Auditor(run,inputs).check(bold),[])


if __name__=='__main__':unittest.main()
