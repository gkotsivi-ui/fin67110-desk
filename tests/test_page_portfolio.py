"""The page's portfolio check (page.py): its routes, one job at a time beside the desk run and the error review, its
refusals, what it says about an error, and the panel's script.

Every run, ticker, holding, amount and limit here is made up (test_portfolio_fit's made-up run, company ZZZZ-A). The
end-to-end test holds only the run's own company, whose SEC answer the run saved, so it needs no SEC request; a
request would be counted and fail it. No desk run and no error review starts here: both are replaced by stubs that
fail the test when called.
"""
import contextlib
from datetime import datetime
import http.client
from http.server import ThreadingHTTPServer
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import threading
import time
import unittest
from unittest.mock import MagicMock, patch
from urllib.parse import quote

import requests

import page
import portfolio_fit
from test_portfolio_fit import LIMITS, MARKER, RUN as RUN_NAME, make_run

FOLDER = "runs/practice/" + RUN_NAME
TABLE = "ticker,value\nZZZZ-A,10000\n"  # the run's own company: its SEC answer is saved in the run
NOW = datetime.fromisoformat("2026-12-08T10:00:00-05:00")
FIELDS = ("#run-holdings", "#run-cash", "#run-as-of", "#portfolio-holdings", "#portfolio-cash", "#portfolio-as-of")


class Fixed(datetime):
    """The page's clock, fixed for these tests."""

    @classmethod
    def now(cls, tz=None):
        return NOW


class Going:
    """A desk run, error review or portfolio check that has not ended."""
    done = False


class PageTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        for name, value in (("ROOT", self.root), ("OUTPUT", self.root / "output"), ("RUN", None),
                            ("REVIEW_JOB", None), ("PORTFOLIO_JOB", None), ("datetime", Fixed)):
            self.enterContext(patch.object(page, name, value))
        self.desk = self.enterContext(patch.object(page, "Run", MagicMock(side_effect=AssertionError("no desk run here"))))
        self.review = self.enterContext(patch.object(page, "ReviewJob", MagicMock(side_effect=AssertionError("no review here"))))
        # Any SEC request is counted and refused.
        self.requests = []
        def refused(*args, **kwargs):
            self.requests.append(args[2] if len(args) > 2 else kwargs.get("url"))
            raise RuntimeError("no SEC request in this test")
        self.enterContext(patch.object(requests.Session, "request", refused))
        self.enterContext(patch.dict(os.environ, {"SEC_USER_AGENT": ""}))
        self.run = make_run(self.root, kind="practice")
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), page.Page)
        self.server.daemon_threads = True
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def ask(self, method, route, body=None, headers=None, raw=None):
        conn = http.client.HTTPConnection("127.0.0.1", self.server.server_address[1], timeout=10)
        data = raw if raw is not None else json.dumps(body).encode("utf-8") if body is not None else None
        conn.request(method, route, data, {"Content-Type": "application/json", **(headers or {})})
        response = conn.getresponse()
        answer = response.read()
        conn.close()
        if response.getheader("Content-Type", "").startswith("application/json"):
            answer = json.loads(answer)
        return response.status, answer, response

    def given(self, **changes):
        return {"folder": FOLDER, "holdings": TABLE, "cash": "90000", "as_of": "2026-12-01", **changes}

    def wait(self):
        """The job's status once it has ended. The test waits on the job itself, not over a socket: the check that
        ends a job runs inside desk_sources.no_fetch(), which refuses every connection this process opens."""
        deadline = time.monotonic() + 30
        while time.monotonic() < deadline:
            job = page.PORTFOLIO_JOB
            if job is not None and job.done:
                return self.ask("GET", "/portfolio/status")[1]
            time.sleep(.02)
        self.fail("The portfolio check never ended.")

    def results(self):
        return self.root / "runs" / "portfolio" / "practice" / RUN_NAME


