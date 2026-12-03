"""Exercise the review's HTTP contract on an isolated local server and temporary repository."""
import http.client
import json
import shutil
import subprocess
import tempfile
import threading
import time
import unittest
from http.server import ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch
from urllib.parse import quote

import page
from portable import symlink_or_skip
from error_review_evaluation import put


class ReviewPageTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.run = self.root / "runs/practice/EXM"
        self.run.mkdir(parents=True)
        put(self.run, "facts.json", {"company": "Example", "ticker": "EXM", "facts": {}})
        put(self.run, "report.md", "# Example\nPartner's check:\n")
        put(self.run, "run.log", "ValueError: <script>alert('x')</script>\n")
        for name, value in [("ROOT", self.root), ("OUTPUT", self.root / "output"), ("RUN", None), ("REVIEW_JOB", None)]:
            p = patch.object(page, name, value)
            p.start()
            self.addCleanup(p.stop)
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), page.Page)
        self.server.daemon_threads = True
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)

    def ask(self, method, path, body=None, origin=None):
        conn = http.client.HTTPConnection("127.0.0.1", self.server.server_address[1], timeout=10)
        headers = {"Content-Type": "application/json"}
        if origin:
            headers["Origin"] = origin
        conn.request(method, path, json.dumps(body) if body is not None else None, headers)
        response = conn.getresponse()
        text = response.read().decode()
        code = response.status
        conn.close()
        return code, text

    def test_saved_run_review_shows_groups_evidence_and_both_downloads(self):
        code, _ = self.ask("POST", "/review", {"folder": "runs/practice/EXM", "record_number": 1})
        self.assertEqual(code, 202)
        deadline = time.monotonic() + 5
        while time.monotonic() < deadline:
            _, text = self.ask("GET", "/review/status")
            state = json.loads(text)
            if state["done"]:
                break
            time.sleep(.02)
        self.assertFalse(state["error"])
        self.assertTrue(state["result"]["findings"])
        for kind in ("human", "ai"):
            code, text = self.ask("GET", "/review/download?kind=" + kind)
            self.assertEqual(code, 200)
            self.assertIn("## Confirmed errors", text)
            self.assertIn("## Unconfirmed errors", text)
            self.assertIn("run/run.log:1", text)
        self.assertEqual(self.ask("GET", "/review/download?kind=../../.env")[0], 404)
        _, text = self.ask("GET", "/")
        self.assertIn("Review a saved run", text)
        # Evidence uses textContent, so untrusted filing/model markup cannot execute.
        self.assertIn("p.textContent = ref.path", text)

    def test_invalid_paths_and_foreign_origin_cannot_start_review(self):
        with patch.object(page, "ReviewJob") as job:
            for path in ("../outside", ".env", "runs/live", ""):
                self.assertEqual(self.ask("POST", "/review", {"folder": path})[0], 400)
            self.assertEqual(self.ask("POST", "/review", {"folder": "runs/practice/EXM"}, "https://foreign.example")[0], 403)
            job.assert_not_called()

    def test_active_run_is_not_stopped_or_reviewed(self):
        class Active:
            done = False
        with patch.object(page, "RUN", Active()), patch.object(page, "ReviewJob") as job:
            self.assertEqual(self.ask("POST", "/review", {"folder": "runs/practice/EXM"})[0], 409)
            job.assert_not_called()

    def test_symlink_run_outside_allowed_folders_is_rejected(self):
        outside = self.root / "private"
        outside.mkdir()
        symlink_or_skip(self, self.root / "runs/practice/link", outside, is_directory=True)
        with self.assertRaises(ValueError):
            page.review_folder("runs/practice/link")

    def saved_pair(self, folder=None, label="Example, 1 (practice)"):
        folder = folder or self.run
        folder.mkdir(parents=True, exist_ok=True)
        human = folder / f"Error Documentation {label}.md"
        ai = folder / f"AI Error Prompt {label}.md"
        for path in (human, ai):
            path.write_text("# " + path.stem + "\n\n## Confirmed errors\n\n"
                            "Made-up finding <script>bad()</script>.\n\n"
                            "## Unconfirmed errors\n\nNone.\n\nEvidence: run/report.md:1\n",
                            encoding="utf-8")
        return human, ai

    def test_saved_reviews_survive_restart_and_include_nested_runs_and_revisions(self):
        old_human, _ = self.saved_pair()
        nested = self.root / "runs/practice/batch/EXM_second"
        newest, _ = self.saved_pair(nested, "Example, 1 (practice) - revision 2")
        with patch.object(page, "ReviewJob") as job:
            code, text = self.ask("GET", "/review/saved")
            self.assertEqual(code, 200)
            rows = json.loads(text)
            self.assertEqual({row["path"] for row in rows},
                             {str(p.relative_to(self.root).as_posix()) for p in (old_human, newest)})
            self.assertTrue(all(row["human"] and row["ai"] for row in rows))
            selected = quote(newest.relative_to(self.root).as_posix(), safe="")
            code, text = self.ask("GET", "/review/saved?path=" + selected)
            self.assertEqual(code, 200)
            saved = json.loads(text)
            self.assertIn("Confirmed errors", saved["html"])
            self.assertIn("Unconfirmed errors", saved["html"])
            self.assertIn("run/report.md:1", saved["html"])
            self.assertNotIn("<script>", saved["html"])
            self.assertEqual(saved["entry"]["folder"], "runs/practice/batch/EXM_second")
            job.assert_not_called()
        self.assertIsNone(page.REVIEW_JOB)

    def test_saved_downloads_need_no_current_job_and_preserve_bytes_and_times(self):
        human, ai = self.saved_pair(label="Exämple, 1 (practice)")
        for kind, path in (("human", human), ("ai", ai)):
            before = path.read_bytes(), path.stat().st_mtime_ns
            selected = quote(path.relative_to(self.root).as_posix(), safe="")
            code, text = self.ask("GET", f"/review/download?kind={kind}&path={selected}")
            self.assertEqual(code, 200)
            self.assertEqual(text.encode(), before[0])
            self.assertEqual((path.read_bytes(), path.stat().st_mtime_ns), before)

    def test_saved_reviews_show_missing_peer_without_creating_it(self):
        human, ai = self.saved_pair()
        ai.unlink()
        code, text = self.ask("GET", "/review/saved")
        self.assertEqual(code, 200)
        entry = json.loads(text)[0]
        self.assertEqual(entry["human"], human.relative_to(self.root).as_posix())
        self.assertIsNone(entry["ai"])
        self.assertFalse(ai.exists())

    def test_ai_only_live_and_legacy_reviews_are_available(self):
        for folder in (self.root / "runs/live/EXM", self.root / "output/EXM"):
            human, ai = self.saved_pair(folder)
            human.unlink()
            selected = quote(ai.relative_to(self.root).as_posix(), safe="")
            code, text = self.ask("GET", "/review/saved?path=" + selected)
            self.assertEqual(code, 200)
            entry = json.loads(text)["entry"]
            self.assertIsNone(entry["human"])
            self.assertEqual(entry["ai"], ai.relative_to(self.root).as_posix())
            self.assertEqual(self.ask("GET", "/review/download?kind=ai&path=" + selected)[0], 200)

    def test_saved_review_paths_cannot_download_other_files_or_wrong_kind(self):
        human, ai = self.saved_pair()
        for path in (".env", "README.md", "../outside.md", "runs/practice/EXM/report.md",
                     "//made-up-host.invalid/share/Error Documentation Example.md"):
            selected = quote(path, safe="")
            self.assertEqual(self.ask("GET", "/review/saved?path=" + selected)[0], 404)
            self.assertEqual(self.ask("GET", "/review/download?kind=human&path=" + selected)[0], 404)
        selected = quote(ai.relative_to(self.root).as_posix(), safe="")
        self.assertEqual(self.ask("GET", "/review/download?kind=human&path=" + selected)[0], 404)
        selected = quote(human.relative_to(self.root).as_posix(), safe="")
        self.assertEqual(self.ask("GET", "/review/download?kind=other&path=" + selected)[0], 404)
        human.unlink()
        self.assertEqual(self.ask("GET", "/review/download?kind=human&path=" + selected)[0], 404)

    def test_saved_reviews_reject_symlink_documents_and_external_run_folders(self):
        private = self.root / "private"
        human, _ = self.saved_pair(private)
        linked = self.run / human.name
        symlink_or_skip(self, linked, human)
        symlink_or_skip(self, self.root / "runs/practice/linked", private, is_directory=True)
        code, text = self.ask("GET", "/review/saved")
        self.assertEqual(code, 200)
        self.assertEqual(json.loads(text), [])
        selected = quote(linked.relative_to(self.root).as_posix(), safe="")
        self.assertEqual(self.ask("GET", "/review/download?kind=human&path=" + selected)[0], 404)


