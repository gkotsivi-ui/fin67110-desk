"""One UI request starts research and a saved-run review; no provider or research request is made here."""
import http.client
import contextlib
import io
import json
import shutil
import subprocess
import tempfile
import threading
import time
import unittest
from datetime import datetime, timezone
from http.server import ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch

import page
import desk_error_review
from desk_error_review import review_run, snapshot
from error_review_evaluation import put


class AutoReviewTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.enterContext(patch.object(desk_error_review, "ROOT", self.root))
        for name, value in (("ROOT", self.root), ("OUTPUT", self.root / "output"),
                            ("RUN", None), ("REVIEW_JOB", None)):
            self.enterContext(patch.object(page, name, value))
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), page.Page)
        self.server.daemon_threads = True
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def ask(self, method, route, body=None):
        conn = http.client.HTTPConnection("127.0.0.1", self.server.server_address[1], timeout=10)
        conn.request(method, route, json.dumps(body) if body is not None else None,
                     {"Content-Type": "application/json"})
        response = conn.getresponse()
        raw = response.read().decode("utf-8")
        conn.close()
        return response.status, json.loads(raw) if response.getheader("Content-Type", "").startswith("application/json") else raw

    def run_folder(self, name="EXM", status="complete", live=False):
        folder = self.root / "runs" / ("live" if live else "practice") / name
        folder.mkdir(parents=True)
        put(folder, "facts.json", {"company": "Example", "ticker": "EXM", "facts": {}})
        put(folder, "desk_run.json", {"status": status, "selector": "EXM", "ticker": "EXM",
                                      "started_at": datetime.now(timezone.utc).isoformat(),
                                      "final_report": "final_report.md"})
        put(folder, "view.json", {"direction": "not computed", "time": "2026-01-01T12:00:00+00:00"})
        if status == "complete":
            put(folder, "final_report.md", "# Made-up complete report\n")
        return folder

    def process(self, folder, code=0):
        lines = [f"Final report: {folder / 'final_report.md'}\n"] if code == 0 else [
            "Error: a synthetic stage failed\n", f"Saved run: {folder}\n"]
        class Process:
            stdout = iter(lines)
            def wait(self):
                return code
        return Process()

    def wait_for_review(self):
        deadline = time.monotonic() + 5
        while time.monotonic() < deadline:
            _, state = self.ask("GET", "/review/status")
            if state.get("done") and (state.get("result") or state.get("error")):
                return state
            time.sleep(.01)
        self.fail("A single Run request never produced the review reports.")

    def test_one_run_request_creates_both_reports_without_browser_polling(self):
        folder = self.run_folder()
        before = snapshot(folder)
        with patch.object(page.subprocess, "Popen", return_value=self.process(folder)), \
                patch("desk_error_review.configured_model", side_effect=AssertionError("model disabled")):
            status, _ = self.ask("POST", "/run", {"ticker": "EXM", "review_model": False})
            self.assertEqual(status, 200)
            state = self.wait_for_review()
        self.assertFalse(state["error"])
        self.assertEqual(page.RUN.code, 0)
        for kind in ("human", "ai"):
            self.assertEqual(self.ask("GET", "/review/download?kind=" + kind)[0], 200)
        self.assertEqual(snapshot(folder), before)

    def test_failed_run_is_reviewed_without_restarting_research(self):
        folder = self.run_folder(status="failed")
        before = snapshot(folder)
        with patch.object(page.subprocess, "Popen", return_value=self.process(folder, 1)) as process:
            self.ask("POST", "/run", {"ticker": "EXM", "review_model": False})
            state = self.wait_for_review()
        process.assert_called_once()
        self.assertEqual(page.RUN.code, 1)
        self.assertEqual(state["result"]["metadata"]["outcome"], "stopped")
        self.assertEqual(snapshot(folder), before)

    def test_model_failure_still_creates_reports_and_discloses_incomplete_review(self):
        folder = self.run_folder()
        with patch.object(page.subprocess, "Popen", return_value=self.process(folder)), \
                patch("desk_error_review.configured_model", side_effect=ValueError("SYNTHETIC_PRIVATE_DETAIL")):
            self.ask("POST", "/run", {"ticker": "EXM"})
            state = self.wait_for_review()
        self.assertTrue(state["warning"])
        self.assertNotIn("SYNTHETIC_PRIVATE_DETAIL", json.dumps(state))
        self.assertTrue(any("Model review unavailable" in line for line in state["result"]["limits"]))
        self.assertTrue(all(Path(state["result"]["outputs"][kind]).exists() for kind in ("human", "ai")))

    def test_model_review_is_enabled_by_default(self):
        folder = self.run_folder()
        class Model:
            model = "synthetic-review-model"
            exchanges = []
            def ask(self, *args):
                return {"findings": []}
        with patch.object(page.subprocess, "Popen", return_value=self.process(folder)), \
                patch("desk_error_review.configured_model", return_value=Model()) as configured:
            self.ask("POST", "/run", {"ticker": "EXM"})
            state = self.wait_for_review()
        configured.assert_called_once()
        self.assertEqual(state["result"]["metadata"]["model"], "synthetic-review-model")

    def test_provider_call_failure_preserves_code_findings_in_both_reports(self):
        folder = self.run_folder()
        put(folder, "run.log", "TypeError: a synthetic role input failed\n")
        class Model:
            model = "synthetic-review-model"
            exchanges = []
            def ask(self, *args):
                raise RuntimeError("SYNTHETIC_PRIVATE_DETAIL")
        with patch.object(page.subprocess, "Popen", return_value=self.process(folder)), \
                patch("desk_error_review.configured_model", return_value=Model()):
            self.ask("POST", "/run", {"ticker": "EXM"})
            state = self.wait_for_review()
        self.assertTrue(state["warning"])
        self.assertFalse(state["error"])
        self.assertTrue(any(f["rule"] == "runtime" for f in state["result"]["findings"]))
        self.assertNotIn("SYNTHETIC_PRIVATE_DETAIL", json.dumps(state))
        self.assertEqual(page.RUN.code, 0)

    def test_review_publication_error_does_not_change_successful_research_result(self):
        folder = self.run_folder()
        before = snapshot(folder)
        with patch.object(page.subprocess, "Popen", return_value=self.process(folder)), \
                patch("desk_error_review.write_reports", side_effect=PermissionError("SYNTHETIC_PRIVATE_DETAIL")):
            self.ask("POST", "/run", {"ticker": "EXM", "review_model": False})
            state = self.wait_for_review()
        self.assertTrue(state["error"])
        self.assertIsNone(state["result"])
        self.assertNotIn("SYNTHETIC_PRIVATE_DETAIL", json.dumps(state))
        self.assertEqual(page.RUN.code, 0)
        self.assertEqual(snapshot(folder), before)

    def test_terminated_incomplete_run_keeps_its_saved_status_and_view(self):
        folder = self.run_folder(status="running")
        before = snapshot(folder)
        stopped = self.process(folder, -15)
        stopped.stdout = iter([f"Saved run: {folder}\n", "Part starting: team\n"])
        with patch.object(page.subprocess, "Popen", return_value=stopped) as process:
            self.ask("POST", "/run", {"ticker": "EXM", "review_model": False})
            state = self.wait_for_review()
        process.assert_called_once()
        self.assertEqual(page.RUN.code, -15)
        self.assertEqual(state["result"]["metadata"]["outcome"], "incomplete")
        self.assertNotEqual(state["result"]["metadata"]["run_time"], "Unknown")
        self.assertEqual(json.loads((folder / "desk_run.json").read_text(encoding="utf-8"))["status"], "running")
        self.assertEqual(snapshot(folder), before)

    def test_desk_announces_its_folder_before_any_stage_can_be_stopped(self):
        import desk
        folder = self.run_folder()
        out = io.StringIO()
        class Runner:
            run = folder
            def execute(inner):
                self.assertIn("Saved run: " + str(folder), out.getvalue())
        with patch.object(desk, "DeskRun", return_value=Runner()), contextlib.redirect_stdout(out):
            self.assertEqual(desk.main(["EXM"]), 0)

    def test_manual_and_new_research_requests_wait_for_automatic_review(self):
        folder = self.run_folder()
        started, release = threading.Event(), threading.Event()
        self.addCleanup(release.set)
        class Model:
            model = "synthetic-review-model"
            exchanges = []
            def ask(self, *args):
                started.set()
                if not release.wait(5):
                    raise RuntimeError("synthetic timeout")
                return {"findings": []}
        with patch.object(page.subprocess, "Popen", return_value=self.process(folder)), \
                patch("desk_error_review.configured_model", return_value=Model()):
            self.ask("POST", "/run", {"ticker": "EXM"})
            self.assertTrue(started.wait(2))
            _, status = self.ask("GET", "/status")
            self.assertFalse(status["running"])
            self.assertTrue(status["review_running"])
            self.assertEqual(self.ask("POST", "/run", {"ticker": "EXM"})[0], 409)
            self.assertEqual(self.ask("POST", "/review", {"folder": "runs/practice/EXM"})[0], 409)
            release.set()
            self.wait_for_review()

    def test_existing_record_number_is_preserved_and_revision_is_appended(self):
        folder = self.run_folder()
        existing = review_run(folder, self.root / "runs/live", 7, True, self.root)
        original = {Path(p): Path(p).read_bytes() for p in existing["outputs"].values()}
        with patch.object(page.subprocess, "Popen", return_value=self.process(folder)):
            self.ask("POST", "/run", {"ticker": "EXM", "review_model": False})
            state = self.wait_for_review()
        self.assertEqual(state["result"]["metadata"]["record_number"], 7)
        self.assertEqual(state["result"]["revision"], 2)
        self.assertTrue(all(path.read_bytes() == raw for path, raw in original.items()))

    def test_new_live_record_uses_next_live_number(self):
        first = self.run_folder("EARLIER", live=True)
        review_run(first, self.root / "runs/live", 4, False, self.root)
        folder = self.run_folder("NEW", live=True)
        with patch.object(page.subprocess, "Popen", return_value=self.process(folder)):
            self.ask("POST", "/run", {"ticker": "EXM", "live": True, "review_model": False})
            state = self.wait_for_review()
        self.assertEqual(state["result"]["metadata"]["record_number"], 5)
        self.assertEqual(state["result"]["metadata"]["record_type"], "live")

    def test_record_number_uses_existing_ai_prompt_when_human_report_is_missing(self):
        folder = self.run_folder()
        put(folder, "AI Error Prompt Example, 9 (practice).md", "# Prior AI review\n")
        self.assertEqual(page.review_number(folder), 9)

    def test_conflicting_local_record_numbers_are_not_reassigned(self):
        folder = self.run_folder()
        put(folder, "AI Error Prompt Example, 9 (practice).md", "# Prior AI review\n")
        put(folder, "Error Documentation Example, 10 (practice).md", "# Conflicting prior review\n")
        with self.assertRaises(ValueError):
            page.review_number(folder)

    def test_missing_run_folder_reports_review_failure_without_using_an_old_run(self):
        class Process:
            stdout = iter(["Error: synthetic preflight failure\n"])
            def wait(self):
                return 1
        with patch.object(page.subprocess, "Popen", return_value=Process()):
            self.ask("POST", "/run", {"ticker": "EXM", "review_model": False})
            deadline = time.monotonic() + 2
            while not page.RUN.done and time.monotonic() < deadline:
                time.sleep(.01)
        _, status = self.ask("GET", "/status")
        self.assertTrue(status["review_error"])
        self.assertIsNone(page.REVIEW_JOB)
        self.assertFalse(list(self.root.rglob("Error Documentation *.md")))

    def test_review_model_option_must_be_boolean(self):
        with patch.object(page, "Run") as run:
            self.assertEqual(self.ask("POST", "/run", {"ticker": "EXM", "review_model": "false"})[0], 400)
            run.assert_not_called()