class TheCheck(PageTests):
    def test_a_check_is_saved_checked_listed_shown_and_downloaded(self):
        (self.root / "portfolio-limits.md").write_text(LIMITS, encoding="utf-8")
        status, answer, _ = self.ask("POST", "/portfolio", self.given())
        self.assertEqual(status, 202, answer)
        state = self.wait()
        self.assertEqual(state, {"job": answer["job"], "done": True, "error": "", "folder": FOLDER, "name": "fit 1.md"})
        self.assertEqual(self.requests, [])
        self.assertIsNone(page.PORTFOLIO_JOB.given)  # the job keeps no holdings once it has ended
        saved = json.loads((self.results() / "fit 1.json").read_text(encoding="utf-8"))
        self.assertGreater(saved["row"], 0)
        self.assertEqual(saved["sec"], [])

        status, listed, _ = self.ask("GET", "/portfolio/saved?folder=" + quote(FOLDER, safe=""))
        self.assertEqual((status, listed), (200, [{"name": "fit 1.md",
                                                   "label": f"Check 1: row {saved['row']}, holdings as of 2026-12-01"}]))
        query = "?folder=" + quote(FOLDER, safe="") + "&name=" + quote("fit 1.md", safe="")
        status, shown, _ = self.ask("GET", "/portfolio/saved" + query)
        self.assertEqual(status, 200)
        self.assertIn("Portfolio check: Made Up Stores", shown["html"])
        self.assertIn("For your portfolio:", shown["html"])
        status, body, response = self.ask("GET", "/portfolio/download" + query)
        self.assertEqual(status, 200)
        self.assertEqual(body, (self.results() / "fit 1.md").read_bytes())
        self.assertTrue(response.getheader("Content-Disposition").startswith("attachment;"))
        self.assertEqual(response.getheader("X-Content-Type-Options"), "nosniff")

    def test_without_the_team_limits_file_the_check_is_not_computed_and_still_saved(self):
        status, answer, _ = self.ask("POST", "/portfolio", self.given())
        self.assertEqual(status, 202, answer)
        self.assertEqual(self.wait()["name"], "fit 1.md")
        text = (self.results() / "fit 1.md").read_text(encoding="utf-8")
        self.assertIn("For your portfolio: Not computed: the limits file is missing", text)
        self.assertEqual(self.requests, [])

    def test_a_refused_table_names_its_row_column_and_rule_and_starts_nothing(self):
        cases = [("ticker,value\nZZZA,24680\nZZZB,minus 13579\n", "0", "2026-12-01",
                  "row 2, column value: a value must be dollars above $0"),
                 (TABLE, "0", "2026-12-09", "the as-of date must be on or before today"),
                 (TABLE, "minus 13579", "2026-12-01", "cash must be dollars, $0 or more"),
                 ("ticker,value\n", "", "2026-12-01", "there are no holdings and no cash")]
        for holdings, cash, as_of, error in cases:
            with self.subTest(error=error):
                status, answer, _ = self.ask("POST", "/portfolio", self.given(holdings=holdings, cash=cash, as_of=as_of))
                self.assertEqual((status, answer), (400, {"error": error}))
        self.assertIsNone(page.PORTFOLIO_JOB)
        self.assertFalse((self.root / "runs" / "portfolio").exists())

    def test_only_a_finished_runs_folder_is_accepted(self):
        (self.root / "output" / "made-up").mkdir(parents=True)
        asked = self.enterContext(patch.object(portfolio_fit, "run_folder", wraps=portfolio_fit.run_folder))
        for folder in ("output/made-up", "runs/practice", FOLDER + "/sources", "runs/practice/missing", "../outside",
                       "", "runs/practice/made\x00up", "\\\\made-up-host\\share\\runs\\practice\\" + RUN_NAME,
                       "//made-up-host/share/runs/practice/x"):
            with self.subTest(folder=folder):
                status, answer, _ = self.ask("POST", "/portfolio", self.given(folder=folder))
                self.assertEqual((status, answer), (400, {"error": page.PORTFOLIO_FOLDER}))
        # A path that names another computer is refused by its text, before the file system is asked about it.
        self.assertFalse(any("made-up-host" in str(call.args[1]) for call in asked.call_args_list))
        self.assertIsNone(page.PORTFOLIO_JOB)

    def test_a_body_that_is_not_four_texts_is_refused_and_a_long_one_says_so(self):
        for raw in (b"not json", b"[1, 2]", json.dumps(self.given(holdings=["ZZZA"])).encode(),
                    json.dumps({"folder": FOLDER, "holdings": TABLE}).encode()):
            with self.subTest(raw=raw[:30]):
                status, answer, _ = self.ask("POST", "/portfolio", raw=raw)
                self.assertEqual((status, answer), (400, {"error": page.PORTFOLIO_SEND}))
        long = self.given(holdings="ticker,value\n" + "ZZZA,1\n" * 3000)
        status, answer, _ = self.ask("POST", "/portfolio", long)
        self.assertEqual((status, answer), (413, {"error": page.PORTFOLIO_TOO_LONG}))
        self.assertIsNone(page.PORTFOLIO_JOB)

    def test_one_job_at_a_time_beside_the_desk_run_and_the_error_review(self):
        for name in ("RUN", "REVIEW_JOB", "PORTFOLIO_JOB"):
            with self.subTest(active=name), patch.object(page, name, Going()):
                status, answer, _ = self.ask("POST", "/portfolio", self.given())
                self.assertEqual((status, answer), (409, {"error": page.PORTFOLIO_WAIT}))
        with patch.object(page, "PORTFOLIO_JOB", Going()):
            status, answer, _ = self.ask("POST", "/run", {"ticker": "ZZZQ"})
            self.assertEqual((status, answer), (409, {"error": page.PORTFOLIO_ACTIVE}))
            status, answer, _ = self.ask("POST", "/review", {"folder": FOLDER})
            self.assertEqual((status, answer), (409, {"error": page.PORTFOLIO_ACTIVE}))
        self.desk.assert_not_called()
        self.review.assert_not_called()
        self.assertFalse((self.root / "runs" / "portfolio").exists())

    def test_another_website_cannot_send_holdings_or_read_results(self):
        for headers in ({"Origin": "http://made-up-site.invalid"}, {"Sec-Fetch-Site": "cross-site"}):
            with self.subTest(headers=headers):
                self.assertEqual(self.ask("POST", "/portfolio", self.given(), headers)[0], 403)
                for route in ("/portfolio/status", "/portfolio/saved?folder=" + quote(FOLDER, safe=""),
                              "/portfolio/download?folder=x&name=fit%201.md"):
                    self.assertEqual(self.ask("GET", route, headers=headers)[0], 403, route)
        status, answer, _ = self.ask("POST", "/portfolio", self.given(), {"Content-Type": "text/plain"})
        self.assertEqual((status, answer), (415, {"error": "Send JSON."}))
        self.assertIsNone(page.PORTFOLIO_JOB)