@unittest.skipUnless(shutil.which("node"), "Node is needed for the browser-state test")
class ReviewDownloadUITests(unittest.TestCase):
    def test_page_javascript_restores_downloads_and_rejects_stale_responses(self):
        script = page.PAGE.split("<script>", 1)[1].split("</script>", 1)[0].replace("__NODES__", "[]")
        harness = r"""
const assert = require('node:assert/strict');
const vm = require('node:vm');
const source = require('node:fs').readFileSync(0, 'utf8');
new vm.Script(source); // Compile the whole script that Python sends to the browser.
const elements = new Map();
function element(id) {
  if (!elements.has(id)) elements.set(id, {
    hidden: true, value: '', textContent: '', innerHTML: '', length: 1,
    append() {}, replaceChildren() { this.innerHTML = ''; },
    removeAttribute(name) { delete this[name]; }
  });
  return elements.get(id);
}
const entry = {path: 'runs/practice/batch/EXM/Error Documentation Example.md',
  folder: 'runs/practice/batch/EXM', name: 'Example',
  human: 'runs/practice/batch/EXM/Error Documentation Example.md',
  ai: 'runs/practice/batch/EXM/AI Error Prompt Example.md'};
const response = (value) => ({ok: true, json: async () => value});
const view = (value) => response({entry: value, html: '<h2>Confirmed errors</h2><h2>Unconfirmed errors</h2>'});
let handler = async (url) => url === '/review/saved' ? response([entry]) : view(entry);
const requested = [];
const context = vm.createContext({document: {querySelector: element, createElement: () => ({})},
  encodeURIComponent, fetch: (url) => { requested.push(url); return handler(url); }});
vm.runInContext("const $ = (s) => document.querySelector(s); let reviewRequest = 0;" +
  source.slice(source.indexOf('function clearReviewDownloads()'), source.indexOf('async function pollReview(')), context);
const execute = (code) => vm.runInContext(code, context);
const human = element('#review-download-human'), ai = element('#review-download-ai');
(async () => {
  await execute('savedReviews(true)'); // A fresh page opens the newest saved review.
  assert.equal(element('#review-downloads').hidden, false);
  assert.equal(human.hidden, false); assert.equal(ai.hidden, false);
  assert.equal(new URL(human.href, 'http://example.test').searchParams.get('path'), entry.human);
  assert.equal(new URL(ai.href, 'http://example.test').searchParams.get('path'), entry.ai);
  assert.equal(element('#review-folder').value, entry.folder);
  assert.match(element('#review-results').innerHTML, /Confirmed errors/);

  let release;
  handler = () => new Promise((resolve) => { release = resolve; });
  const old = execute("openSavedReview('old')");
  assert.equal(element('#review-downloads').hidden, true);
  assert.equal(human.href, undefined); assert.equal(ai.href, undefined);
  handler = async () => view({...entry, human: 'new-human', ai: null});
  await execute("openSavedReview('new')");
  assert.equal(human.hidden, false); assert.equal(ai.hidden, true);
  release(view(entry)); await old; // The older request must not restore its links.
  assert.equal(new URL(human.href, 'http://example.test').searchParams.get('path'), 'new-human');

  handler = async () => ({ok: false});
  await execute("openSavedReview('missing')");
  assert.equal(element('#review-downloads').hidden, true);
  assert.equal(human.href, undefined); assert.equal(ai.href, undefined);

  handler = () => new Promise((resolve) => { release = resolve; });
  const pending = execute("openSavedReview('pending')");
  execute('clearReviewDownloads()'); release(view(entry)); await pending;
  assert.equal(element('#review-downloads').hidden, true);

  handler = async () => response([]);
  await execute('savedReviews(true)');
  assert.equal(element('#review-downloads').hidden, true);
  assert.ok(requested.every((url) => url.startsWith('/review/saved')));
  console.log('Saved-review startup, switching, missing reports and stale responses passed.');
})().catch((error) => { console.error(error); process.exitCode = 1; });
"""
        result = subprocess.run([shutil.which("node"), "-e", harness], input=script, text=True,
                                encoding="utf-8", capture_output=True, timeout=15)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
