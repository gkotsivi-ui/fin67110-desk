"""Download only reports eligible for viewing; preserve the original Markdown bytes."""
import http.client
import json
from pathlib import Path
import tempfile
import threading
import unittest
from http.server import ThreadingHTTPServer
from unittest.mock import patch
from urllib.parse import quote

import page


class ReportDownloadTests(unittest.TestCase):
    def setUp(self):
        self.root=Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.enterContext(patch.object(page,'ROOT',self.root))
        self.enterContext(patch.object(page,'OUTPUT',self.root/'output'))
        self.server=ThreadingHTTPServer(('127.0.0.1',0),page.Page)
        self.server.daemon_threads=True
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        threading.Thread(target=self.server.serve_forever,daemon=True).start()

    def get(self,path):
        port=self.server.server_address[1]
        connection=http.client.HTTPConnection('127.0.0.1',port,timeout=5)
        try:
            connection.request('GET',path,headers={'Host':f'127.0.0.1:{port}'})
            response=connection.getresponse()
            return response.status,dict(response.getheaders()),response.read()
        finally:
            connection.close()

    def report(self,relative,text):
        path=self.root/relative;path.parent.mkdir(parents=True,exist_ok=True)
        path.write_bytes(text)
        return path

    def download(self,relative):
        return self.get('/report/download?path='+quote(relative,safe=''))

    def test_completed_group_report_download_preserves_marks_bytes_and_timestamp(self):
        text='# Example\n\n| Claim | Mark |\n|---|---|\n| Synthetic | **correct** |\n\nRésumé\n'.encode()
        path=self.report('runs/practice/EXM/final_report.md',text)
        (path.parent/'desk_run.json').write_text(json.dumps({'status':'complete','final_report':'final_report.md'}),encoding='utf-8')
        before=path.stat().st_mtime_ns
        with patch.object(page,'render',side_effect=AssertionError('download must not render')):
            status,headers,body=self.download('runs/practice/EXM/final_report.md')
        self.assertEqual(status,200);self.assertEqual(body,text)
        self.assertEqual(headers['Content-Type'],'text/markdown; charset=utf-8')
        self.assertIn('attachment;',headers['Content-Disposition'])
        self.assertIn('final_report.md',headers['Content-Disposition'])
        self.assertEqual(int(headers['Content-Length']),len(text))
        self.assertEqual(path.stat().st_mtime_ns,before)

    def test_saved_legacy_report_supports_unicode_filename(self):
        relative='output/EXM/verified_report_café.md'
        self.report(relative,b'# Saved verified report\r\n')
        status,headers,body=self.download(relative)
        self.assertEqual(status,200);self.assertEqual(body,b'# Saved verified report\r\n')
        self.assertIn('filename*=UTF-8\'\'verified_report_caf%C3%A9.md',headers['Content-Disposition'])

    def test_failed_running_or_unrecorded_final_is_not_downloadable(self):
        path=self.report('runs/practice/EXM/final_report.md',b'Unpublished draft')
        for state in [None,{'status':'running'}, {'status':'failed'},
                      {'status':'complete','final_report':'another.md'}]:
            if state is not None:(path.parent/'desk_run.json').write_text(json.dumps(state),encoding='utf-8')
            with self.subTest(state=state):
                status,headers,_=self.download('runs/practice/EXM/final_report.md')
                self.assertEqual(status,404);self.assertNotIn('Content-Disposition',headers)

    def test_joined_run_intermediate_verified_report_is_not_downloadable(self):
        path=self.report('runs/practice/EXM/verified_report.md',b'Intermediate team output')
        (path.parent/'desk_run.json').write_text(json.dumps({'status':'failed','failed_part':'worksheet'}),encoding='utf-8')
        self.assertEqual(self.download('runs/practice/EXM/verified_report.md')[0],404)

    def test_arbitrary_files_missing_paths_and_network_paths_are_rejected(self):
        self.report('README.md',b'Private repository text')
        self.report('.env',b'SYNTHETIC_SECRET=not-a-real-key')
        for relative in ['README.md','.env','../outside.md','runs/practice/EXM/missing.md',
                         '//made-up-host.invalid/share/verified_report.md']:
            with self.subTest(relative=relative):
                status,headers,_=self.download(relative)
                self.assertEqual(status,404);self.assertNotIn('Content-Disposition',headers)
        self.assertEqual(self.get('/report/download')[0],404)

    def test_unreadable_report_returns_a_clear_error(self):
        self.report('output/EXM/verified_report.md',b'# Saved report')
        with patch.object(Path,'read_bytes',side_effect=PermissionError('synthetic error')):
            status,_,body=self.download('output/EXM/verified_report.md')
        self.assertEqual(status,404)
        self.assertEqual(json.loads(body),{'error':'That report is unavailable.'})