class SavedResults(PageTests):
    def setUp(self):
        super().setUp()
        where = self.results()
        where.mkdir(parents=True)
        files = {"fit 1.md": "# Made-up check\n\n<script>made-up</script>\n", "fit 1.json": {"row": 3, "as_of": "2026-12-01"},
                 "fit 2.md": "# Made-up check\n", "fit 2.json": {"row": 0, "as_of": "2026-12-02"},
                 "fit 10.md": "# Made-up check\n", "fit 10.json": "not json",
                 "fit 3 rejected.md": "# Made-up\n", "input 1.json": {"holdings": TABLE}, "limits 1.md": "made up\n"}
        for name, value in files.items():
            (where / name).write_bytes((value if isinstance(value, str) else json.dumps(value)).encode("utf-8"))

    def test_the_list_holds_the_checked_results_newest_first(self):
        status, listed, _ = self.ask("GET", "/portfolio/saved?folder=" + quote(FOLDER, safe=""))
        self.assertEqual(status, 200)
        self.assertEqual(listed, [{"name": "fit 10.md", "label": "Check 10"},
                                  {"name": "fit 2.md", "label": "Check 2: not computed, holdings as of 2026-12-02"},
                                  {"name": "fit 1.md", "label": "Check 1: row 3, holdings as of 2026-12-01"}])
        for folder in ("output/made-up", "../outside", "\\\\made-up-host\\share", ""):
            with self.subTest(folder=folder):
                self.assertEqual(self.ask("GET", "/portfolio/saved?folder=" + quote(folder, safe=""))[1], [])

    def test_only_a_checked_result_is_shown_or_downloaded_and_its_text_is_escaped(self):
        for name in ("input 1.json", "limits 1.md", "fit 1.json", "fit 3 rejected.md", "../../../fit 1.md",
                     "fit 01.md", "fit 4.md"):
            for route in ("/portfolio/saved", "/portfolio/download"):
                with self.subTest(name=name, route=route):
                    query = "?folder=" + quote(FOLDER, safe="") + "&name=" + quote(name, safe="")
                    status, answer, _ = self.ask("GET", route + query)
                    self.assertEqual((status, answer), (404, {"error": "That saved check is unavailable."}))
        status, shown, _ = self.ask("GET", "/portfolio/saved?folder=" + quote(FOLDER, safe="") + "&name=fit%201.md")
        self.assertEqual(status, 200)
        self.assertIn("&lt;script&gt;made-up&lt;/script&gt;", shown["html"])
        self.assertNotIn("<script>", shown["html"])


