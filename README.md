# FIN 67110 research desk

An AI research desk for one client: an investor who seeks absolute return. You give it the ticker of a
U.S. company that files with SEC EDGAR. It finds the company's latest 10-K, latest 10-Q and latest
earnings release (the 8-K's Exhibit 99.1), reads the statements as XBRL data, computes eleven core
claims in code, and has four roles write a five-part report. A Verifier then marks every sourced number
against the saved filings, and the worksheet gives the client's view. Nothing in the code names a
company: the ticker is an argument.

Team LLK Analytics: gkotsivi-ui, jcleeper65 and lee4276. The thing we own: the intelligent error review
application. The team's proposal (Checkpoint 3): [docs/checkpoint-3.md](docs/checkpoint-3.md).

How the parts are joined: the pipeline everywhere, with the hook as the guard: each part reads only the files the parts before it saved in one run folder, and no role calls the seeker or the worksheet as a tool ([docs/group-pipeline.md](docs/group-pipeline.md)).

## Run the desk: the quick start

The desk is one command, `desk.py`. Give it the ticker of any U.S. company that files with SEC EDGAR. It
runs the pick, the agent team with its Verifier, the worksheet and the final report, in an order that
code fixes, with the hook checking every number each part saves. A company the spinoff seeker never saw
runs too: its spinoff parts say "not applicable".

**What you need.** Python 3.13 (CrewAI 1.15 needs 3.10 to 3.13), git, your name and email for SEC EDGAR
(no account), and one model key with a model of the same provider that your account can use. Anthropic has
been run end to end; Google AI Studio and OpenAI keys go through the same CrewAI calls but have not been run end
to end yet. On an OpenAI key, a member's run finished the team's verified report and then stopped in the
worksheet: OpenAI refused the setting that limits a reply's length, under the name the desk gave it (the member's
note in `manual.md`). Since 2026-12-06 the worksheet and the preflight give that setting the name OpenAI takes.
Tests cover it on CrewAI's own client; no run on an OpenAI key has been made on that code. A run costs a few
dollars of model use. Fifteen whole runs between 2026-11-22 and 2026-12-03, all with Claude Opus 5.5, took from
about 6 to 14 minutes each, and five of them took more than 10.
Prices are optional: without one, the report has no P/E and the worksheet's view says "not computed".

1. **Get the code.** On Windows keep the folder's full path short, under about 100 characters.

   ```
   git clone https://github.com/gkotsivi-ui/fin67110-desk.git
   cd fin67110-desk
   ```

2. **Make the environment and install the tested versions.**

   Windows:

   ```
   py -3.13 -m venv .venv-desk
   .venv-desk\Scripts\python -m pip install -r requirements-pipeline.txt -c constraints-pipeline.txt
   ```

   Mac:

   ```
   python3.13 -m venv .venv-desk
   .venv-desk/bin/python -m pip install -r requirements-pipeline.txt -c constraints-pipeline.txt
   ```

3. **Make `.env`.** Copy `.env.example` to `.env` and fill in three lines. The key and the model must be of
   the same provider: `anthropic/`, `gemini/` or `openai/`, then a model ID your account can use.

   ```
   SEC_USER_AGENT=Your Name your.email@university.edu
   API_KEY=your model key
   MODEL=anthropic/claude-opus-5-5
   ```

   For Gemini, use your Google key in `API_KEY` and `MODEL=gemini/MODEL_ID`, replacing `MODEL_ID`
   with the actual model ID your account can use. Both `AQ.` and original `AIza` key formats work
   on Mac and Windows. A recognized format does not verify the key or generation quota.

   To test the key and model metadata online, run `check_env.py` with your local environment's Python.
   This legacy checker also checks SEC connectivity. With `LSEG_APP_KEY` set it says whether a Python here
   can read LSEG: its own, or the independent LSEG environment, which it checks as `check_lseg.py` does.
   No generation request is made by the metadata check.

   Then check the setup. No line may say `FIX`; a `note` line is information (on a Mac, type `.venv-desk/bin/python`):

   ```
   .venv-desk\Scripts\python check_pipeline.py
   ```

   Before the talk or a live run, also run the preflight, `check_pipeline.py --online`. It asks SEC EDGAR
   once, the model provider for at most one output token (a fraction of a cent) and LSEG for about 20
   seconds, unless `.env` names a closes file. It prints setting names, never values, writes nothing, and
   ends with `ready` or `not ready`; a key with no credit is a `FIX` line.

   ```
   .venv-desk\Scripts\python check_pipeline.py --online
   ```