@unittest.skipUnless(shutil.which("node"), "Node is needed for the browser-state test")
class AutoReviewBrowserTests(unittest.TestCase):
    def test_single_run_transition_progress_downloads_fallback_and_refresh(self):
        script = page.PAGE.split("<script>", 1)[1].split("</script>", 1)[0].replace("__NODES__", "[]")
        harness = r"""
const assert = require('node:assert/strict');
const vm = require('node:vm');
const source = require('node:fs').readFileSync(0, 'utf8');
new vm.Script(source);
const elements = new Map(), timers = [], requests = [];
function element(id) {
  if (!elements.has(id)) elements.set(id, {
    hidden: true, disabled: false, value: '', textContent: '', innerHTML: '', style: {}, length: 1,
    append() {}, replaceChildren() { this.innerHTML = ''; },
    removeAttribute(name) { delete this[name]; }
  });
  return elements.get(id);
}
const entry = {path: 'runs/practice/EXM/Error Documentation Example, 1.md',
  human: 'runs/practice/EXM/Error Documentation Example, 1.md',
  ai: 'runs/practice/EXM/AI Error Prompt Example, 1.md', name: 'Example, 1', folder: 'runs/practice/EXM'};
const result = {outputs: {human: entry.human, ai: entry.ai}, findings: [], limits: [], metadata: {model: 'fake'}};
let status = {done: false}, bootStatus = {}, activeSource;
class EventSource {
  constructor() { this.handlers = {}; activeSource = this; }
  addEventListener(name, handler) { this.handlers[name] = handler; }
  close() {}
}
const context = vm.createContext({EventSource, encodeURIComponent,
  document: {querySelector: element, querySelectorAll: () => [], createElement: () => ({})},
  setTimeout: (callback) => { timers.push(callback); return 1; },
  fetch: async (url, options) => {
    requests.push({url, method: options?.method || 'GET'});
    const value = url === '/review/status' ? status : url === '/status' ? bootStatus : [entry];
    return {ok: true, json: async () => value};
  },
  reached() {}, showReview() {}, graph() {}, setup() {}, saved: async () => {},
  say(text) { element('#message').textContent = text; },
  showReport(path) { const link = element('#download-report'); link.hidden = false; link.href = path; }
});
const functions = source.slice(source.indexOf('function busy('), source.indexOf('function clearReportDownload('))
  + source.slice(source.indexOf('function reviewBusy('), source.indexOf("$('#review-saved').addEventListener("));
vm.runInContext("const $ = (s) => document.querySelector(s); let source = null; let reviewRequest = 0;" + functions, context);
const execute = (code) => vm.runInContext(code, context);
const flush = () => new Promise((resolve) => setImmediate(resolve));
async function ended(code) {
  execute('listen()');
  await activeSource.handlers.done({data: JSON.stringify({code,
    verified: code === 0 ? 'runs/practice/EXM/final_report.md' : '', review_started: true})});
  await flush();
}
(async () => {
  await ended(0);
  assert.equal(element('#run-button').disabled, true);
  assert.equal(element('#stop').disabled, true);
  assert.equal(element('#review-start').disabled, true);
  assert.equal(element('#review-downloads').hidden, true);
  assert.equal(element('#download-report').hidden, false);
  assert.match(element('#message').textContent, /reviewing the saved run/);
  status = {done: true, error: '', warning: '', result};
  await timers.shift()(); await flush();
  assert.equal(element('#run-button').disabled, false);
  assert.equal(element('#review-downloads').hidden, false);
  for (const kind of ['human', 'ai']) {
    assert.equal(new URL(element('#review-download-' + kind).href, 'http://example.test').searchParams.get('path'), entry[kind]);
  }

  element('#download-report').hidden = true;
  await ended(1);
  assert.match(element('#message').textContent, /Research stopped/);
  assert.equal(element('#review-downloads').hidden, false);
  assert.equal(element('#download-report').hidden, true);

  status = {done: true, error: '', warning: 'Model review unavailable; reports contain code checks only.', result};
  await ended(0);
  assert.match(element('#message').textContent, /code checks only/);
  assert.equal(element('#review-downloads').hidden, false);

  status = {done: true, error: 'Review stopped (PermissionError).', warning: '', result: null};
  await ended(0);
  assert.match(element('#message').textContent, /Research completed.*Error review failed/);
  assert.equal(element('#review-downloads').hidden, true);
  assert.equal(element('#download-report').hidden, false);

  // Refresh while the server is still reviewing: resume status polling, never start another review.
  status = {done: false};
  bootStatus = {running: false, review_started: true, review_running: true, code: 0};
  await execute(source.slice(source.lastIndexOf('(async () => {'))); await flush();
  assert.equal(element('#run-button').disabled, true);
  status = {done: true, error: '', warning: '', result};
  await timers.shift()(); await flush();
  assert.equal(element('#review-downloads').hidden, false);
  assert.ok(requests.every((request) => request.method === 'GET'));
  console.log('Automatic review progress, downloads, failure, fallback and refresh passed.');
})().catch((error) => { console.error(error); process.exitCode = 1; });
"""
        completed = subprocess.run([shutil.which("node"), "-e", harness], input=script, text=True,
                                   encoding="utf-8", capture_output=True, timeout=15)
        self.assertEqual(completed.returncode, 0, completed.stdout + completed.stderr)