class WhatThePageSays(PageTests):
    def test_an_error_is_told_by_its_type_and_the_job_keeps_no_holdings(self):
        # An SEC error's text holds an address that names a holding: it never reaches the page or a terminal.
        failure = ConnectionError(f"{MARKER} https://data.sec.gov/submissions/CIK0000999991.json")
        out, err = io.StringIO(), io.StringIO()
        with patch.object(portfolio_fit, "fit", side_effect=failure), \
                contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            status, answer, _ = self.ask("POST", "/portfolio", self.given(holdings="ticker,value\nZZZA,24680\n"))
            self.assertEqual(status, 202, answer)
            state = self.wait()
        self.assertEqual(state["error"], "The portfolio check stopped.")
        for text in (json.dumps(state), out.getvalue(), err.getvalue()):
            for secret in (MARKER, "CIK", "24680", "ZZZA"):
                self.assertNotIn(secret, text)
        self.assertIsNone(page.PORTFOLIO_JOB.given)

    def test_a_refusal_the_lock_and_a_missing_user_agent_are_told_in_words(self):
        self.assertEqual(page.portfolio_error(portfolio_fit.Refused("a made-up rule", 3, "value")),
                         "row 3, column value: a made-up rule")
        self.assertEqual(page.portfolio_error(portfolio_fit.Busy(portfolio_fit.BUSY)), portfolio_fit.BUSY)
        self.assertEqual(page.portfolio_error(portfolio_fit.MissingUserAgent()), page.PORTFOLIO_NO_AGENT)
        self.assertEqual(page.portfolio_error(ValueError(MARKER)), "The portfolio check stopped.")

    def test_the_lock_of_another_check_is_told(self):
        (self.root / "runs" / "portfolio").mkdir(parents=True)
        (self.root / "runs" / "portfolio" / ".lock").write_bytes(b"")
        self.assertEqual(self.ask("POST", "/portfolio", self.given())[0], 202)
        self.assertEqual(self.wait()["error"], portfolio_fit.BUSY)

    def test_a_holding_that_needs_sec_without_a_user_agent_is_told_how_to_fix_it(self):
        (self.root / "portfolio-limits.md").write_text(LIMITS, encoding="utf-8")
        self.assertEqual(self.ask("POST", "/portfolio", self.given(holdings="ticker,value\nZZZB,24680\n"))[0], 202)
        self.assertEqual(self.wait()["error"], page.PORTFOLIO_NO_AGENT)
        self.assertEqual(self.requests, [])

    def test_a_route_that_fails_answers_in_words_and_prints_nothing(self):
        err = io.StringIO()
        with patch.object(page, "portfolio_saved", side_effect=OSError(f"{MARKER} holdings 24680")), \
                contextlib.redirect_stderr(err):
            status, answer, _ = self.ask("GET", "/portfolio/saved?folder=" + quote(FOLDER, safe=""))
        self.assertEqual((status, answer), (500, {"error": "The portfolio check could not answer."}))
        self.assertEqual(err.getvalue(), "")

    def test_the_status_says_nothing_of_the_holdings(self):
        self.assertEqual(self.ask("GET", "/portfolio/status")[1],
                         {"job": 0, "done": True, "error": "", "folder": "", "name": ""})


