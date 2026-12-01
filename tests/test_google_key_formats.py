"""Both Google key formats work through configuration, routing and safe publication checks.

Keys, identities, models and responses are synthetic. No provider request is made.
"""
import contextlib
import io
import json
import os
from pathlib import Path
import runpy
import tempfile
import unittest
from unittest.mock import MagicMock, patch

import check_pipeline
import check_public
import lab02_desk
import lab03_app
import set_keys

ROOT=Path(__file__).resolve().parents[1]
GOOGLE_KEYS=('AIza'+'x'*35, 'AQ.'+'x'*35+'.'+'y'*20)
BASE={'SEC_USER_AGENT':'Pat Example pat.example@school.example','MODEL':'gemini/gemini-made-up'}


class GoogleKeyFormats(unittest.TestCase):
    def test_both_prefixes_identify_google_but_aq_without_dot_does_not(self):
        for key in GOOGLE_KEYS:
            self.assertEqual(lab02_desk.provider_of(key),'google')
        for key in ('AQ','AQx-made-up','unknown'):
            self.assertEqual(lab02_desk.provider_of(key),'')

    def test_both_formats_pass_legacy_and_group_checks(self):
        for key in GOOGLE_KEYS:
            with self.subTest(prefix=key[:4]):
                self.assertIsNone(lab02_desk.api_key_problem(key,Path('.env')))
                self.assertEqual(check_pipeline.settings_problems({**BASE,'API_KEY':key}),[])

    def test_bare_prefixes_and_whitespace_are_rejected_without_echoing_key(self):
        for key in ('AQ.','AIza','AQ. synthetic payload','AIza\nsynthetic'):
            with self.subTest(kind='malformed'):
                self.assertIsNotNone(lab02_desk.api_key_problem(key,Path('.env')))
                errors=check_pipeline.settings_problems({**BASE,'API_KEY':key})
                self.assertTrue(errors)
                if any(ch.isspace() for ch in key):self.assertNotIn(key,str(errors))

    def test_google_keys_still_reject_other_model_providers(self):
        for key in GOOGLE_KEYS:
            for model in ('anthropic/a-model','openai/a-model'):
                errors=check_pipeline.settings_problems({**BASE,'MODEL':model,'API_KEY':key})
                self.assertEqual(len(errors),1)
                self.assertIn('two providers',errors[0]);self.assertNotIn(key,errors[0])

    def test_key_entry_helper_accepts_both_and_preserves_settings_on_windows_and_mac(self):
        for encoding in ('utf-8','utf-16'):
            for key in GOOGLE_KEYS:
                with self.subTest(encoding=encoding,prefix=key[:4]), tempfile.TemporaryDirectory() as folder:
                    env=Path(folder)/'.env'
                    text='SEC_USER_AGENT=Pat Example pat.example@school.example\r\nMODEL=gemini/gemini-made-up\r\n'
                    env.write_bytes(text.encode(encoding))
                    output=io.StringIO()
                    with patch.object(set_keys,'ENV',env),patch('builtins.input',side_effect=['',key,'']),contextlib.redirect_stdout(output):
                        set_keys.main()
                    saved=lab02_desk.load_dotenv(env)
                    self.assertEqual(saved['API_KEY'],key)
                    self.assertEqual(saved['MODEL'],BASE['MODEL'])
                    self.assertNotIn(key,output.getvalue())
                    # The helper writes UTF-8 even when the original file came from Windows PowerShell.
                    with patch.dict(os.environ,{'SEC_USER_AGENT':'','MODEL':'','API_KEY':''}):
                        self.assertEqual(check_pipeline.settings_problems(check_pipeline.read_settings(Path(folder))),[])

    def test_key_entry_rejects_stub_google_prefixes(self):
        validate=next(check for name,_,check in set_keys.KEYS if name=='API_KEY')
        for key in ('AQ.','AIza'):
            self.assertIsNotNone(validate(key))

    def test_group_reads_both_key_formats_with_lf_or_crlf(self):
        for newline in ('\n','\r\n'):
            for key in GOOGLE_KEYS:
                with tempfile.TemporaryDirectory() as folder:
                    path=Path(folder)/'.env'
                    path.write_bytes(newline.join(f'{name}={value}' for name,value in {**BASE,'API_KEY':key}.items()).encode('utf-8'))
                    with patch.dict(os.environ,{'SEC_USER_AGENT':'','MODEL':'','API_KEY':''}):
                        settings=check_pipeline.read_settings(Path(folder))
                    self.assertEqual(settings['API_KEY'],key)
                    self.assertEqual(check_pipeline.settings_problems(settings),[])

    def test_both_formats_route_to_google_with_unchanged_header_value(self):
        response=MagicMock(status_code=200)
        response.json.return_value={'candidates':[{'content':{'parts':[{'text':'{"answer":"ok"}'}]},'finishReason':'STOP'}],
                                    'usageMetadata':{'promptTokenCount':1,'candidatesTokenCount':1},
                                    'modelVersion':'gemini-made-up'}
        for key in GOOGLE_KEYS:
            with patch.object(lab03_app.anthropic,'Anthropic',side_effect=AssertionError('wrong provider')):
                model=lab03_app.Model(key,BASE['MODEL'],'medium')
            with patch.object(lab03_app.requests,'post',return_value=response) as post,contextlib.redirect_stdout(io.StringIO()):
                answer=model.ask('Synthetic role','Reply with JSON.',{})
            self.assertEqual(answer,{'answer':'ok'})
            self.assertEqual(model.provider,'google');self.assertEqual(model.model,'gemini-made-up')
            self.assertEqual(post.call_args.kwargs['headers']['x-goog-api-key'],key)
            self.assertNotIn(key,post.call_args.args[0])

    def test_check_env_reaches_google_metadata_for_both_formats(self):
        for key in GOOGLE_KEYS:
            settings={**BASE,'API_KEY':key}
            empty={name:'' for name in ('SEC_USER_AGENT','API_KEY','ANTHROPIC_API_KEY','MODEL','LSEG_APP_KEY','CLOSES_FILE','FINANCIAL_DATASETS_API_KEY')}
            response=MagicMock(status_code=200);response.__enter__.return_value=response
            output=io.StringIO()
            with patch.dict(os.environ,empty),patch.object(lab02_desk,'env_path',return_value=Path('synthetic.env')), \
                 patch.object(lab02_desk,'load_dotenv',return_value=settings), \
                 patch.object(lab03_app.requests,'get',return_value=response) as get, \
                 patch.object(lab03_app.requests,'post',side_effect=AssertionError('no generation')), \
                 patch('sys.argv',['check_env.py']),contextlib.redirect_stdout(output):
                runpy.run_path(str(ROOT/'check_env.py'),run_name='__main__')
            calls=[c for c in get.call_args_list if 'generativelanguage.googleapis.com' in c.args[0]]
            self.assertEqual(len(calls),1)
            self.assertEqual(calls[0].kwargs['headers']['x-goog-api-key'],key)
            self.assertIn('Google accepts API_KEY',output.getvalue())
            self.assertNotIn(key,output.getvalue())

    def test_public_scan_detects_both_formats_in_utf8_and_utf16_without_echoing(self):
        for key in GOOGLE_KEYS:
            for encoding in ('utf-8','utf-16'):
                with tempfile.TemporaryDirectory() as folder:
                    root=Path(folder);(root/'note.txt').write_bytes(('token: '+key).encode(encoding))
                    errors=check_public.problems(root,['note.txt'],{})
                    self.assertEqual(errors,['note.txt:1: a Google key'])
                    self.assertNotIn(key,str(errors))