4. **Run it on a ticker.** `LOW` is an example; use any ticker. On a Mac, type `.venv-desk/bin/python`.

   ```
   .venv-desk\Scripts\python desk.py LOW
   ```

   Each part prints its name and its seconds. The last lines give the run folder, under `runs/practice/`.
   Read `final_report.md` there: the agent team's verified report, with the Verifier's marks under its
   first line, and the worksheet's view under the report. Under the Overview, the table of the 11 core claims
   gives each claim's source and, beside it, the line of the filing that prints the figure: the 10-K's row with
   this year's figure and the prior year's, or the release's own line. Open `10-K.txt` or
   `earnings_release_Ex99-1.txt` in the run folder at the line numbers the table names to check one.

   **Without a terminal:** double-click `start_page.bat` (Windows) or `start_page.command` (Mac), open
   http://127.0.0.1:8765, type a ticker and press Run once. The server runs the desk, then automatically
   reviews its saved evidence and creates the human error report and AI prompt. The page shows review
   progress and enables both error-report downloads when ready. A failed or stopped run is reviewed if
   it created a saved run folder. After successful research, use **Download report**
   to save the original Markdown report with its verification marks. The same button is available when
   you open a completed saved report. Human and AI error reports retain their separate review downloads.
   **Include model-assisted error review after the run** is enabled by default and uses the configured
   API, adding time and possible cost. Uncheck it for code checks only. If the model is unavailable,
   both reports still contain code findings and an explicit warning that semantic review is incomplete.
   Research status and saved predictions are preserved. The server starts review even if you close the
   browser tab. The terminal commands continue to run research and review separately.

   Above a final report the page first shows the **Recommendation**: the rating, the thesis, the deciding
   number, the main risk and what would change the rating. These are the report's own words under
   "Investment Recommendation", found by their labels in code and shown without the sources printed after
   each figure; the same words with their sources open beneath. A rating is shown only when the report
   prints it on a line of its own as Buy, Hold or Sell, and a part the report does not label says
   "Not stated".

   The report itself is then shown recommendation first: the sections from "Investment Recommendation" to
   the worksheet, then the analysts' sections, then **Evidence and appendix**, three closed blocks that hold
   the core claims table, the worksheet, and the filings read with every claim the Verifier marked. Only the
   order on the page changes; every line is shown once, and the saved file and **Download report** keep the
   order the desk wrote. While a report is open, the run form and its progress sit below it (**Run the desk**
   at the top of the page jumps there) and return to the top when a run starts.

   In the recommendation and the analysts' sections, the source the desk prints in brackets after a figure
   is shown as a numbered mark such as [3]. Pointing at a mark names its source, and choosing it opens
   **Sources for the numbered marks in the report**, which lists every source exactly as the report prints
   it; the same source has one number. The evidence blocks and the downloaded file keep every source in
   place.

   Below the recommendation the page shows **Report at a glance**: tiles for the run's key figures and three
   charts (annual results against the year before, what the Verifier marked, where the run's time went),
   with the table of numbers behind them. Every figure is read from the files that run saved; none is
   estimated, and a figure the page cannot read there says "Not stated". A report from the older base
   desk shows only the Verifier's marks.

**What the page says when a run stops.** Under the Run button the page explains a run that ended with no
final report in three plain sentences: what happened, what is kept, and what to do next. The explanation is
chosen in `stop_messages.py` from the part the desk names and the error it prints: no credit, a key that was
not accepted, a busy provider, SEC EDGAR, a dropped connection, a figure the Verifier rejected, a computed
figure that failed its recheck, a role's draft that broke the quoting rules, a worksheet number with no
source, a screen with no pick, a ticker the desk does not read, and a run a person stopped. Any other stop
gets one general explanation that names the part. The desk's own lines and the exit code are under
**Technical details**. This changes only what the page says, not when a run stops.

**When something stops.** A part that fails stops the command, prints which part and the error, and keeps
the run folder. A claim the Verifier does not mark correct does not stop it: that line is left out of the
published report, the marks table still lists it, and a line under the table names it. A claim that still
fails the code's check after two repairs is left out the same way, and the run prints which. A model call
whose connection drops, or that the provider answers with a server error, is made once more after thirty
seconds, and one the provider limits (429) once more after sixty. SEC EDGAR is asked for a page up to three
times. A role that has not answered in twenty minutes stops the run and is not called again. A setting that
is empty or still the example, or a key and a model of two providers, stops the run at its first step,
before anything is fetched; whether the key is valid and has credit is found by the first model call, or
before the run by the preflight, `check_pipeline.py --online`.

A run that stops in its worksheet or its final report, after the team's report is finished and checked, can
be finished without running the team again:

```
.venv-desk\Scripts\python desk.py --resume runs\practice\<the run folder>
```

The command prints this line when it applies. A run that stops earlier is run again from the start.
Ctrl+C stops a run and records the part it was in.

**The spinoff screen (optional, slow).** `desk.py screen --refresh-screen YYYY-MM-DD` runs the seeker
first and takes the top name of its screen. By default it reads EDGAR's quarterly indexes from 1994 on,
about 130 large files, so bound it: `--index-start 2025-10-01 --max-candidates 10` read five quarters and
ten candidates in about six minutes on 2026-11-19. A bounded screen says that its coverage is partial.

**Prices from LSEG (optional).** Follow [the Mac and Windows setup instructions](docs/lseg-setup.md).
Install `requirements-lseg.txt` in a local `.venv-lseg`; the reader selects its platform-specific Python.
Set your own `LSEG_APP_KEY` in `.env`, start Workspace, and sign in. Run `check_lseg.py` for the offline
import check and `check_lseg.py --session` for the desktop connection check. `LSEG_PYTHON` is only needed
for an intentional custom interpreter. An export file outside this folder can use `LSEG_CLOSES_FILE`.
Missing prices or valuation inputs produce a `not computed` view.

**A live run** for the live record adds `--live`; it is saved under `runs/live/`. Read
[runs/live/README.md](runs/live/README.md) first, and run the preflight before it. Before the push,
`python check_public.py` reads what git tracks or would add and fails on a key, a value of `.env`, a data
file, a list of closes or a home-folder path. More: [docs/group-pipeline.md](docs/group-pipeline.md).

## Intelligent error review

The extra application is `desk-error-review`: a saved-run reviewer that connects prior error patterns
with current evidence. It creates a human report and one AI prompt, each grouped into **Confirmed
errors** and **Unconfirmed errors**. It appends review reports without editing original research artifacts or repairing the desk.
It uses code for calculations and the desk's configured model for semantic review. Model confidence
alone never confirms an error. A missing optional component is a review limit, not an automatic failure.
It reads the run folders of both desks: the base desk's verification records, and the group desk's final
report, Verifier checks, hook records and the parts a resume finished.

Review a saved run with the configured provider:

```bash
.venv-desk/bin/python desk_error_review.py runs/live/CSCO_20261113_093231 --history runs/live --model
```

Use `--offline` instead of `--model` for code checks without network access. This leaves model checks
of conclusions and repeated patterns incomplete. For a coding-agent review without a separate API call,
use `--proposals FILE --model-name ACTUAL_MODEL_NAME`; the proposal contract is in
`skills/desk-error-review/references/proposals.md`. The review key and model settings are the desk's
existing settings in `.env`; `--model` can incur provider charges, and it runs on an Anthropic or a Google
model only (with an OpenAI key or model it stops and says so). Unknown artifacts, raw exports, and
secrets are excluded. Long model inputs are clipped with explicit review limits. No SEC requests are made.

Use `--record-number N` for a new record without an existing error report. Existing records keep their
number. For practice, use a folder under `runs/practice` or `output` and add `--practice`.
Both reports are saved directly inside the selected run folder, beside `report.md` and the saved filings:
`Error Documentation [Company name, live record number].md` and
`AI Error Prompt [Company name, live record number].md`. Shared findings remain in
`docs/error-review-findings`. The command saves a new numbered revision when a report already exists.
Original research artifacts are checked for changes; appended review reports are excluded from that
research-artifact hash check. History defaults to `runs/live` and discovers human reports recursively.
Past reports were moved without content changes; `docs/error-review-report-migration.json` records their locations and hashes.
Review a completed, stable snapshot of an active run later.

The Cisco review used this coding-agent session with saved evidence and no provider call. It found
one confirmed error (an empty saved partner-check field) and two unconfirmed errors (a valuation
assertion and the earlier runtime failure without its raw traceback). It does not establish that the
investment recommendation is wrong. The existing original error report and saved Cisco run were preserved.

Run the checks and the labelled synthetic evaluation:

```bash
.venv-desk/bin/python -m unittest discover -s tests
.venv-desk/bin/python live_record.py --offline --no-save
.venv-desk/bin/python error_review_evaluation.py
```

The evaluation prints detected errors, false alarms, missed errors, and citation validity. Confirmed
and unconfirmed findings are counted separately. Its temporary practice runs never enter `runs/live`.
Results are saved to `docs/error-review-evaluation.json`. These results measure synthetic rules, not
live accuracy or model semantic accuracy. Full ASD-STE100 vocabulary compliance is not certified.

Start `.venv-desk/bin/python page.py`, then find **Intelligent review assistant**. Use **Open saved error
reports** to select an existing review, including nested practice runs and numbered revisions. The latest
saved review opens automatically. Use **Download human report** and **Download AI prompt** to save the
original Markdown files. Saved reports remain available after restarting the page. **Refresh saved reports**
finds reviews created outside the page. Opening or downloading saved reports does not run a review or call a model.
The shortcut at the top of the page takes you directly to the review downloads.

New UI runs start review automatically after the desk process exits. Run remains busy through review;
the final research report can be downloaded while the review finishes. The review appends its reports
and preserves original research artifacts. A review failure is reported separately from the research result.
If startup stopped before a run folder existed, the page explains why review could not start.

To review an older run or create another revision, use **Review a saved run**. Enter the run folder.
Leave the record number blank to retain an existing number or allocate the next number within the
live/practice history. Enable the model option to review patterns and conclusions. The page shows both
error groups and their cited evidence. A missing report is identified as unavailable. Creating a review
waits for an active desk job and has no repair execution action.

The skill source is versioned in `skills/desk-error-review`. This computer's discoverable copy is
installed at `~/.codex/skills/desk-error-review`. Invoke it as `$desk-error-review`.

## Hit-rate table

Run `.venv-desk/bin/python hit_rate.py runs/live` on Mac (Windows:
`.venv-desk\Scripts\python hit_rate.py runs/live`). Replace `runs/live` with a practice folder to score
practice runs separately. Each immediate subfolder is one run, including incomplete runs. The command
prints one row per run and a final agreement count. Errors are reported on stderr, leave an error row,
and produce exit status 1; other runs are still read.

The reaction is the percentage change from the last official close at or before the filing's acceptance
time to the first official close strictly after it. The XNYS calendar supplies US equity holidays and
early closes. Prices come from the legacy closes reader (`closes.py`): LSEG Workspace, or a file named by `CLOSES_FILE`
in `.env` or, when that is absent, by `LSEG_CLOSES_FILE`, the group desk's name for the same file. A RIC
for this table is given as `LSEG_RICS`, not as the desk's `LSEG_RIC_MAP`.
Keep exports outside the repo and do not use WRDS exports with this command. Both exact session prices
must be available; another day's price is never substituted. A reaction is unavailable until the
post-filing session has closed and its prices are available from the source.

A completed worksheet should save `view.json` in its run folder when the view is actually produced:

```json
{
  "ticker": "EXAMPLE",
  "filing_time": "2026-11-25T17:00:00-05:00",
  "time": "2026-11-27T12:00:00-05:00",
  "direction": "up"
}
```

Directions are `up`, `down`, `flat`, or `not computed`; timestamps must include a UTC offset.
Future worksheets write canonical `up`, `down`, `flat`, or `not computed`, a code-generated `time`,
the compatible `view_time` alias, and an explicit `reaction_window`. Reports repeat the stored values.
The reader still accepts older saved schemas without modifying them. Do not backdate or reconstruct a
missing view from a recommendation or run start time. Existing reports without a saved view display
`not computed`. When `filing_time` is absent, the command reads the earnings 8-K acceptance time from
the saved report's first line; ticker can also come from `facts.json`.

Use `--run RUN_FOLDER_NAME` to show only one run inside the folder you named.
The command creates only a new `reaction.json` in each run once the reaction becomes available,
recording both closes, session times, filing time, ticker, price source, retrieval time, and the saved view hash. It never
overwrites an existing reaction, view, report, or timestamp. `--offline` reads saved reactions and
writes nothing. The saved price pair is recomputed in code for the table on every invocation.

Agreement means the view's direction matches the sign of the reaction (zero means `flat`). The
`after` flag means the view's timestamp is strictly later than the first post-filing close. The final
line counts agreements over runs with a reaction, excluding `after` rows and views `not computed`.
Missing or invalid evidence is excluded and never counted as a correct prediction.

## What works today, and what does not

Checked on Windows 11 between 2026-11-19 and 2026-12-06; each row gives its own dates.

| Part | State |
|---|---|
| The one command, `desk.py`: the pick, the agent team with its Verifier, the worksheet, the final report, and the hook after each part | whole practice runs passed all six parts on Lowe's (LOW, 2026-11-22, about 9 minutes) and on Dell (DELL, 2026-11-23 on `main` at `bb7fc74`, about 14 minutes); each stop the earlier runs found is fixed and has a test, as the decision log records. Through 2026-12-03, fifteen whole runs finished, on Lowe's, Dell, Workday, NVIDIA, Cisco and Salesforce, two of them live reports. The last was made on 2026-12-03; no whole run with models has been made on the code merged since |
| The 11 core claims | printed by code under the Overview from the saved facts; the quarter's three from the release's table. All eleven stated in the Dell run's report (2026-11-23). On 2026-11-25 the data steps ran, with no model, on 22 more companies: no stated claim was wrong, and the quarter's three were stated for 14 of them after that day's fixes (11 before); the layouts not read are listed in the decision log. Since 2026-12-06 the final report's table also prints, beside each claim's source, the row of the 10-K that prints the fact (its label and the two years' figures, found by the figures and not by a list of line names) and the release's own line for the quarter's claims. On the saved files of nine finished runs, on eight companies, the row was found for 74 of the 76 facts that have a value; the two not found are a current portion of debt whose prior year is zero. On every 10-K text that earlier runs and data-step sweeps saved on one computer (99 filings of 98 companies, read with no model), it was found for 740 of 785 facts; known limit 10 says which rows are not found. A fact whose row is not found keeps its claim and its source and gets no line. Also since 2026-12-06, total revenue is read from the tag that states the company's total where the first tag states a part of it (known limit 8): this changed the revenue of 2 of those 99 filings. No whole run with models has been made on this code yet |
| The worksheet's values | reads three years of owner cash flow and the cover page's share count from the filings. On 2026-11-23 the reader established both for 6 of 16 companies tried (Lowe's, Walmart, Best Buy, Dell, Dollar Tree, Agilent), each input matching the company's XBRL facts; the others' views say "not computed", with the reason (known limit 7). Since 2026-11-25 that match is a rule of every run: a statement row is used only when the company's saved XBRL facts hold it for its year, and a share count is not used when a later cover has replaced it. Since 2026-12-02 the reader also reads a cover page that words its count ("24.1 billion") and one that gives a count for each of two classes and no total, which it adds; such a count is the cover's own, the worksheet prints it with its citation, and its "Not known" list says the exact count is not stated |
| The page: run the desk and read the report without a terminal | starts a run. On 2026-11-21 two runs from the page on Lowe's passed the inputs, the pick, the seven data steps and every hook check, then stopped at the first model call: the provider refused it because the model account was out of credit. A whole run from the page is still to be checked |
| The closes reader, for one price | reads LSEG Workspace, or a file of closes named by `LSEG_CLOSES_FILE`. With neither there is no price: the report has no P/E and the worksheet's view is "not computed". Since 2026-12-02 a ticker is converted to its U.S. instrument before any close is asked for, and closes that are not in U.S. dollars are refused: the run then has no price. The worksheet's daily closes and volumes stay in `sources/licensed/` of the run folder, which is never committed; the report prints the liquidity result only |
| The live record | four reports inside their 24-hour windows: Week 4 (Cisco) and Week 5 (NVIDIA), written by the legacy desk below; Week 6 (Workday, 2026-11-25), the first written by `desk.py --live`, whose worksheet stopped on a hook refusal and was finished with `desk.py --resume` (the run folder keeps the failed attempt); and Week 7 (Salesforce, 2026-12-03), which ran without a stop |
| The hit-rate table | runs, and scores none yet (0 of 0 on 2026-12-06): the Cisco and NVIDIA reports predate the worksheet; Workday's view in its live report is "not computed" (the reader did not then read a cover that gives a count for each class); Salesforce's is "not computed" too (its worksheet lists after-tax earnings, depreciation and amortization, and capital spending as not known) |
| The intelligent error review | built; reads the run folders of both desks (since 2026-11-25 the group desk's final report, Verifier checks and hook records too); a review of each live report is saved beside it |
| Tests | `check_all.py`: 1245 tests in four folders, no failure, five symlink tests skipped (Windows 11, 2026-12-07). The macOS run is to be redone |

Known limits are listed under [What can go wrong](#what-can-go-wrong). Read them before you trust a number.

## What the legacy desk needs

The sections from here to [Read the report](#read-the-report) are the base desk that produced the Week 4
and Week 5 live reports, kept to reproduce them. To run the desk, use the [quick start](#run-the-desk-the-quick-start).

- A computer with Python 3.11 or newer, and git.
- Your name and your email. SEC EDGAR asks every program for them. You need no account.
- One model key: an Anthropic key (it starts with `sk-ant-`) or a Google AI Studio key (it starts with
  `AQ.` or `AIza`). An OpenAI key does not work yet.
- About five minutes for each run, and a small charge on your model key. One run on a large company
  took 290 seconds and used about 102,000 input tokens and 38,000 output tokens (claude-opus-5-5,
  2026-11-11).
- Optional: a source of closing prices. Without one, the report has no P/E. Read
  [Prices and licensed data](#prices-and-licensed-data) first.

## Legacy team setup, one time

1. Get the code, and open a terminal in its folder.

   ```
   git clone https://github.com/gkotsivi-ui/fin67110-desk.git
   cd fin67110-desk
   ```

   On Windows, keep the folder's full path short: under about 100 characters. One of the packages
   has very long file names, and Windows refuses a path longer than 260 characters.

2. Make a virtual environment and install the packages. The environment keeps this desk's exact package
   versions apart from the ones your own work uses.

   Windows (if `python` is not found, type `py` in its place on the first line):

   ```
   python -m venv .venv
   .venv\Scripts\python -m pip install -r requirements.txt
   ```

   Mac:

   ```
   python3 -m venv .venv
   .venv/bin/python -m pip install -r requirements.txt
   ```

3. Make `.env` and fill it in. The program asks for each value and saves it. `.env` is never committed.

   Windows:

   ```
   .venv\Scripts\python set_keys.py
   ```

   Mac:

   ```
   .venv/bin/python set_keys.py
   ```

   Or copy `.env.example` to `.env` and edit it in a text editor. Two lines are required:
   `SEC_USER_AGENT` (your name and email) and `API_KEY` (your model key).

4. Check the setup. Each line says `ok`, `note` or `FIX`, and a `FIX` line says what to do.

   Windows:

   ```
   .venv\Scripts\python check_env.py
   ```

   Mac:

   ```
   .venv/bin/python check_env.py
   ```

## Run the desk

Use the complete group command and page described at the top of this README. Both use only this repo's
`desk.py`, local skills, local hook, `.env`, and run folders. The finished report is `final_report.md`.

### Legacy team commands

These reproduce the original team-only workflow. They do not run the worksheet or final pipeline gate.
Keep their original environment separate from `.venv-desk`.

**Run from the terminal.** Give the ticker. `CSCO` is an example; use any ticker.

Windows:

```
.venv\Scripts\python team.py CSCO
```

Mac:

```
.venv/bin/python team.py CSCO
```

The names of the parts print in their fixed order: the steps, the Research Analyst, the Financial
Analyst, the Investment Advisor, the Strategy Manager, the Verifier. The last lines give the run folder
and the path of the verified report.

More options, after the ticker:

| Option | What it does |
|---|---|
| `--peers AAA,BBB` | adds peer companies to the comparison |
| `--price 123.45` | gives the close for P/E by hand |
| `--filed 2026-11-12T16:07:06` | gives the release's filing time, Eastern, when you do not want the 8-K's own |
| `--verify-only output/<run folder>` | in place of the ticker: runs the Verifier on a saved run and nothing else |

The data steps alone need no model key and cost nothing. They print every fact with its XBRL tag, its
period and its filing. On a Mac, type `.venv/bin/python` in place of `.venv\Scripts\python`:

```
.venv\Scripts\python lab02_desk.py CSCO
```

## Read the report

Each run writes one folder, `output/<TICKER>_<date>_<time>/`, and never writes over an earlier run.

| File | What it holds |
|---|---|
| `verified_report.md` | the report, with the Verifier's table of marks under its first line. Read this one. |
| `report.md` | the report before the Verifier marked it |
| `10K_*.txt`, `10Q_*.txt`, `8K_*.txt` | the three documents as plain text; the 8-K file is Exhibit 99.1 |
| `facts.json`, `ratios.json`, `peer_facts.json` | each fact with its tag, period and filing; each ratio with its arithmetic |
| `nodes/` | what each part received and returned, numbered in the order the parts ran |
| `audit.md` | a blank audit table for a person to fill in against the filings |

The report's first line names every filing the desk read, with each accession number and "Accepted"
time. The table "Core figures from the desk's steps" holds the eleven core claims of the course's
report audit. Code reads and computes them; no model writes them. The roles write the text around
them, and the Verifier marks each number in that text correct, wrong or unsupported.

## Prices and licensed data

The desk needs one market number: the last close before the release was filed. It takes it from
`--price`, or from LSEG Workspace (`LSEG_APP_KEY`), or from an exported file (`CLOSES_FILE`), or from
financialdatasets.ai (`FINANCIAL_DATASETS_API_KEY`). `.env.example` describes each setting.

For LSEG Workspace the desk needs one more package, LSEG's own library. Install it into the same
environment (on a Mac, type `.venv/bin/python` in place of `.venv\Scripts\python`):

```
.venv\Scripts\python -m pip install -r requirements-lseg.txt
```

Then start the Workspace desktop app and sign in before each run. `check_env.py` says whether a Python
that can read LSEG is there: this one, or the separate LSEG environment of
[docs/lseg-setup.md](docs/lseg-setup.md), which the reader uses when this one has no library. It cannot
tell whether Workspace is running. When Workspace does not answer, the desk
takes the close from financialdatasets.ai if that key is set. The report's second line always names the
source of its price, so read that line.

Today the desk sends that one close to the Financial Analyst role, which is a model call, and prints it
on the report's second line. If the terms of your price source do not allow its data in an AI tool,
leave the price settings empty. The desk then runs without a price and the report has no P/E.

Keep export files outside this folder. `.gitignore` refuses data files as a second guard.

## What can go wrong

Run the setup check first. For the group desk it is `check_pipeline.py`: Python, the packages, the desk's
files and the settings in `.env`, with no network call; `check_pipeline.py --online`, the preflight, also asks
SEC EDGAR, the model provider and LSEG. For the legacy desk it is `check_env.py`, which also checks SEC EDGAR
and the model key.

| What you see | What to do |
|---|---|
| `There is no .env file` | Do step 3 of the setup, and run the commands from the repository folder. If Windows saved the file as `.env.txt`, rename it to `.env`. |
| `API_KEY ... is an OpenAI key` (the legacy desk) | The legacy desk's roles run on Anthropic or Google. Use an Anthropic key starting with `sk-ant-`, or a Google key starting with `AQ.` or `AIza`. |
| `Could not install packages due to an OSError`, with a hint about Windows Long Path support | The folder's path is too long for Windows. Move the folder to a short path, for example `C:\fin67110-desk`, and do step 2 of the setup again. |
| `ModuleNotFoundError` | The command did not use the virtual environment. Start the command with `.venv\Scripts\python` (Windows) or `.venv/bin/python` (Mac). |
| `python` is not found, or the Microsoft Store opens | On Windows, type `py`. On a Mac, type `python3`. |
| `SEC request failed: 403`, or `SEC EDGAR refused the request (403)` | `SEC_USER_AGENT` needs your own name and email. |
| `MODEL in .env is empty`, or `API_KEY and MODEL in .env are of two providers` | The group desk stops at its first step, before it fetches anything. Write `MODEL` with its provider (`anthropic/`, `gemini/` or `openai/`) and a key of the same provider. |
| `.env is not saved as UTF-8` | Windows PowerShell wrote the file as UTF-16. Open it in a text editor and save it as UTF-8. |
| `the model did not answer in 20 minutes` | One role's call ran past its time limit. Run again. If the run had reached its worksheet, use the `--resume` line the command printed. |
| `The earnings 8-K ... has no Exhibit 99 that the desk can read` | The newest earnings 8-K has no release the desk can read. The desk does not go back to an older one. Choose another company. |
| `To finish this run without running the team again:` followed by a command | The run stopped in its worksheet or final report. Fix what the error names (credit, the key, the connection) and run the printed command from the repository folder. |
| `Spelled-out number needs an explicit sourced numeric claim` | The worksheet's model wrote a number as a word, and the hook refused it, as it should. The team's report is kept. Run the printed `--resume` command: the worksheet's model is asked again, and the refused attempt stays in `earlier_attempt/`. |
| `facts.json: ... does not match saved SEC XBRL evidence` | A fact the desk read is not one that SEC's saved company facts hold for its tag, year and filing, or a figure the desk computed does not equal the filed facts it names. The hook stops the run before the team writes, so no unsourced number reaches a report. Until 2026-11-30 this stopped every company that files its shareholders' net income only as consolidated net income less the minority's share, such as Bloom Energy (BE): update the folder with `git pull` and run again. If it still stops, send the team the run folder that the command printed. |
| `credit balance is too low` | Add credit to the Anthropic account, or use a Google AI Studio key. |
| `The Gemini API is limiting this key` | Wait a minute and run again. |
| `Could not locate an Exhibit 99 with the earnings release` | The 8-K has no Exhibit 99 that the desk can read. Choose another company. |

Known limits, as of 2026-12-06. The details are in [docs/decision-log.md](docs/decision-log.md).

1. The quarter's revenue, growth and diluted EPS (claims 9 to 11) are read from the release's income
   statement by rules. When the rules cannot read a claim, the report says "not found" or "not computed",
   with the reason. The figures are not yet checked against XBRL, so check them against the release.
   On 2026-12-07 the data steps read the releases of 76 companies that had reported recently: the three
   claims were stated for 72 and left out, with the reason, for 4. The unit beside the quarter's revenue is
   read in the forms filers print it ("in millions", "(millions, except per share)", "$000"); where none is
   found the report says "USD as shown".
2. Debt to equity says "not computed" when the 10-K does not tag both parts of its long-term debt in
   the way the desk reads. That is a missing claim, not an error. Since 2026-11-30 it is also stated from a
   pair of convertible-note lines, from a current line filed as zero, and as zero when the 10-K files its total
   long-term debt as zero. It is still not stated for a company that files no line of debt at all, or one line
   of convertible notes with no current line: the facts do not show that the rest is zero.
3. When SEC EDGAR's company facts are not yet the facts of the 10-K the desk read, the report states no
   annual figure and says why. The quarter's claims and the rest of the report are still written.
4. The desk needs all three filings. A company with no 10-K yet, or one that files 20-F and 6-K, stops the run.
5. The group desk's price is the last close before the release, and it takes every session to close at
   16:00 Eastern. On a day the market closes at 13:00, a release accepted between 13:00 and 16:00 gets the
   close of the day before, not that day's. The next such days are 2026-11-27 and 2026-12-24. The hit-rate
   table uses the exchange's calendar and is not affected.
6. The checks on what a role may type were tightened on 2026-11-22. Whole runs on Lowe's (2026-11-22) and Dell
   (2026-11-23) passed them; Dell's Verifier left out one line, which cited a release line the saved filing
   does not hold. A run on another company or model may leave out more lines.
7. The worksheet's view needs three years of earnings, depreciation and amortization, and capital spending
   from the 10-K's statements, and a share count from a cover page. Without them the view says "not
   computed", with the reason, and the rest of the report is unaffected. On 2026-11-23: Cisco's and
   Autodesk's depreciation rows add other items ("and other", "and accretion"), and Medtronic's and Nutanix's
   statements are not yet read. Since 2026-12-02 a count the cover words ("24.1 billion", NVIDIA) and a count
   for each of two classes with no total (Workday, Zoom) are read, the classes added; a worded count is the
   cover's own rounding, and the worksheet says so. A cover page that names a third class is not read. Also since
   2026-12-02, on the team's decision, a row "Depreciation, amortization, and other" (Cisco) is read as the
   method's depreciation and amortization under the filing's own label, and the worksheet's "Not known" list says
   the row holds other items; a row that adds accretion (Autodesk) is still not read.
8. Total revenue is the first revenue tag of the desk's list that states the year, and `Revenues` comes first. A
   10-K can file that tag for a part of the business. Since 2026-12-06 the desk reads another revenue tag
   instead when the filer's own gross profit plus cost of revenue, from the same 10-K and year, is larger than
   the first tag's figure and is exactly what the other tag states. A filer that files no gross profit gives no
   such proof, and the first tag stands. Of the 99 saved filings read on 2026-12-06, the proof agreed with the
   first tag in 61 and changed the tag in 2; in 1 the sum was smaller than the first tag's figure, which stands;
   35 file no gross profit, and none of those files a larger amount under another revenue tag. Read the filing
   line beside claim 1: its label should name the company's total.
9. Operating income is the tag `OperatingIncomeLoss`. Some filers print no operating income in their statement
   of income and file that tag for the total of their segments' operating income: two of the 87 filings with an
   operating income among the 99 saved filings read on 2026-12-06. Two more file it for the row their statement
   calls earnings, or income, before interest and taxes. The desk does not tell these apart from an operating
   income. The filing line beside claim 3 then reads, for example, "Segment operating income" or "Earnings
   before interest and taxes": read that label before you mark the claim, since the total of the segments
   under the name "operating income" is another definition.
10. The filing line beside an annual claim is the first row of the 10-K that prints the fact's two years, and it
   can stand in a table before the statement itself. A row that prints the older year first, or one whose
   label is only "Total", is quoted only when no other row prints the two figures. No line is printed for a
   fact whose other year is zero, or whose two figures are both round: such figures say too little to tell
   their row from another. On the 99 saved filings, 45 of 785 facts got no line, and 23 of those are a current
   portion of long-term debt. The claim and its source are then printed as before.

## Tests

One command runs every check. It needs no network and no key (on a Mac, type `.venv-desk/bin/python`):

```
.venv-desk\Scripts\python check_all.py
```

It runs the four test folders (`tests`, `hooks/tests`, `skills/spinoff-worksheet/tests` and
`skills/us-spinoff-seeker/tests`), the two seeded checks that drive the real CrewAI roles on a stand-in model,
the offline live record, and `check_public.py`. Each prints one line; the last line gives the count. To run one
folder alone: `.venv-desk\Scripts\python -m unittest discover -s hooks/tests`.

On Windows 11 on 2026-12-07 it ran 1245 tests with no failure. Five tests that create a symlink were
skipped: Windows lets an account create one only with administrator rights or Developer Mode. Python needs no
`-X utf8` for them any more: every file is read and written as UTF-8 by name.

They cover the XBRL tag choice, a filer's total revenue where the first tag states a part of it, the full-year
filter, each formula of the eleven core claims, the release's
tables (a loss, change columns, three dated columns, a non-GAAP table), the facts of the chosen 10-K, the
quote and number checks, the calculator, the fixed order of the parts, the single send-back, and the
Verifier's marks on a seeded EPS, an invented growth rate, a price and an unsourced number. They also cover
the setup, the page, the closes reader on made-up files, a model call that fails on the way, a run that stops
and is resumed, the live record on a made-up repository, the filing's printed line for each core claim on a
made-up 10-K, the name each provider takes for the limit on a reply's length, and one whole run from a ticker to
its final report on made-up SEC pages (`tests/test_whole_desk.py`).

## The live record

Each week the desk runs on a company that filed its earnings release that week, and the report is
committed and pushed here within 24 hours of the filing's "Accepted" time on SEC EDGAR. Each live run
is one folder in [runs/live](runs/live). The table is [docs/live-record.md](docs/live-record.md), and
this command makes it from SEC EDGAR and the commit times (on a Mac, type `.venv/bin/python` in place
of `.venv\Scripts\python`):

```
.venv\Scripts\python live_record.py
```

## More

- [AGENTS.md](AGENTS.md): the rules every coding agent follows in this repository.
- [PLAN.md](PLAN.md): what is left to build, in order, and who owns it.
- [docs/decision-log.md](docs/decision-log.md): what AI got wrong, and how we caught it.

This is a learning exercise, not financial advice.

AI assistance: Claude Code and OpenAI Codex. I verified the sources myself; the judgments are mine.

Any remaining errors are my own.