class ThePanel(unittest.TestCase):
    def setUp(self):
        self.script = page.PAGE.split("<script>", 1)[1].split("</script>", 1)[0].replace("__NODES__", "[]")

    def test_the_forms_keep_no_history_and_the_script_no_storage(self):
        for form in ('<form id="form" autocomplete="off">', '<form id="portfolio-form" autocomplete="off">'):
            self.assertIn(form, page.PAGE)
        # A field without a name is never part of a form's own submission: only the script sends these.
        for field in FIELDS:
            at = page.PAGE.index(f'id="{field[1:]}"')
            tag = page.PAGE[page.PAGE.rindex("<", 0, at):page.PAGE.index(">", at)]
            self.assertTrue(tag.startswith(("<input", "<textarea")), tag)
            self.assertNotIn(" name=", tag, field)
        for needle in ("localStorage", "sessionStorage", "document.cookie", "pushState", "replaceState", "location.", "indexedDB"):
            self.assertNotIn(needle, self.script)

    @unittest.skipUnless(shutil.which("node"), "Node is needed for the page-script test")
    def test_the_panel_sends_checks_and_the_run_never_carries_the_holdings(self):
        harness = r"""
const assert = require('node:assert/strict');
const vm = require('node:vm');
const source = require('node:fs').readFileSync(0, 'utf8');
new vm.Script(source);
const FIELDS = ['#run-holdings', '#run-cash', '#run-as-of', '#portfolio-holdings', '#portfolio-cash', '#portfolio-as-of'];
const elements = new Map(), timers = [], requests = [], queues = {}, unexpected = [];
function element(id) {
  if (!elements.has(id)) elements.set(id, {
    hidden: true, disabled: false, value: '', textContent: '', innerHTML: '', className: '', checked: false, style: {},
    options: [], handlers: {},
    get length() { return 1 + this.options.length; }, set length(n) { this.options.length = Math.max(0, n - 1); },
    addEventListener(name, handler) { this.handlers[name] = handler; },
    removeAttribute(name) { delete this[name]; },
    replaceChildren() { this.innerHTML = ''; },
    append(child) { this.options.push(child); }
  });
  return elements.get(id);
}
function answer(key, ...values) { (queues[key] ||= []).push(...values); }
const context = vm.createContext({Blob, encodeURIComponent,
  document: {querySelector: element, querySelectorAll: () => [], createElement: () => ({})},
  setTimeout: (callback) => { timers.push(callback); return timers.length; },
  fetch: async (url, options = {}) => {
    const method = options.method || 'GET';
    requests.push({url, method, body: options.body});
    const key = method + ' ' + url.split('?')[0] + (url.includes('&name=') ? ' one' : '');
    if (!queues[key] || !queues[key].length) { unexpected.push(method + ' ' + url); throw new Error('unexpected request'); }
    const [status, value] = queues[key].shift();
    return {ok: status >= 200 && status < 300, status, json: async () => value};
  }});
const prelude = "const $ = (s) => document.querySelector(s); let source = null; let active = null;"
  + "class EventSource { constructor() { this.handlers = {}; active = this; }"
  + " addEventListener(name, handler) { (this.handlers[name] ||= []).push(handler); } close() {} }"
  + "function say(text) { $('#message').textContent = text; } function graph() {} function clearReportDownload() {}"
  + "function hideSummary() {} function clearReviewDownloads() {} function reviewBusy() {}"
  + "function placeRun() {} function showStop() {}"  // the form also moves the run panel and hides the stop note
  + "function listen() { source = new EventSource('/events'); }";
for (const id of FIELDS) element(id).value = 'refilled by a browser';
vm.runInContext(prelude
  + source.slice(source.indexOf('// ----- Your portfolio'), source.indexOf('function showReview('))
  + source.slice(source.indexOf("$('#form').addEventListener('submit'"), source.indexOf("$('#stop').addEventListener(")), context);
const run = (code) => vm.runInContext(code, context);
const flush = async () => { for (let i = 0; i < 40; i++) await new Promise((resolve) => setImmediate(resolve)); };
const tick = async () => { assert.ok(timers.length, 'a timer is waiting'); timers.shift()(); await flush(); };
const event = {preventDefault() {}};
const folder = 'runs/practice/ZZZZ-A_made-up', report = folder + '/final_report.md';
(async () => {
  // After a reload every portfolio field is empty, whatever a browser refilled.
  for (const id of FIELDS) assert.equal(element(id).value, '');

  // Only a desk run's report opens the panel.
  run("portfolioFor('output/made-up/verified_report.md')");
  assert.equal(element('#portfolio').hidden, true);
  assert.equal(requests.length, 0);
  answer('GET /portfolio/saved', [200, [{name: 'fit 2.md', label: 'Check 2: row 3, holdings as of 2026-12-01'}]]);
  run(`portfolioFor('${report}')`); await flush();
  assert.equal(element('#portfolio').hidden, false);
  assert.equal(requests.at(-1).url, '/portfolio/saved?folder=' + encodeURIComponent(folder));
  assert.deepEqual(element('#portfolio-saved').options.map((o) => [o.value, o.textContent]),
    [['fit 2.md', 'Check 2: row 3, holdings as of 2026-12-01']]);

  // Too long for one check: told here, and nothing is sent.
  element('#portfolio-holdings').value = 'ticker,value\n' + 'ZZZA,1\n'.repeat(3000);
  element('#portfolio-cash').value = '0'; element('#portfolio-as-of').value = '2026-12-01';
  let before = requests.length;
  element('#portfolio-form').handlers.submit(event); await flush();
  assert.equal(requests.length, before);
  assert.match(element('#portfolio-message').textContent, /too long for one check \(16 KB\)/);
  assert.equal(element('#portfolio-check').disabled, false);

  // A refusal: the server's row, column and rule, shown as text.
  element('#portfolio-holdings').value = 'ticker,value\nZZZA,24680\nZZZB,minus 13579\n';
  answer('POST /portfolio', [400, {error: 'row 2, column value: a value must be dollars above $0'}]);
  element('#portfolio-form').handlers.submit(event); await flush();
  assert.equal(element('#portfolio-message').textContent, 'row 2, column value: a value must be dollars above $0');
  assert.equal(element('#portfolio-message').className, 'message bad');
  assert.equal(element('#portfolio-result').innerHTML, '');
  const sent = JSON.parse(requests.at(-1).body);
  assert.deepEqual(Object.keys(sent), ['folder', 'holdings', 'cash', 'as_of']);
  assert.equal(sent.folder, folder);

  // A check: started, waited for, listed, shown and offered for download.
  element('#portfolio-holdings').value = 'ticker,value\nZZZA,24680\n';
  answer('POST /portfolio', [202, {started: true, job: 7}]);
  answer('GET /portfolio/status', [200, {job: 7, done: false}],
    [200, {job: 7, done: true, error: '', folder, name: 'fit 3.md'}]);
  answer('GET /portfolio/saved', [200, [{name: 'fit 3.md', label: 'Check 3'}, {name: 'fit 2.md', label: 'Check 2'}]]);
  answer('GET /portfolio/saved one', [200, {name: 'fit 3.md', html: '<h1>Made-up result</h1>'}]);
  element('#portfolio-form').handlers.submit(event); await flush();
  assert.equal(element('#portfolio-check').disabled, true);
  await tick();
  assert.equal(element('#portfolio-result').innerHTML, '<h1>Made-up result</h1>');
  assert.equal(element('#portfolio-saved').value, 'fit 3.md');
  assert.equal(element('#portfolio-download').hidden, false);
  assert.equal(element('#portfolio-download').href,
    '/portfolio/download?folder=' + encodeURIComponent(folder) + '&name=fit%203.md');
  assert.match(element('#portfolio-message').textContent, /rating in the report above is unchanged/);
  assert.equal(element('#portfolio-check').disabled, false);

  // The run form: its portfolio fields never go with the run. They wait for the run and its error review to end.
  element('#ticker').value = 'ZZZQ';
  element('#run-holdings').value = 'ticker,value\nZZZA,24680\n';
  element('#run-cash').value = '13579'; element('#run-as-of').value = '2026-12-01';
  answer('POST /run', [200, {command: 'desk.py ZZZQ'}]);
  await element('#form').handlers.submit(event); await flush();
  const runBody = requests.filter((r) => r.url === '/run').at(-1).body;
  for (const text of ['24680', '13579', 'holdings', 'cash', 'as_of', '2026-12-01']) assert.ok(!runBody.includes(text), text);
  assert.equal(element('#portfolio').hidden, true);
  answer('GET /review/status', [200, {done: false}], [200, {done: true}]);
  answer('GET /portfolio/saved', [200, []], [200, []]);
  const busy = [409, {error: 'A desk run, an error review or another portfolio check is active.'}];
  answer('POST /portfolio', busy, busy, busy, [202, {started: true, job: 8}]);
  answer('GET /portfolio/status', [200, {job: 8, done: true, error: 'The portfolio check stopped.', name: ''}]);
  for (const handler of run('active').handlers.done) handler({data: JSON.stringify({code: 0, verified: report, review_started: true})});
  await flush();
  run(`portfolioFor('${report}')`); await flush();  // what showReport does once the report is open
  assert.equal(element('#portfolio-holdings').value, 'ticker,value\nZZZA,24680\n');
  assert.equal(element('#portfolio-cash').value, '13579');
  assert.match(element('#portfolio-message').textContent, /starts when the error review of this run ends/);
  assert.equal(element('#portfolio-check').disabled, true);
  assert.equal(requests.filter((r) => r.url === '/portfolio' && r.method === 'POST').length, 2);
  await tick();  // the review has ended; each 409 is asked again, and the holdings are kept
  for (let refused = 0; refused < 3; refused++) {
    assert.match(element('#portfolio-message').textContent, /waiting for the error review/);
    await tick();
  }
  assert.equal(element('#portfolio-message').textContent, 'The portfolio check stopped.');
  assert.equal(element('#portfolio-check').disabled, false);
  const posted = requests.filter((r) => r.url === '/portfolio' && r.method === 'POST').slice(-4).map((r) => JSON.parse(r.body));
  assert.equal(posted.length, 4);
  for (const body of posted) assert.deepEqual(body, {folder, holdings: 'ticker,value\nZZZA,24680\n', cash: '13579', as_of: '2026-12-01'});

  // A run that stopped, and a run form with cash but an empty holdings box, send nothing to the portfolio check.
  for (const [code, verified, holdings] of [[1, '', 'ticker,value\nZZZA,24680\n'], [0, report, '  ']]) {
    element('#run-holdings').value = holdings;
    answer('POST /run', [200, {command: 'desk.py ZZZQ'}]);
    await element('#form').handlers.submit(event); await flush();
    before = requests.length;
    for (const handler of run('active').handlers.done) handler({data: JSON.stringify({code, verified, review_started: true})});
    await flush();
    assert.equal(requests.length, before);
  }
  assert.equal(timers.length, 0);
  for (const [key, left] of Object.entries(queues)) assert.equal(left.length, 0, key);
  assert.deepEqual(unexpected, []);
  console.log('The portfolio panel passed.');
})().catch((error) => { console.error(error); process.exitCode = 1; });
"""
        done = subprocess.run([shutil.which("node"), "-e", harness], input=self.script, text=True, encoding="utf-8",
                              capture_output=True, timeout=30)
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
        self.assertIn("The portfolio panel passed.", done.stdout)  # Node also ends early when a promise never settles


if __name__ == "__main__":
    unittest.main()
