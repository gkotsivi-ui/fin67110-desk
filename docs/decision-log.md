# Decision log

## 2026-12-10: The first WRDS run and the transition to Compustat

- **What happened.** A team member's WRDS account was approved, and `base_rate.py COST --reference 0000909832-26-000084 --check` ran against WRDS for the first time. Authentication and the CRSP query worked, but the check returned FAIL: 12 of 16 closes, 6 of 8 reactions, and no median.
- **What the AI got wrong.** The original implementation depended exclusively on CRSP without establishing whether the available subscription covered all required earnings release dates.
- **How it was caught.** The verification counts exposed the missing observations. A separate query established that CRSP did not contain the necessary 2026 observations for Costco, while Compustat's daily security file, `comp.secd`, contained all 16 required closes under one security.
- **What changed.** We introduced a Compustat option and standardized the columns returned by both data sources. The `--compare` option checks overlapping observations for agreement to the cent. CRSP remains the default because it is the source specified in the course materials.
- **How we verified it.** On Windows 11, the CRSP check returned 12 of 16 closes, while the Compustat check returned 16 of 16 closes and 8 of 8 reactions. The comparison identified 318 overlapping trading days, with prices agreeing to the cent on all 318. All 32 command tests passed in both environments. The full desk check completed 1505 tests with no failures and five skipped.
- **Human verification.** A team member reviewed the source coverage and comparison results, ran the command privately, and independently recalculated one earnings reaction by hand. The result matched. The member reviewed the median before authorizing its insertion into the product manual. Restricted WRDS prices, reactions, and the median were not provided to the AI.
- **Remaining limitations.** The course specifies CRSP but does not address missing observations. Using Compustat consistently across all eight releases was a team decision disclosed in the manual. macOS execution remains untested. The identification of the September 24 Costco release as the reference filing remains an inference.
- **What we will not delegate again.** We will not delegate the selection of financial data sources, confirmation of historical coverage, or final verification of calculated financial statistics to AI. Team members will establish that the underlying observations are complete and appropriate before accepting the resulting calculations.
- **AI assistance:** Claude Code. Human-reviewed and verified.

## 2026-12-10: Base-rate implementation and dependency management

- **What happened.** We introduced `base_rate.py` to calculate the median absolute price reaction to the eight earnings releases preceding a reference release. The implementation separates diagnostic output from restricted WRDS data to prevent financial observations from entering AI tools.
- **What the AI got wrong.** The AI initially recommended installing `wrds` in the desk's existing Python environment without resolving dependency compatibility. With the existing pins, pip selected wrds 3.1.2. Without the pins, wrds 3.5.0 would have replaced pandas 3.1.1 with 2.2.3. The initial CRSP query also assumed table and column names that had not been confirmed.
- **How it was caught.** Installation was tested in an isolated environment, and a dependency dry run exposed the potential conflict before the desk's existing environment was modified.
- **What changed.** We created a dedicated `.venv-wrds` environment using `requirements-wrds.txt` and updated the README, `.gitignore`, and `.env.example` accordingly.
- **How we verified it.** On Windows 11, all 25 base-rate tests passed. The `--releases` command identified the eight Costco releases preceding accession `0000909832-26-000084`, including their EDGAR acceptance times. The full desk check completed 1498 tests with no failures and five skipped.
- **Human verification.** A team member reviewed the dependency conflict, environment separation, test results, and supporting filing evidence. We confirmed that the desk's existing environment had not been altered.
- **Remaining limitations at the time.** WRDS access was still awaiting approval, so the actual database query and median remained unverified. The command had not been tested on macOS. These limitations were addressed only to the extent documented in the subsequent entry.
- **What we will not delegate again.** We will not delegate dependency compatibility decisions, financial database schema validation, or approval of changes to the desk's operating environment without human oversight. AI can propose and implement integrations, but the team must establish their compatibility with existing infrastructure and data access restrictions.
- **AI assistance:** Claude Code. Human-reviewed and verified.

## 2026-12-09: Windows verification following the Mac fixes and correction of audit links

- **What happened.** The README retained an outdated test count of 1472 and incorrectly indicated that macOS verification was still outstanding. Two audit links also omitted `?plain=1`, preventing GitHub from displaying their intended source lines.
- **What the AI got wrong.** Documentation updates did not fully account for the latest cross-platform test results or GitHub's handling of line-specific Markdown links.
- **How it was caught.** A teammate identified the outstanding Windows checks, and comparison of the recent commits revealed the incorrectly formatted links.
- **What changed.** We updated the README to reflect the recorded results on both operating systems and corrected the links to the Cisco price row and the Walmart and PG run entry. No audit classifications, figures, or conclusions were changed.
- **How we verified it.** Windows 11 testing at commit `df05326`, before and after the changes, completed 1473 tests with no failures and five skipped. The cited lines at commits `9c1802a` and `e27d563` were checked against the intended audit evidence.
- **Human verification.** A team member reviewed the Windows test results, the corrected source references, and the consistency of the README with the recorded verification history.
- **Remaining limitations.** The macOS results were taken from the earlier recorded run rather than independently rerun during this change. The optional uv setup route was not executed on Windows.
- **What we will not delegate again.** We will not delegate the final confirmation of cross-platform compatibility or the accuracy of links supporting our audit conclusions. Automated tests and link checks are useful, but team members must verify that the evidence presented to the reader is current and accessible.
- **AI assistance:** Claude Code. Human-reviewed and verified.

## 2026-12-09: Correction of two macOS page-test failures

- **What happened.** Two page tests failed on macOS despite the application having passed earlier checks.
- **What the AI got wrong.** The network-path test assumed that a private Windows-specific Python helper, `ntpath._getfinalpathname`, existed on macOS. The nested-JSON test also assumed that invalid request structures would be rejected by the decoder rather than explicitly validated by the application.
- **How it was caught.** Running the test suite on macOS exposed both assumptions.
- **What changed.** The network-path test now guards platform-specific helpers while retaining its assertions. The application explicitly requires JSON objects and rejects other JSON values before field validation or run creation. Additional tests cover arrays, null values, booleans, numbers, and strings.
- **How we verified it.** The corrected tests passed. The complete `check_all.py` run completed 1473 tests with no failures and two Windows-only tests skipped. Both seeded checks, the offline live-record check, and the public-file scan also passed.
- **Human verification.** A team member reviewed the platform-specific failures, the revised validation behavior, and the recorded macOS test results. The corrections were assessed against the intended application behavior rather than accepted solely because the tests passed.
- **Remaining limitations.** Native Windows execution was not performed during this change. No live research run or model request was made, and existing credentials and saved records remained unchanged.
- **What we will not delegate again.** We will not delegate the determination of cross-platform readiness to AI based on a single operating system. Platform-specific assumptions must be checked against the environments our intended users actually operate.
- **AI assistance:** OpenAI Codex. Human-reviewed and verified.

## 2026-12-09: Documenting installation when Python 3.13 is unavailable

- **What happened.** The readiness discussion revealed that the README assumed users already had Python 3.13 and the appropriate platform launcher installed.
- **What the AI got wrong.** The original installation documentation treated the development team's environment as representative of an unfamiliar user's environment.
- **How it was caught.** Reviewing the setup instructions from the perspective of a new user exposed the missing installation path.
- **What changed.** We added Python version checks to the Windows and macOS instructions and documented an optional uv-based installation route. The standard installation process remains available, and uv is not a runtime requirement.
- **Sources.** Astral's official [installation guide](https://docs.astral.sh/uv/getting-started/installation/), [Python installation guide](https://docs.astral.sh/uv/guides/install-python/), and [uv command reference](https://docs.astral.sh/uv/reference/cli/#uv-venv).
- **How we verified it.** The documented uv route was tested in a clean temporary source snapshot on macOS using uv 0.13.7. The environment contained no existing credentials or Python environment. Python 3.13 and the pinned requirements were installed successfully, `pip check` passed, and the required dependencies and application modules imported successfully. The temporary environment was subsequently removed.
- **Human verification.** A team member reviewed the official documentation, installation procedure, and clean-environment verification results. We distinguished successful environment setup from successful execution of the full research desk.
- **Remaining limitations.** The Windows uv commands were checked against official documentation but were not executed natively. No model request or research run was performed. The verification does not replace Elliot's recorded readiness test or establish whether assistance was required during the historical PG attempt. At this stage, two existing macOS page-test failures remained.
- **What we will not delegate again.** We will not delegate the final adoption-readiness determination to AI or assume that dependency installation proves the product is usable. A team member or unfamiliar user must follow the documented process and establish whether the application actually works without undocumented assistance.
- **AI assistance:** OpenAI Codex. Human-reviewed and verified.

## 2026-12-09: Correcting the product manual, repository links, and README status

- **What happened.** A review of `main` at commit `a1962c2` against the published project requirements revealed several documentation deficiencies. The manual did not explicitly identify the join, all 38 file links pointed to an older commit, seven Markdown line references omitted `?plain=1`, and the README contained outdated execution and testing information. The manual's footer and references to the checkpoint also required correction.
- **What the AI got wrong.** Earlier documentation revisions prioritized individual implementation changes without maintaining consistency across the manual, README, audit evidence, and course requirements.
- **How it was caught.** Comparing a fresh repository clone against the instructor's published requirements exposed the omissions and outdated references.
- **What changed.** The manual now explicitly identifies the join using the terminology recorded in Checkpoint 3. Relative links reference files at the same commit as the manual, while historical live-record and SEC references remain unchanged. Markdown line links were corrected, and the README was updated to reflect the documented later runs and their limitations.
- **How we verified it.** All 38 relative manual links and eight audit links resolved successfully. Windows 11 testing completed 1472 tests with no failures and five skipped. After the push, the Salesforce report reference opened at the intended source line, a file link containing spaces and commas resolved, and the architecture diagram loaded.
- **Human verification.** A team member reviewed the revised documentation against the project requirements, checked the supporting repository evidence, and confirmed that no financial figures or audit classifications had been altered.
- **Remaining limitations.** The role paragraphs, diagram, readiness disclosure, audit marks, and base-rate interpretation remained the responsibility of the relevant team members.
- **What we will not delegate again.** We will not delegate the final assessment of compliance with the instructor's requirements or the accuracy of the product manual. The team must personally review the submitted materials, confirm their consistency with the implementation, and accept responsibility for every substantive claim.
- **AI assistance:** Claude Code. Human-reviewed and verified.

## 2026-12-09: Establishing port 8766 as the default UI port

- **What happened.** The application appeared at port 8766 while the README and earlier instructions directed users to port 8765. An existing background server occupied the original port, causing the application to select the next available one.
- **What the AI got wrong.** Earlier guidance assumed that the documented port was available and did not account for the application's actual runtime behavior.
- **How it was caught.** A team member observed that the working interface was accessible at a different port from the one specified in the documentation.
- **What changed.** We updated `page.py` and the README to use port 8766 by default. Both platform launchers inherit this setting, while explicit port selection and automatic selection of an available port remain supported.
- **How we verified it.** The help output and actual application startup were checked. The updated server returned HTTP 200 at port 8766 and stopped cleanly afterward. The full test check completed 1472 tests with two skipped. The existing macOS page-test issues remained at that time.
- **Human verification.** A team member reviewed the observed application behavior, documented port configuration, and startup verification results.
- **Remaining limitations.** No browser-based functional test, model request, or complete research run was conducted as part of this change.
- **What we will not delegate again.** We will not delegate verification of the user-facing startup process exclusively to automated checks. Team members must confirm that the application can actually be reached using the instructions provided to the client.
- **AI assistance:** OpenAI Codex. Human-reviewed and verified.

## 2026-12-09: Portfolio risk checks for leverage and cash generation

- **What happened.** We requested that the portfolio check incorporate financial risks already supported by the desk's saved data. The implementation introduced two configurable measures: long-term debt, including its current portion, relative to stockholders' equity; and free cash flow relative to net income. A raised flag prevents an additional purchase without independently triggering a sale or changing the desk's underlying recommendation.
- **What the AI got wrong.** An earlier description of the end-to-end run stated that all six parts passed without acknowledging that market data was unavailable. The worktree lacked `.venv-lseg`, preventing the market-data worker from retrieving prices and historical closes. Consequently, P/E, worksheet conclusions, and liquidity calculations were unavailable.
- **How it was caught.** Reviewing the saved financial inputs revealed the incomplete P/E calculation, `None / 7.8`. The saved market-price file, diagnostic logs, and reader implementation established the reason for the missing data.
- **What changed.** We corrected the earlier run description to disclose the missing market data. The `LSEG_PYTHON` environment setting allows a worktree to reference the main checkout's market-data interpreter. The portfolio output also identifies evaluated risk flags and risks that the implementation does not consider.
- **AI-proposed design decisions.** The AI proposed the two risk measures, a restriction on additional purchases rather than automatic selling, the treatment of negative equity and net losses, the handling of missing observations, the use of consolidated net income, and the permitted range of the cash-flow floor. These remain proposals requiring explicit team adoption. No AI-generated numerical risk limits were assigned.
- **How we verified it.** Tests using synthetic financial inputs covered threshold boundaries, negative equity, losses, missing observations, mismatched reporting periods, disabled limits, and the effects of flags on held and unheld securities. The full check passed. The reader also processed two complete live runs and the end-to-end run without modifying their saved records, as confirmed by unchanged file hashes.
- **Human verification.** A team member reviewed the financial definitions, identified implementation limitations, examined the recorded test evidence, and verified the documented explanation for the missing market data. Review of the evidence does not constitute formal adoption of the proposed portfolio risk policy.
- **Remaining limitations.** No portfolio limits file has been established, no actual investment has raised or cleared a flag, and the proposed risk policy has not been formally adopted. The end-to-end run was not repeated with market data.
- **What we will not delegate again.** We will not delegate portfolio risk tolerance, investment restrictions, financial threshold selection, or decisions regarding the treatment of missing financial data. These decisions reflect the client's investment objectives and require human financial judgment. AI may implement and test the rules we establish, but it will not determine the rules governing capital allocation.
- **AI assistance:** Claude Code. Human-reviewed and verified.

---

## Overall human verification and lessons learned

A team member reviewed and verified the findings, supporting source evidence, and recorded test results documented in these entries. AI tools assisted with implementation, debugging, analysis, testing, and documentation, while the team retained responsibility for evaluating the evidence and accepting the conclusions.

Throughout the project, we learned that successful automated execution is not necessarily evidence of financial correctness, complete data coverage, or readiness for client adoption. Several issues became apparent only when we examined the underlying financial data, reviewed the actual application behavior, or compared the documentation against the instructor's requirements.

Going forward, we would continue to delegate routine implementation, test generation, debugging assistance, and mechanical calculations to AI. However, we would retain human responsibility for financial methodology, source selection, verification of material financial claims, investment decision rules, interpretation of missing data, and final assessment of project compliance.

Human verification of this decision log does not imply that previously outstanding tests were subsequently performed, that missing data became available, or that proposed investment policies were formally adopted. Those limitations remain explicitly documented.
## 2026-12-09: the portfolio check weighs leverage and cash from the desk's own numbers; a raised flag stops a buy

- **What changed.** A member asked that the portfolio check take some of the risks in a risk-aware analyst prompt
  into account. That prompt scores eighteen risks, builds scenarios, sets a hurdle rate, and caps a rating at Hold
  when leverage or accounting quality raises a red flag. The check is code only and reads what a run saved, so Claude
  Code took the two risks that this cap names and that a run already holds numbers for: long-term debt with its
  current portion against stockholders' equity, and free cash flow against net income, as the desk's code saved them
  in `calculated_facts.json` and `facts.json`. Two limits fields, `Debt to equity limit` and `Free cash flow floor`,
  hold the limits, which a member writes. A raised flag stops a buy: rows 4 and 6 then apply to a stock rated Buy as
  they do to one rated Hold, so no row number changes. A flag never sells or trims, and the desk's rating does not
  change. Each result now has a "Risk flags" section, and "Not considered" names the prompt's other risks.
- **What the AI got wrong.** Its report of the end-to-end desk run, earlier the same day, said that all six parts
  passed and that the run was complete, and missed that the run had no market data. The worktree has no
  `.venv-lseg`, so the LSEG reader's worker could not start, and the run saved no price and no daily closes: its P/E,
  the worksheet's view and its liquidity test were "not available" or "not computed", as the desk's rules say.
- **How it was caught.** By reading that run's saved numbers to test the new reader: its P/E formula read
  `None / 7.8`. The run's `market_price.json` and `closes_diagnostics.jsonl` ("The system cannot find the file
  specified") named the cause, and `closes_reader.py` showed where it looks for its worker's interpreter.
- **What changed after it.** The earlier entry's sentence on that run now says so. A rerun from a worktree can give
  the LSEG reader the main checkout's interpreter through `LSEG_PYTHON`, which `closes_reader.py` reads from the
  environment as well as from `.env`.
- **Decided by an AI, for the members to confirm.** (a) The two risks, and a cap at Hold rather than a smaller
  target or a sale. (b) Each flag compares amounts, never a ratio, so a stockholders' deficit raises the leverage flag
  unless the limit is 0 and there is no debt, and a net loss makes the floor negative. (c) A number the run did not
  save leaves its flag not evaluated, which stops nothing; a member may prefer that it stops a buy. (d) Net income is
  the consolidated `net_income` fact for the period of cash from operations, not the parent's share that the desk's
  return on equity uses. (e) The floor's form stops at 100% of net income. The fields' forms allow `none`, and no AI
  writes a value.
- **How we checked.** New tests on made-up numbers and limits: each field's forms; a number at a limit and above
  it; a deficit, a loss, a number the run did not save, different periods and a limit of `none`; the cap for a stock
  held and not held, and that a flag never sells, trims more, or changes a Hold or an exclusion; the saved result,
  its values and `--check`. `check_all.py` passed. The new reader ran, read only, on the worktree's two complete live
  runs and on the end-to-end run, and read each run's numbers; each run's files hashed the same before and after. No
  limits file exists, so no real result has raised or cleared a flag.
- **Not done.** No member has reviewed or adopted the risk flags, and the two fields have no values until a member
  writes `portfolio-limits.md`. The end-to-end desk run was not repeated with market data.
- **What we will not delegate again.** We will retain human control over portfolio risk thresholds, interpretation of missing financial data, and approval of any buy restriction; AI may implement and test the agreed rules.

## 2026-12-09: a portfolio check beside the desk's rating, and what the AI got wrong building it

- **What the AI got wrong.** Claude Code wrote the portfolio check (`portfolio_fit.py`, the page's "Your portfolio"
  panel and their tests) from a member's specification, and made these mistakes on the way. (1) The holdings reader
  refused a quoted amount after a comma and a space, as in `ZZZA, "$1,250"`: Python's `csv` keeps the space, and
  then reads the quote as text. (2) `--check` given a relative path read it from the current folder, not from the
  repository root, and failed. (3) The first run reader opened a file before it checked that the run's
  `artifacts.json` listed it, so it could have read a file the run never sealed; the same order let it reach
  `sources/licensed/`, which it must never open. (4) Six tests were wrong, not the code: one expected a total of
  $100,000 where its own setup held $105,000; one expected a holdings file in a folder with no git to be read, which
  the privacy rule rightly refuses; one looked for the amount 12345 in the printed output and found it in the
  made-up run's name; one looked for the text "history." to prove that the page never touches the browser's history,
  and found the page's own comment; one expected a blank saved-check name to be refused, but the page's query reader
  drops a blank value, so the route rightly answered with the list; and one looked for a `name` attribute in a fixed
  slice of text that did not hold the whole tag, so it could not fail. (5) Files were first written with Windows
  line endings, and twice a shell command dropped a string's backslashes, which put real line breaks into code and
  stopped it from compiling. (6) A page test asked the page for the check's status over a socket while the check's
  own `--check` ran inside `desk_sources.no_fetch()`, which refuses every connection the process opens, so the test
  could have failed at random. (7) The page's first version differed from the specification in three places: it
  started the automatic check when only the cash was given, it stopped retrying after thirty refusals, and its
  waiting message did not say "waiting for the error review". One of its functions also kept a leftover `try` that
  did nothing. (8) To view the page, the AI started the main checkout's page instead of this branch's, because the
  preview tool reads the main checkout's launch settings. (9) Twice in the first session the AI ended its turn
  without working or reporting, and the member had to ask it to go on. (10) During the manual check, the AI saved a
  scratch file of hashes in the main checkout's folder instead of its own scratch folder. (11) Asked to run the desk
  end to end, the AI first pointed `desk.py --runs-root` at its own scratch folder, outside the repository. (12) Told
  by the member which name to write as the one who adopted the table, the AI asked again, citing `AGENTS.md` rule 1,
  without first checking that 73 commits on `main` already carry the member's surname as their author.
- **How it was caught.** (1), (2), (5) and five of the tests in (4) by the tests' own runs: a refusal where a result
  was expected, a failed `--check`, a test that failed on its own mistake, and code that did not compile. The sixth
  test in (4), (3), (6) and the leftover `try` by reading the code against the rule it serves. (7)'s three
  differences by comparing the page with the specification's page section, line by line. (8) by the port and the
  missing panel on the page it opened: it was stopped at once, and nothing on it was clicked. (9) by the member.
  (10) by reading the command's output: the file was moved at once. (11) by `desk.py` itself, which refused the
  folder ("must stay inside this repository") before the run began. (12) by the member, who asked why it was asking.
- **What changed.** The reader skips the spaces after a comma. `--check` reads a relative path from the repository
  root. The run reader opens only a file that `artifacts.json` lists and that is not under `sources/licensed/`, and
  records each file as it reads it. The six tests now test what they say, and their made-up amounts no longer occur
  in the run's name. Files are written with Unix line endings, and text that holds backslashes is written with the
  editor, not the shell. The page test waits on the job itself and asks the page only once the job has ended. The
  page follows the specification in the three places, and the leftover `try` is gone. To view this branch's page, a
  temporary entry went into the main checkout's git-ignored launch settings, which were then restored from a copy and
  compared byte for byte. After (8) and (10), `git status` showed the main checkout clean and on `main`. After (11),
  the run went to `_fx-desk-runs/`, a folder in this branch's worktree that this clone's `.git/info/exclude` hides
  from git, since no AI creates anything in `runs/live` or `runs/practice`. After (12), the name is written as the
  member gave it.
- **The copied parser.** The worksheet skill's copied parser, `skills/spinoff-worksheet/scripts/markdown_rules.py`,
  and its test were edited: `load()` returns one more key, `positions_count`, the count of positions it already
  read, and its test shows that no other key or value changed. `docs/pipeline-import.json` was not updated.
- **Decided by an AI, for the members to confirm.** The member who asked for the check delegated its open questions.
  Claude Code answered 23 of the 25 questions it raised about the action table, its lines and the limits fields by
  following the specification's text literally, with no new row or threshold. Gregory Kotsiviras answered one more
  on 2026-12-09 by reviewing and adopting the action table, and one is still open: a target under $100 prints "Buy
  about $0". The reason lines and the "what would change this" lines are the AI's drafts. The PR lists each question
  and its answer. No limits file exists, and no AI writes one, so every result is "Not computed: the limits file is
  missing" until a member writes `portfolio-limits.md`.
- **How we checked.** `check_all.py` passed on the content of every commit, with new tests on made-up runs, holdings
  and limits in temporary folders and an SEC transport that never reaches the network. The page was opened in a
  browser on a tracked live run with made-up holdings, and the command was run on the same run with made-up
  holdings: each saved "Not computed: the limits file is missing" with no SEC request, and each saved result passed
  `portfolio_fit.py --check`. Around the command's run, the run's files hashed the same before and after. The
  README's "one complete run in four" was counted on 2026-12-09 by reading the runs' `desk_run.json` and
  `verified_report.md` only: 4 of 15 complete group-desk runs have no single rating line that the check can read.
  On 2026-12-09 the desk ran end to end on this branch's code, on the same company as the tracked live run above:
  all six parts passed in about 11 minutes, and the run is complete, but it had no market data. The worktree has no
  `.venv-lseg`, so the LSEG reader could not start, and the run's P/E, the worksheet's view and its liquidity test
  are "not available" or "not computed" (the entry above, on the risk flags). Outside its folder only the desk's
  `closes_diagnostics.jsonl` changed, which `.gitignore` lists; the main checkout stayed clean, and its
  `runs/practice` still holds 26 folders.
- **Not done.** The specification's manual check, with a member's test list of real tickers and SEC lookups, waits
  for that list and the member's yes; the full check waits for `portfolio-limits.md`. `tests/test_page_findings.py`'s
  `/stop` test failed once in a full check with `ConnectionAbortedError` and passed five reruns in a row; a likely
  cause, not confirmed, is that `/stop` answers without reading its request body. It predates this change and was
  left as it is. The first run of the new page tests took 866 seconds and later runs about 10; the cause is unknown.
  The portfolio check on that fresh desk run is not done: the check reads only a direct child of `runs/live` or
  `runs/practice`, where no AI creates anything, so a member runs it from the page.
- **What we will not delegate again.** We will retain human control over portfolio risk thresholds, interpretation of missing financial data, and approval of any buy restriction; AI may implement and test the agreed rules.

## 2026-12-08: the page's new charts counted time twice and claimed more than the code guarantees

- **What the AI got wrong.** The first version of the page's "Report at a glance" (written with Claude Code)
  had faults that its own tests and a look at the page did not show. (1) The time chart added every file in a
  run's `timings` folder, but a code check or a price read is timed inside the role or data step that asked for
  it, so those seconds were in two bars and in the total. (2) Two lines of wording said more than the code
  guarantees: the marks chart said a row not marked correct is left out of the report, which is true of a group
  desk final report and not of an older base-desk report the page also shows, and the annual chart said its
  figures come from "the latest 10-K" when they come from the 10-K that run read. (3) A damaged run file could
  stop the route: a whole number of several hundred digits, a timing file whose name ends in a digit Python
  cannot read as a number, or seconds that add up past what a number can hold. (4) Figures were rounded after
  their unit was chosen, so a value just under a billion read "$1,000 million", and a small negative read
  "-0.0%". (5) On a phone the charts' text shrank with the chart.
- **How it was caught.** Six independent reviews of the uncommitted change, one each for security, the data
  module, the chart code, the tests, contrast and layout, and this repository's rules. Each finding was then
  checked by a second reviewer told to refute it. 21 of 24 findings were confirmed.
- **What changed.** A check or price read timed inside a part is taken out of that part, so the bars add up to
  the time recorded. The sentence about claims left out is shown only for a group desk final report, and the
  tiles are not drawn for a report whose figures the page cannot read. A number that is too large, not finite
  or not a number is left out, and the route still answers. Figures are rounded before their unit and sign are
  chosen. A chart is drawn at its box's own width.
- **How we checked.** Seventeen tests on made-up files (`tests/test_page_summary.py`), and the page viewed at
  desktop and phone width, in light and dark mode, on three tracked reports.
- **Not done.** No run was started from the restyled page, so its progress panel is checked only by the tests
  the page already had. A base-desk report saves its figures in another form and shows only the Verifier's
  marks.
- **What we will not delegate again.** We will not delegate final acceptance of user-facing claims, visual accuracy, or release readiness without a human comparing the interface with the specification and saved evidence.

## 2026-12-07: the error review's model call sent nothing, and its input left out the final report

- **What the AI got wrong.** Three faults in the error review, all older than the change that starts a review
  from the page. (1) The review calls a model through `lab03_app.Model`, which was written for the `anthropic`
  package that `requirements.txt` pins. The group desk's environment (`requirements-pipeline.txt`) installs an
  older one through CrewAI, and its `stream()` has no argument named `output_config` or `fallbacks`. The call
  stopped with a `TypeError` before anything was sent. The tests used made-up models and never met the real
  client. (2) The model input put `report.md`, `ratios.json`, `facts.json` and filings saved under the base
  desk's names first, then every earlier review, then all other files by the alphabet. A group desk run saves
  `final_report.md`, `calculated_facts.json`, `10-K.txt`, `10-Q.txt` and `earnings_release_Ex99-1.txt`, so the
  size limit could be reached before the published report was added. An earlier review was sent twice, under
  its folder name and under the name it had before reports moved into run folders. Each file left out or cut
  got a notice of its own. (3) The calculation check looked for `ratios.json` only, so a group desk run got
  "No valid saved ratios list" and none of its calculations was redone.
- **How it was caught.** A teammate ran two practice companies from the page on 2026-12-07 and reported that the
  review printed "Model review unavailable (TypeError)" and 142 notices beside three confirmed findings. That
  run's folder is on the teammate's computer and was not read for this change. Both faults were reproduced here
  without a model call: on the group desk's environment the unchanged client raised the `TypeError` with
  nothing sent, and on a saved practice run of the same day (practice runs are not in the repository) the input
  left out `final_report.md` and `verified_report.md` and added 110 notices.
- **What changed.** `start_stream` in `lab03_app.py` puts a field the installed `stream()` does not name into
  the request body through `extra_body`; with the transport replaced by one that answers by itself, both
  packages produced a request with the same fields and the same beta header. The input is now built in this
  order: the final report, the code's saved numbers, the filings, the run's other top-level files, its folders,
  earlier reviews, the hook's records. Beside a final report, the verified report and the team's report wait
  with the other files, because the final report repeats them. The final report and the numbers go in whole.
  The total limit rose from 160,000 to 360,000 characters, on the order of 90,000 tokens, so a model review
  costs more than it would have. One text saved in two places is sent once. There is one notice for each kind
  of gap, and it names the files or counts them by folder. When the model call fails, the notices about an
  input no model read are dropped with the model's findings. For a run with `calculated_facts.json` the review
  redoes each metric from its printed formula, by the rule the hook uses (`calculation_difference` in
  `desk_hook.py`), and reports each one that differs.
- **How we checked.** Twenty-five tests on made-up files (`tests/test_review_model_input.py`): the same request on
  the older and the newer package's `stream()`; the final report, the numbers and the three filings inside the
  input and ahead of earlier reviews; every file either sent whole or covered by a notice; one notice where
  there were dozens; a metric that differs from its formula reported with its line; and the hook refusing the
  same file by the same rule. On the saved practice run the input now holds the final report whole, the
  numbers, the release whole and windows of the 10-K and 10-Q, with four notices in place of 110. No earlier
  review fits beside them on that run; their error headings are still sent as leads, as before.
- **Not done.** No model review was run from this code: that the API accepts the request from the older
  package, and that a model's review of the larger input is better, are not shown. The three role drafts the
  teammate's run rejected for typing a year were recovered by the desk's own check and are not changed here.
  The fallback for a failed model call still catches every kind of error, so a fault in the code reads
  as "unavailable". The check of a metric redoes its printed formula and does not trace the formula's inputs
  to the filing.
- **What we will not delegate again.** We will not treat an automated error count or model judgment as a verified finding. A human will inspect the cited source, reproduce material calculations, and approve classifications.

## 2026-12-07: one UI Run also starts intelligent error review

- The user expected one click to produce the research report and both error-review documents. The old
  Run button launched only desk.py, so the AAPL practice had no review until a coding agent started one.
  The page now starts a review job on the server after the research process exits. Browser polling is
  not responsible for starting it, so closing a tab cannot skip the review.
- The UI displays research and review progress separately. A successful final report becomes downloadable
  while review continues. Both review downloads appear on completion, and refreshing a page resumes
  polling. New research or manual review requests wait for an active automatic review.
- Saved failed and terminated runs are reviewed too. desk.py announces its saved folder before executing
  stages so Stop cannot lose that association. The UI keeps the first announced folder and validates its
  location and selector. Missing evidence folders produce a clear review-start error. No other run is selected.
  Research exit codes, saved statuses, views, files and timestamps are preserved. Review failures do not
  change research success into research failure, or failed research into success.
- Model-assisted review is enabled by default in the Run form. It uses the existing review provider and
  can add API time and cost. Disabling it keeps code checks. A configuration, provider or model-response
  failure still publishes both reports from code checks with explicit incomplete-semantic-review warnings.
  Raw provider errors and credentials are not sent to the page. Publication failures are reported separately.
- An existing record number is retained from either report. New records use the next number in the
  live/practice history. Reports append numbered revisions. Manual saved-run review and all CLI commands
  remain available; CLI research does not automatically start review. Stopped-run metadata can use the
  original saved start time when no report exists.
- Nine initial synthetic tests reproduced the absent automatic handoff and missing option validation.
  All 16 workflow tests now pass, including HTTP requests, a stubbed provider, exact original-file
  preservation, stopped runs, API failure, publication failure, record numbering and revisions. The Node
  test executes the actual browser functions for progress, downloads, model warnings, research failure,
  review failure and refresh without sending another POST. No research or provider request is made by tests.
- Two implementation details were caught during validation. Printing the folder early exposed an older
  ticker test double that lacked DeskRun.run; its fixture now supplies that field. A malformed model
  response could leave partial semantic proposals under a code-only warning. The fallback now restores
  the independent code findings and checks; a synthetic partial-response test verifies this boundary.
- Required check_all.py ran 1274 tests, with two skipped. The same two pre-existing Mac page-test issues
  remain: the Windows-only ntpath helper and the nested JSON error-message expectation. Hooks, both
  skills, both seeded checks, the offline live-record check and the public scan passed. The focused
  error-review suite passed 41 tests; run-control passed 37 tests. No native Windows rerun is claimed.
- Restarted the idle UI at its existing local address and checked that it serves the automatic-review
  controls and the existing AAPL reviews. All 38 recorded existing reports and AAPL artifacts retained
  their exact bytes and timestamps. No paid practice rerun or live-record repair was performed.
- AI assistance: OpenAI Codex. The team confirms that a human reviewed and verified the documented evidence and findings.

## 2026-12-03: readable fields in human and AI error reports

- The user found that the downloaded Bloom Energy AI prompt rendered each finding as a large block.
  Adjacent Markdown lines were joined into one paragraph. Both report templates now give each field
  a bold label and a blank line. Code location, observed behavior, cause and effect remain separate fields.
- Evidence uses a separate list. AI metadata uses separate paragraphs, introductory instructions use
  bullets, and correction instructions use numbered steps. Error groups, identifiers, cause certainty,
  evidence and the rule against corrections for unconfirmed findings are preserved.
- The generated footer names the review software and recorded analysis model. The software-generated footer does not itself certify human source verification; the team separately confirms human verification of the documented findings. The associated footer assertion checks the software attribution requirement.
- Two synthetic tests first reproduced the paragraph-merging problem. They now pass by parsing the rendered
  Markdown, checking separate labelled paragraphs, individual instruction items and preserved evidence.
  All 38 review tests and all three footer tests passed.
- Created human, AI and shared-findings revision 2 for the Bloom Energy practice record from its existing
  shared findings. The two confirmed findings, one unconfirmed finding, identifiers, review time, checks
  and limits are unchanged. Added separate formatting metadata that explicitly disclaims a new evidence
  review. The original research artifacts, original reports and downloaded original retained their contents
  and timestamps. A separately named copy of the new AI revision was saved to Downloads.
- The running UI opens the new revision with separate field paragraphs. Both revised downloads returned
  HTTP 200 and matched their saved files. No research rerun, provider call or financial-error repair occurred.
- Required check_all.py ran 1093 tests, with two skipped. The same two earlier page-test problems remain:
  the Windows-only ntpath helper referenced on macOS and the nested JSON error-message expectation.
  Hooks, both skills, both seeded checks, the offline live-record check and the public scan passed.
- AI assistance: OpenAI Codex. The team confirms that a human reviewed and verified the documented evidence and findings.

## 2026-12-03: open and download saved error reviews from the page

- The user found that the UI did not offer downloads for existing intelligent review reports. The earlier
  implementation exposed only the completed ReviewJob held in server memory. Reviews written from the
  command line or coding-agent session were inaccessible from the page, including after a server restart.
- Added a saved-review selector, a refresh control, and separate human-report and AI-prompt links. The
  newest saved review opens on page load. Reports in nested practice folders and numbered revisions are
  discoverable. Shortcuts above the run form and beside the final report lead to the review downloads.
- The saved-review routes read existing Markdown. Opening or downloading a report does not start a review,
  call a provider, execute repairs, or create another revision. The human report shows the saved error groups
  and evidence. Missing companion reports are disclosed and have no download link.
- Downloads retain the original bytes and UTF-8 filenames. Only error-report filenames inside this
  repository's run folders are eligible. External paths, network paths, symbolic-link documents, unrelated
  files, and a report requested with the wrong kind are rejected. The current-job download URLs still work.
- Selecting another report clears the previous links. A delayed response cannot restore an older selection.
  The generated review display attributes the actual review model; the team separately confirms human verification of the documented findings.
  Updated its footer assertion to avoid presenting automated review as human review; human verification is documented separately in this log.
- Four new synthetic HTTP checks failed before implementation because saved reviews returned HTTP 404.
  All 11 review-page tests now pass, including six new HTTP tests and a Node test of the actual page script.
  The JavaScript test covers startup, report switching, missing documents and delayed responses. The six
  existing final-report download tests and 12 existing page tests also passed. No full browser test or
  native Windows execution is claimed.
- Required check_all.py ran 1091 tests, with two skipped. Its two pre-existing page-test problems remain:
  a Windows-only ntpath helper referenced on macOS and the deeply nested JSON error-message expectation.
  Hooks, both skills, both seeded checks, the offline live-record check and the public-file scan passed.
- Restarted the idle local UI at its existing address. Its saved-review list contains 15 reviews. Both
  latest Costco downloads returned HTTP 200 and exactly matched their saved files. Verified that all 29
  existing error reports and the latest Costco status, final report and view retained bytes and timestamps.
- AI assistance: OpenAI Codex. The team confirms that a human reviewed and verified the documented evidence and findings.

## 2026-12-01: Google AQ. and original AIza key formats

- The user requested support for AQ. Google authorization keys while retaining original AIza keys on
  Mac and Windows. The earlier local prefix check rejected the new format before contacting Google,
  even though a direct Google model-metadata lookup accepted the same credential.
- Added dependency-free api_keys.py as the shared source of provider prefixes and key-shape checks.
  lab02_desk still exports provider_of for existing callers. The group startup check, legacy provider
  routing, check_env.py, and the interactive set_keys helper now recognize both Google formats.
  Bare prefixes, whitespace inside a key, and key/model provider mismatches remain rejected.
- Updated the public-file scan for long AQ. credentials, including dotted payloads. Both formats are
  checked in UTF-8 and UTF-16 fixtures without echoing full keys. No credential format is treated as
  proof of live API access or generation quota.
- Ten new synthetic tests failed before the change and now pass. They exercise provider recognition,
  startup validation, helper save/read behavior, Mac LF and Windows CRLF files, legacy Windows UTF-16
  conversion, Gemini request headers, mocked online metadata checks, and public-file scanning.
- Actual check_env.py was retested with the user's previously authorized updated Analyst configuration
  copied temporarily into the group. SEC and Google model-metadata checks passed, with no generation
  request. The original group configuration was restored exactly. Credentials and identity were not
  displayed. Its separate legacy LSEG warning remains because it checks the main Python rather than
  the isolated LSEG environment; this task does not change that behavior.
- Required check_all.py ran 1007 tests, with two skipped. The same two earlier page-test issues remain:
  the Windows-only ntpath helper used on macOS and the deeply nested JSON error-message expectation.
  Hooks, both skills, both seeded checks, offline record checks, and the public-file scan passed.
  Windows file-format behavior was tested on this Mac; no native Windows execution is claimed.
- No saved research run, view, historical error report, authored method, persona, or factor was changed.
- Reference: https://aistudio.google.com/docs/api-key (standard and authorization keys).
- AI assistance: OpenAI Codex. The team confirms human review and verification of the documented evidence and findings.


## 2026-11-30: download completed reports from the page

- The user requested a download button for the report displayed after a successful run. Added
  Download report beside the final-report heading. Selecting an eligible saved report enables the same link.
- The new /report/download route reuses safe_report, so it serves only reports already eligible for
  viewing. Group runs must be complete and name their final report; intermediate team reports and
  failed/running finals are not downloadable. Existing commands and review downloads are unchanged.
- Downloads preserve the exact saved Markdown bytes and verification marks. The attachment header
  supports UTF-8 filenames. Loading another report, failed loading, and starting a new run clear the
  previous link. Out-of-order report responses cannot replace the latest selected report or link.
- Six HTTP tests use made-up reports and temporary folders. Before the route existed, the success and
  unreadable-file cases failed. After implementation, all six passed, including unchanged file bytes
  and timestamp, incomplete-run rejection, arbitrary-path rejection, and Unicode filenames.
- A local Node harness exercised the page's actual download/display functions with mock responses:
  success, failure, out-of-order selection, and reset while loading passed. This is a JavaScript state
  check, not a full browser end-to-end test. No research run or provider call was used for this change.
- Required check_all.py ran 997 tests (two skipped). The six new download tests and the UTF-8 checks
  passed, as did hooks, both skills, both seeded checks, the offline record check, and the public scan.
  The main suite still has the two previously observed page-test issues: the Windows-only ntpath helper
  on macOS and the deeply nested JSON error-message expectation. Neither was changed in this task.
- AI assistance: OpenAI Codex. The team confirms that a human reviewed and verified the documented evidence and findings.


## 2026-11-21: independent LSEG environments for Mac and Windows

- The user requested shared setup, local provisioning, readiness checks, and Windows teammate instructions.
  The NVIDIA practice had confirmed FileNotFoundError for the absent group-local LSEG interpreter.
- Updated requirements-lseg.txt from its old same-environment installation guidance to an isolated
  Python 3.13 worker, pinning the SDK and installed dependencies. Created .venv-lseg on this Mac;
  installation, pip check, SDK import, and timezone import passed. The desk environment was not modified.
- Created a private, ignored group-local .env from the previously authorized credential source, copying
  only SEC_USER_AGENT, API_KEY, MODEL, and LSEG_APP_KEY. No credential values were displayed. Runtime
  commands now use the independent local copy; no runtime path was added to the personal repository.
- Added check_lseg.py: offline executable/import/version/timezone checks by default; --session opens
  and closes a desktop connection without requesting prices. SDK logs and raw errors are not printed.
  The process deadline is 45 seconds. check_pipeline.py reports the optional offline reader readiness.
- The Mac desktop session opened and closed successfully. This is not a price or entitlement test.
- The hit-rate command's legacy closes reader still imported the SDK in the main desk Python. It now
  delegates its unchanged query to the selected LSEG worker when that Python lacks the SDK. Tests
  check the date/source protocol, secret handling, and prevention of recursive worker launches.
  CSV behavior and cached reactions were not changed.
- Windows Python 3.13 binary dependency resolution passed. Windows execution and member-specific
  Workspace access still require each teammate's local validation. docs/lseg-setup.md contains exact
  Mac and Windows commands and notes the distinction between session readiness and price availability.
- Validation on macOS/Python 3.13: main 443, hooks 74, worksheet 38, seeker 103 tests passed (658 total).
  The required live_record.py --offline --no-save check and git diff --check passed. Existing saved
  records, views, and error reports were not changed. No research rerun was launched for this setup.
- AI assistance: OpenAI Codex. The team confirms human review and verification of the documented evidence and findings.


## 2026-11-21: Walmart required reads and guidance endpoints

- User authorized corrections for E-7d2edb79c27e and E-a057b27e8b54 after the Walmart practice stop.
  Original run: runs/practice/WMT_practice_20261121_145335/WMT_2026-11-21_14-53-35.304376.
  No original Walmart artifacts or error reports were changed and no new paid run was launched.
- The model's reasons for skipping the structured outputs and selecting a spending-increase figure
  remain unknown. These corrections address the observed behavior without assuming a hidden cause.
- AssignedFiles still rejects unread or changed files. A dedicated missing-read exception lets the
  caller send the exact omitted filenames back for one correction. Raw replies and read failures
  are saved. Repeated omissions and all other access failures still stop the run.
- Synthetic tests first reproduced rejection of drafts-only access and the absence of recovery.
  A seeded real CrewAI tool loop now reads three drafts, receives feedback, reads the three JSON
  files, and passes the unchanged completeness check. No provider or SEC call is needed.
- Literal citations previously allowed two individually real values to be assembled into a false
  guidance range. Synthetic tests first showed the mixed-endpoint range was accepted. Code now
  requires an explicit guidance pair to occur as a range on the same saved source line. It rejects
  mixed metrics, unrelated same-line values, reversed endpoints, and unsupported inherited claims.
  The existing repair loop can correct the range or omit the failing line. Actual period-to-period
  comparisons outside guidance sentences remain allowed.
- Scope limit: this checks explicit placeholder pairs in guidance/projection/outlook sentences.
  Valid ranges split across source lines may be rejected. It is not a general semantic verifier.
- Validation on macOS/Python 3.13: main 433, hooks 74, worksheet 38, and seeker 103 tests passed.
  The required live_record.py --offline --no-save check and git diff --check passed.
  No real-model rerun was used to claim that every future response will be correct.
- AI assistance for this change: OpenAI Codex. The team confirms that a human reviewed and verified the documented evidence and findings.


## 2026-11-20: remaining Windows portability issues

- The November 19 teammate run documented six remaining Windows test failures. The Mac-only LSEG worker
  default also prevented the Windows helper from launching. This work addresses those compatibility
  issues, without changing financial rules, Verifier policy, or saved runs.
- Symlink security tests still create actual symlinks. Only permission/unsupported-operation errors
  skip those tests. Ordinary secret and excluded-file checks run independently. File and directory
  symlink exclusion remain separate checks.
- Seeded CrewAI child processes and the LSEG worker explicitly use UTF-8 for output. This avoids a
  Windows code-page mismatch between the parent and child.
- Offline test guards permit numeric loopback addresses for local event-loop sockets. Both connect
  and connect_ex reject external addresses and hostnames. Regression checks exercise a real loopback
  socket and event loop, plus blocked synthetic external addresses. No provider call is used.
- The LSEG helper selects this repository's .venv-lseg/Scripts/python.exe on Windows and
  .venv-lseg/bin/python on macOS/Linux. An explicit LSEG_PYTHON still takes precedence. Path-selection
  tests simulate both platforms without an LSEG connection or credential access.
- Validation: main suite 365 passed; hooks 69 passed; worksheet 30 passed; seeker 103 passed.
  The required live_record.py --offline --no-save check and git diff --check passed.
- Validation runs on macOS/Python 3.13 only. A real Windows test run remains necessary; simulated
  Windows path selection does not establish full Windows compatibility. No original run was changed.
- AI assistance for this change: OpenAI Codex. The team confirms human review and verification of the documented evidence and findings.


## 2026-11-19: timestamped predictions and COST practice

- Added a code-owned first prediction record with canonical direction, actual filing acceptance,
  save time, and an explicit close-to-close reaction window. The worksheet report repeats that record.
  Window calculation handles holidays, early closes, and UTC offsets. No historical view was backfilled.
  A failed new ticker run saves `not computed` when it has not produced a prediction.
- Tests establish the save-time clock, report consistency, first-record preservation, unavailable
  filing behavior, and reaction-refresh preservation. Saved reactions record the view hash. The table
  rejects a changed view instead of silently scoring a different prediction.
- The user authorized use of the personal `.env` for this practice. A temporary group copy was used
  without displaying credentials and was removed after each invocation. No personal code was called.
- First COST attempt stopped at the seeker: the bounded screen contained no ranked ticker. The
  limited screen was explicitly partial. It is not evidence that no spinoffs exist. A separate direct
  COST attempt used that saved local registry through the supported command; the first failure remains.
- The direct COST attempt stopped at the team hook after a Verifier rejection of the claim
  `approximately $500 [10-K.txt:L1022]`. The recorded reason is a missing millions-of-dollars unit.
  This is documented as a confirmed process failure and an unconfirmed financial units error.
  No claim, source, verification mark, or failed outcome was repaired.
- The run did not reach the worksheet. Its failed-run view is `not computed`, saved at
  `2026-11-19T16:31:21.623980-05:00`. The filed release was accepted at
  `2026-09-24T16:17:37-04:00`; the first post-filing close was September 25 at 16:00 Eastern.
  The table therefore flags `after` and excludes the run. Reaction lookup returned no prices because
  the closes reader reported that its optional `lseg-data` dependency was missing. That was documented,
  not corrected. The table is not a hit or miss and makes no prediction-accuracy claim.
- Human reports, AI prompts, source evidence, and the hit-rate table are saved with the practice
  attempts under `runs/practice/COST_prediction_check_20261119_162639/`. Original live records remain unchanged.
- **What we will not delegate again.** We will not treat an automated error count or model judgment as a verified finding. A human will inspect the cited source, reproduce material calculations, and approve classifications.

## 2026-11-19: copy the personal pipeline into the group repo

- The user clarified that the group needs independent copies of every component previously reached
  through the personal repo. Copied the joined command, team and Verifier, claim contracts, hook,
  saved-source helpers, closes reader, two skills, and their supporting tests. Source paths and hashes
  are recorded in `docs/pipeline-import.json`. No personal credentials, run results, or registry were copied.
- Copied the existing authored factors, worksheet method, worksheet persona, and pipeline role inputs
  without rewriting them. Tests compare their hashes with the source-copy manifest. The legacy group
  team and role inputs remain intact. New pipeline runs use the separate `pipeline_roles` snapshots.
- Replaced workspace-level skill/helper lookups and personal-repo configuration paths with group-local
  paths. The page and double-click launchers run this repo's `desk.py`. It shows a final report only
  after successful pipeline completion. Failed stages and their evidence remain saved.
- Integration errors caught offline: an edited help string needed different quoting; imported tests
  assumed a real `.env`; a claims test loaded a personal saved-company fixture; a copied smoke helper
  was missing; and a fixture's newly flattened rules path already had a parent directory. Corrected
  the integration and test setup without changing live financial outputs or financial decision rules.
- CrewAI 1.15.34 supports Python below 3.14 and has different Anthropic SDK constraints from the old
  environment. Created `.venv-desk` with Python 3.13 and `requirements-pipeline.txt`; left `.venv` intact.
  The new worksheet's provider limitation and Unix file locks are inherited, not claimed as resolved.
- Added an isolation test that runs the seeded pipeline in a temporary group-only checkout with no
  personal repo or workspace skills. Adapted the hit-rate reader to the copied worksheet's saved view
  schema without changing earlier views. The reviewer reads new failed pipeline status accurately.
- Validation: 346 group/pipeline tests, 103 seeker tests, 29 worksheet tests, and 69 hook tests pass
  (547 total). The CLI path rule was tested before implementation. It prevents command inputs and
  replay/storage paths from crossing the group repository boundary.
- No new real live run was launched. Original Cisco and NVIDIA research artifacts remain unchanged.
  The fact that offline tests pass does not establish a successful real-provider final report.
- **What we will not delegate again.** We will not delegate final acceptance of user-facing claims, visual accuracy, or release readiness without a human comparing the interface with the specification and saved evidence.

## 2026-11-19: restore repository independence

- Traced the cross-repository page integration to commit `110217d`. That change launched a neighboring
  repo's desk command, used its configuration, and exposed its completed runs through this page.
  The earlier decision-log entry describes the integration. The user explicitly requires separate repos.
- Restored the page to this repository's `team.py`, local setup checks, local report paths, and local
  run arguments. Preserved the Intelligent Review Assistant and its run-local report placement.
- The earlier implementation reused an external joined pipeline instead of keeping this repo independent.
  Repository path inspection and git history exposed the dependency. Tests now check the local subprocess
  target and reject review/report paths outside the repository. No neighboring repository was changed.
- The seeker, worksheet, hook, and full pipeline remain missing from this repo; the page no longer
  presents those external capabilities as available here. Original live records remain unchanged.
- **What we will not delegate again.** We will not delegate final acceptance of user-facing claims, visual accuracy, or release readiness without a human comparing the interface with the specification and saved evidence.

## 2026-11-19: keep review reports with each live record

- The user changed the location requirement: both the human error report and AI prompt now belong
  directly inside each live run folder. The reviewer appends these files and preserves original research
  artifacts. Existing reports get numbered revisions. Shared findings remain in `docs/error-review-findings`.
- Moved four existing report files without changing their contents. The migration manifest records
  their old and new paths and hashes. Shared findings metadata now points to the moved files. History
  discovery searches the live-run folders recursively and retains old citation aliases.
- NVIDIA lacked an AI companion. Created one from its existing human report, preserving its confirmed
  and unconfirmed classifications. It explicitly states that this was a format conversion, not a new
  factual review. No underlying desk error was repaired.
- A new path test initially compared a resolved macOS temporary path with its unresolved `/var` alias.
  The test now compares resolved paths. Tests cover colocated reports, recursive history, unchanged
  original bytes and timestamps, numbered revisions, and page downloads.
- **What we will not delegate again.** We will not delegate final acceptance of user-facing claims, visual accuracy, or release readiness without a human comparing the interface with the specification and saved evidence.

## 2026-11-17: intelligent error review

- Built a saved-run review command, one human report, one AI prompt, and shared findings. The installed
  `desk-error-review` skill explains the evidence and classification contract. The page starts a separate
  review and downloads both reports. No review action repairs or reruns the desk.
- AI mistake during implementation: one synthetic wrong-value fixture accidentally contained an
  additional wrong growth calculation. The evaluation reported an apparent false alarm. Inspection
  showed that the second calculation error was real. The fixture now keeps growth consistent to isolate
  value selection. This changed the practice fixture, not any live desk artifact.
- A second initial test assumed a fixed order for model documents. The documents are deliberately
  ordered by relevance. The test now selects the document by its identity instead of list position.
- The Cisco review confirms only the empty saved partner-check field. The valuation assertion and the
  historically reported connection failure remain unconfirmed. The original traceback is unavailable.
  Earlier report statements are leads, not automatically established current errors. The historical
  display failure could not be checked and was not promoted to a confirmed finding.
- Synthetic evaluation and HTTP tests cover calculations, parsing, missing evidence, evidence references,
  classifications, revisions, active-run behavior, downloads, and preservation of original files. The
  evaluation does not measure model semantic accuracy. No original live report or prior error file was changed.
- **What we will not delegate again.** We will not delegate final acceptance of user-facing claims, visual accuracy, or release readiness without a human comparing the interface with the specification and saved evidence.

## 2026-11-16: hit-rate command and missing view evidence

- The existing saved live report has a run timestamp and an advisor recommendation, but no explicit
  timestamped directional worksheet view. Neither field establishes when a directional view existed.
  `hit_rate.py` reports that view as `not computed`; it does not reconstruct or backdate it.
- The initial environment check used system Python rather than a project virtual environment. Six test
  modules could not import because anthropic, markdown, and langgraph were absent there. Creating `.venv`
  and installing the pinned requirements made all original 160 tests pass. This was an environment
  selection error, not evidence of a live desk calculation failure.
- During implementation, checked that a fixed 4 PM cutoff would misclassify a holiday-week early close.
  The hit-rate command uses an exchange calendar instead. Synthetic tests cover the holiday, early
  close, exact cutoff, future close, missing prices, exclusion rules, and unchanged saved view/reaction.
- Reaction definition used: percentage change from the last official close at or before acceptance to
  the first official close strictly after it. No live report or existing desk error was corrected.
- **What we will not delegate again.** We will not delegate final acceptance of user-facing claims, visual accuracy, or release readiness without a human comparing the interface with the specification and saved evidence.

What our AI agents got wrong, how we caught it, and what we changed. The product manual's decision log is
written from this file. Add an entry on the day you catch something. Name the filing, so a reader can open it.

The last line of each entry, "What we will not delegate again", records a proposed delegation boundary based on the documented issue. The team reviews and adopts these judgments as its own.

## 2026-11-11: a live probe of the base desk on six companies

We ran the seven data steps, with no model and no price, on six companies that reported in the week of
November 9. Then we ran the full agent team on one of them. Entries 1 to 4 came from that.

### 1. The quarter's revenue came from a guidance table

- **What the desk printed.** For the earnings release in 8-K 0001628280-26-056699 (Applied Materials,
  Exhibit 99.1, accepted 2026-08-13 16:03:36 ET), step 6 chose the row `Total revenue | $10,250 | +/- | $500`
  and printed `Quarter revenue growth = 10,250 / 500 - 1 = 1950.00%`.
- **What the filing says.** That row is in the release's "Business Outlook": the midpoint and the range of
  the next quarter's guidance. The statement of operations in the same exhibit has
  `Revenue | $9,115 | $7,302 | $24,037 | $21,568`, under "Three Months Ended July 26, 2026 | July 27, 2025".
- **How we caught it.** Step 6 prints the lines above the row it chose. The lines said "Business Outlook".
- **Cause.** Step 6 looks for a row that starts with "Total revenue" in the whole release before it looks
  for a row that starts with "Revenue" in the income statement.
- **Status.** Fixed on 2026-11-11 (F2). The desk reads claims 9 to 11 only inside the release's income
  statement, and it chooses the columns by their dates. On this release it now reads
  `Revenue | $9,115 | $7,302 | $24,037 | $21,568` and prints growth of 24.83%. Entry 12 gives the check.
- **What we will not delegate again.** We will not delegate final acceptance of user-facing claims, visual accuracy, or release readiness without a human comparing the interface with the specification and saved evidence.

### 2. Debt to equity was printed as 0.000 for a company with debt

- **What the desk printed.** For the 10-K 0001049521-26-000045 (Mercury Systems, fiscal year ended
  2026-07-03), step 4 printed `Not found for that fiscal year: long_term_debt, current_debt`, and step 5
  printed `Debt to equity: 0.000`.
- **What the filing says.** The balance sheet in that 10-K has the row `Long-term debt | 441,500 | 591,500`
  (in thousands).
- **How we caught it.** The two printed lines do not agree: step 4 said it found no debt fact, and step 5
  printed a ratio. We then opened the balance sheet.
- **Cause.** Step 5 reads a missing fact as zero. The company tags that row `us-gaap:SecuredLongTermDebt`
  (441,500,000 at 2026-07-03 in its XBRL company facts), and that tag is not in the desk's list.
- **A second case.** The same 0.000 appeared for Sonos (10-K 0001314727-25-000090, fiscal year ended
  2025-09-27). There, the company facts hold no debt liability at that date. The only tags with "Debt" in
  their names are debt securities the company owns, which are assets. The 0.000 may be right, but no fact
  states it, so the desk had no support for it. A search for tags by the word "Debt" would be a new error.
- **Status.** Fixed on 2026-11-11 (F1). For both companies the desk now prints
  `Debt to equity: unavailable (no long-term debt fact at the fiscal year end under the tags the desk reads)`.
  Entry 9 gives the rule and the evidence for it.
- **What we will not delegate again.** We will not delegate final acceptance of user-facing claims, visual accuracy, or release readiness without a human comparing the interface with the specification and saved evidence.

### 3. The run stopped on a release labelled EX-99

- **What the desk printed.** For 8-K 0001740332-26-000029 (Resideo, accepted 2026-11-10 16:12:00 ET):
  `Desk stopped: Could not locate the 8-K's Exhibit 99.1 in the SEC filing directory.`
- **What the filing says.** The filing's index page lists the release with the type `EX-99`.
- **How we caught it.** The run ended with exit code 1 and no report.
- **Cause.** The desk looks for the label `EX-99.1` only.
- **Status.** Fixed on 2026-11-11 (F3). The desk takes the first Exhibit 99 that holds an income statement.
  On this filing it now reads `rezi-20261003prexhibit99.htm`, and the seven steps finish.
- **What we will not delegate again.** We will not delegate final acceptance of user-facing claims, visual accuracy, or release readiness without a human comparing the interface with the specification and saved evidence.

### 4. The Verifier marked nine correct numbers wrong or unsupported

- **What the desk printed.** A full run on Cisco (10-K 0000858877-26-000132, release in 8-K
  0000858877-26-000106) ended with `155 numbers: 146 correct, 1 wrong, 8 unsupported`.
- **What we found when we read the nine lines.** The numbers are right. The Verifier is wrong about them:
  - "free cash flow fell 3.92%" was marked wrong. The arithmetic is 12,767.0 / (14,193.0 - 905.0) - 1 =
    -3.92%. The Verifier compared the report's 3.92 with its own -3.92 and did not allow for the word "fell".
  - Six marks are on the change in operating margin (3.51 points = 24.27% - 20.76%) and in net margin
    (2.98 points = 20.95% - 17.97%). The desk's calculator computed them in code, but the report printed
    the calculation with names, not numbers, so the Verifier could not redo it.
  - One mark is on "less than 2%". The model that lists the numbers dropped "less than", and the model
    that checks the line then said the filing does not state "2%".
  - One mark is on a sentence that repeats 3.51.
- **How we caught it.** We opened each flagged line, read the source it quotes, and redid the arithmetic.
- **Why it matters.** A verifier that flags correct numbers costs as much as one that misses wrong ones.
  A reader who trusts the marks would correct a right number.
- **Status.** Fixed on 2026-11-11 (F4). On the same saved report the fixed Verifier marks 150 of 150 numbers
  correct. We also sent the first run's own list of 155 numbers through the fixed code, with no model call:
  154 correct and 1 unsupported. That one is the "less than 2%" line, which needs the model. Asked about
  "less than 2%" and not "2%", the model now answers that the line states it.
- **What we will not delegate again.** We will not treat an automated error count or model judgment as a verified finding. A human will inspect the cited source, reproduce material calculations, and approve classifications.

### 5. The coding agent reported those nine marks as errors before it read them

- **What happened.** Claude Code summarised the same run as "1 wrong, 8 unsupported" numbers that
  "stay in the report", and listed it as a threat to the audit. It had read the counts, not the lines.
- **How we caught it.** The agent read the nine lines for this log and found that the numbers were right.
- **What we changed.** A count of marks is not a finding. Open the lines before you report them.
- **What we will not delegate again.** We will not treat an automated error count or model judgment as a verified finding. A human will inspect the cited source, reproduce material calculations, and approve classifications.

### 6. The README described personas that the files do not contain

- **What happened.** The base desk's README said that each file in `roles/` states a persona in six
  parts. The three analyst files are short lists of rules.
- **How we caught it.** We read the README beside the files.
- **Status.** Open. The course says no AI writes a persona. Each member writes one by hand.
- **What we will not delegate again.** We will not treat an automated error count or model judgment as a verified finding. A human will inspect the cited source, reproduce material calculations, and approve classifications.

## 2026-11-11: setting up this repository

### 7. Two things worked only on the first computer

- **A test needed a folder that a fresh clone does not have.** `tests/test_page.py` wrote into `output/`,
  which the base repository committed and this one ignores. The test now makes the folder.
- **Version ranges gave a stranger different packages.** A fresh install from the base desk's
  `requirements.txt` gave anthropic 2.8.0 and langgraph 1.2.20; the computer the desk was built on had
  2.3.0 and 1.2.19. `requirements.txt` now names the exact versions of a run that ended well.
- **How we caught it.** We ran the tests in the new, empty folder, and we installed the packages into a
  clean virtual environment.
- **What we will not delegate again.** We will not delegate final acceptance of user-facing claims, visual accuracy, or release readiness without a human comparing the interface with the specification and saved evidence.

### 8. The first clone from GitHub did not install

- **What happened.** After the first push, the coding agent cloned the repository into a deeply nested
  folder and followed the README. The install stopped with `Could not install packages due to an OSError`
  and a hint about Windows Long Path support. Six test files then failed to load.
- **Cause.** One pinned package has a file whose path is 138 characters inside the repository folder.
  Windows allows 260 characters for a whole path. The clone folder's own path was 126 characters.
- **How we caught it.** We followed the README from a clone of the public repository, not from the
  folder the files were written in. In a folder with a 109-character path the same steps worked, and
  all 87 tests passed.
- **What we changed.** The README tells a Windows reader to keep the path short, and names the error.
- **What we will not delegate again.** We will not delegate final acceptance of user-facing claims, visual accuracy, or release readiness without a human comparing the interface with the specification and saved evidence.

## 2026-11-11: the three fixes before the first live run

### 9. The tag for total long-term debt is not always the total

- **What we planned.** Read long-term debt as the noncurrent part plus the current part, and stop when the
  tag for the total, `LongTermDebt`, does not equal that sum.
- **What real filings show.** Before we wrote the rule, we read the debt facts in the latest 10-K of 17
  companies: the six from entries 1 to 4, and the course's build-out set. Eight report all three tags. In five
  the total equals the two parts. In three it does not: the total is a figure from the debt note, and the two
  parts are the balance sheet's lines. The planned rule would have dropped a correct ratio for those three.
- **The rule now.** The two balance-sheet parts are the amount. A current portion of zero is a fact; a current
  portion that is missing is not zero. The total tag is never taken as the amount. It is used for one thing:
  when it equals the noncurrent part and no current part is reported, there is no current portion.
- **The result on the 17.** Debt to equity is stated for 12 and not stated for 5 (Mercury Systems, Sonos,
  Oracle, Dell, Super Micro). None is read as zero. Each of the five uses tags the desk does not accept, or
  reports one part only. A missing claim costs nothing in the audit; a wrong one fails it.
- **How we caught it.** We looked at real filings before we trusted a rule that sounded right.
- **What we will not delegate again.** We will not delegate final acceptance of user-facing claims, visual accuracy, or release readiness without a human comparing the interface with the specification and saved evidence.

### 10. The coding agent's memory of a tag's meaning was wrong

- **What happened.** Claude Code planned to accept `SecuredLongTermDebt` as a total that includes the
  current portion. SEC EDGAR's own description of the tag, in the company facts file, says "excluding the
  current portion".
- **How we caught it.** The survey for entry 9 printed EDGAR's description of every tag it found.
- **What we changed.** A tag enters the desk's list from EDGAR's description and from real filings, never
  from what a model remembers.
- **What we will not delegate again.** We will not delegate final acceptance of user-facing claims, visual accuracy, or release readiness without a human comparing the interface with the specification and saved evidence.

### 11. Found while we checked the fixes, and not fixed

- **EPS from continuing operations.** For the release in 8-K 0001740332-26-000029, the desk reads the row
  "Diluted earnings (loss) per share from continuing operations" as the quarter's diluted EPS. Claim 11 is
  GAAP diluted EPS. For a company with discontinued operations those are two numbers. Fixed with F2
  (entry 12): the desk now reads $0.08, the row for the whole company, not $0.14.
- **A restated number keeps its source whatever the sentence says.** The Verifier lets "fell 3.92%" take
  the source of "-3.92%" on another line. It would let "grew 3.92%" take it too. A known limit.
- **The list of numbers changes between runs.** From the same report, the model that lists the numbers gave
  155 in one run and 150 in the next. Both lists covered the same 68 lines.
- **Rounded inputs.** The desk prints amounts in $ millions with one decimal. For a company that reports in
  thousands, a ratio that a reader redoes from the printed inputs can differ in its last digit. Open.

## 2026-11-11: the quarter's rows (F2)

### 12. The release reader, checked on eight real releases

- **What was wrong.** The desk looked for a revenue row and a "Diluted" row anywhere in the release, and it
  took the first two figures of each row as this quarter and last year's quarter. Entries 1 and 11 are two
  of the errors that this made. A third: for one release it read no EPS at all, because the release prints
  `$ (0.04)` with a space after the dollar sign.
- **The rules now** (`release.py`, with no model). Find the income statement by its heading. Read the
  statement's header: its units, its periods, the date of each column. The quarter is the column with the
  newest date, and last year's quarter is the column one year before it. Read total revenue and diluted EPS
  for the whole company at those two columns. When a rule cannot be met, the claim is not stated, and the
  report gives the reason.
- **The check.** We ran the reader on the saved text of eight real releases: the six companies of the first
  probe, and two more from the course's build-out set. All eight gave the statement's own rows. Three
  changed: growth of 24.83% where the desk had printed 1,950.00%; EPS of $0.08 where it had printed $0.14;
  EPS of $(0.04) where it had found none. One release prints its own change column beside the figures, 58%
  for revenue, and the reader's 57.75% agrees with it.
- **What is still open.** The figures are not yet checked against XBRL (PLAN.md, fix F2b). A layout the
  eight did not have can still be misread, or more likely not read.
- **What we will not delegate again.** We will not delegate final acceptance of user-facing claims, visual accuracy, or release readiness without a human comparing the interface with the specification and saved evidence.

### 13. A wider loss was offered to the analyst as growth

- **What the code did.** For the Financial Analyst the desk computed "growth" as this year over last year
  minus one, for any last year that was not zero. From the facts of 10-K 0001769628-26-000104, a net loss
  of 1,167.0 after a net loss of 863.0 ($ millions), that rule gives "Net income growth: 35.23%". An analyst
  who copies it writes that net income grew.
- **How we caught it.** By reading `team.py` during the work for entry 12, and then doing the arithmetic on
  a real company's facts. No report had shown it yet.
- **What we changed.** The desk computes no growth rate on a base that is zero or negative, and no share of
  a net loss.
- **What we will not delegate again.** We will not delegate final interpretation of filing line items, XBRL tags, units, periods, or financial ratios. A human will reconcile material claims to the original filing and independently check the arithmetic.

## 2026-11-12: the facts of the 10-K the desk chose (F8)

### 14. We planned to stop the run, and chose not to

- **The risk.** Step 2 chooses the latest 10-K. Step 4 takes the newest fiscal year in EDGAR's company facts.
  The two can differ: the facts file can lag a new 10-K, and a filer can move its revenue to a tag the desk
  does not read. The desk printed `MISMATCH` and then wrote another year's numbers under the new 10-K's name.
- **The plan said to stop the run.** The coding agent wrote that line of the plan, and it does not agree with
  the plan's own rule: a run stops only when no report can be made. Here a report can be made. A stopped run
  gives the other team no report, which costs more than eight missing claims.
- **What the desk does now.** When the two fiscal years differ, it states none of the annual facts and none
  of their ratios, and each of those claims gives the reason in the report. The quarter's claims and the rest
  of the report go on. The same happens when the company facts hold no revenue under the tags the desk
  reads; before, that stopped the run. A date on the 10-K's cover within 7 days of the statements' date is
  the same year.
- **How it was checked.** Tests on made-up facts, and one whole run of the team with no annual facts. On
  real data the guard did not fire: for a 10-K filed two days before (accession 0001260221-26-000077),
  EDGAR's facts already held the new year. We found no real case of a lag to test on.
- **Seen on the way, and not fixed.** That same 10-K reports its debt under tags from two families, so debt
  to equity is not computed for it either. One bank ran to the end with six of the eleven claims not stated;
  we did not check its five stated claims against its filings.
- **What we will not delegate again.** We will not delegate final acceptance of user-facing claims, visual accuracy, or release readiness without a human comparing the interface with the specification and saved evidence.

## 2026-11-12: the rehearsal before the first live run

### 15. A full run on main, and three slips it caught

- **What we ran.** `main` at commit 7cad05f, from the page, on the release in 8-K 0000858877-26-000106. It
  took 308 seconds: six parts and one send-back. The Verifier marked 116 numbers correct, none wrong and
  none unsupported, and left 3 prices unchecked. The eleven core claims are the same as on 2026-11-11.
- **Slip 1: the README did not say to install LSEG's library.** The coding agent dropped that line when it
  rewrote the README. `check_env.py` caught it on `main`: "LSEG_APP_KEY is set, but lseg-data is not
  installed." Now `requirements-lseg.txt` names the version, and the README says when to install it.
- **Slip 2: the first page the coding agent started was the old desk's.** Its tool starts a page from the
  folder the session began in, and that folder holds the individual desk. We caught it by reading the
  server's folder before we pressed Run. A rehearsal on that page would have proved the wrong code.
- **Slip 3: the price did not come from LSEG, and the page did not say why.** LSEG Workspace was not
  running. LSEG's library printed its errors where the page does not show them, and the desk took the close
  from financialdatasets.ai. We saw it only because the report's second line names the source of its price.
  Open: the desk should say so in one clear line.
- **What we will not delegate again.** We will not delegate final acceptance of user-facing claims, visual accuracy, or release readiness without a human comparing the interface with the specification and saved evidence.

## 2026-11-17: connect Lab 05 to the joined desk

The workspace has two desk pages. The Analyst page already used the joined command.
The Lab 05 page still launched the team alone and read its intermediate report.
The page test now checks the subprocess arguments and the final report path.
A server test checks that the page serves the joined report only after completion.

## 2026-11-19: the group pipeline on Windows, and a practice run

- **What we ran.** One practice run of `desk.py` on a company that released earnings that morning, on
  Windows 11, from `main` at 91ee189, with a member's own `.env`. It did not run until four things were
  found. The run then reached the Verifier and stopped there, as designed.
- **The `.env`.** The pipeline needs `SEC_USER_AGENT`, an Anthropic `API_KEY`, and `MODEL` written as
  `anthropic/` and a Claude model. Without `MODEL` the agent team falls back to a Gemini model, and the
  worksheet accepts only a Claude model. The member's `.env` had no `MODEL` line.
- **What AI got wrong: code that ran only on a Mac.** The seeker and the worksheet hook import `fcntl`,
  which Windows does not have. The seeker is loaded on every run, so no run could start. Run paths were
  written with `str()`, which gives `\` on Windows, and then compared with text that has `/`. So the hook
  skipped its checks of the Verifier's and the roles' outputs on Windows, and gave no error. The tests
  showed both: 17 failures and 15 errors in `tests/`, and two test folders that could not load. We caught
  them by running the tests on the second operating system before the run. The locks now use `msvcrt` on
  Windows, and the paths are written with `.as_posix()`, which gives the same text on a Mac.
- **What AI got wrong: a ticker run that needed the screen.** With `--refresh-screen`, the seeker part
  required a ranked name even when the command named a ticker. The bounded scan found ten registrants and
  could date none, so it ranked none, and the run on the requested ticker stopped. Only `desk.py screen`
  now needs a ranked name. A test covers both cases.
- **The price.** The new reader reads LSEG only. Workspace was closed, and on Windows the reader's helper
  points to a Mac path. The run had no close, so its view would have been "not computed".
- **Open: one flag stops the run.** The Verifier marked 7 of 92 numbers. Three were real errors in the
  roles' text: a projection for the current fiscal year called "next year", and a capital-spending
  increase used as if it were the whole gap between cash flow and free cash flow. Four were true
  numbers: their labels stand a few lines from the cited line, outside the lines the Verifier was given.
  Any flag stops the run with no report, and each of our earlier real runs had two or three flags. The
  team decides whether a flagged sentence is removed and the rest published, and how many lines the
  Verifier sees around a citation.
- **What we will not delegate again.** We will not delegate final acceptance of user-facing claims, visual accuracy, or release readiness without a human comparing the interface with the specification and saved evidence.

## 2026-11-19: leave out what fails, and the same desk on Windows as on a Mac

- **What the team decided.** Greg chose that a claim the Verifier does not mark correct is left out of the
  published report instead of stopping the run, that the Verifier sees more lines around each citation, and
  that the worksheet uses the agent team's own `MODEL` and `API_KEY`.
- **What changed.** A line that holds a flagged claim is left out; the marks table still lists the claim, and
  a line under the table names each part and claim left out. The hook rebuilds the published text from the
  saved role files, so a left-out line cannot come back. The Verifier sees eight lines on each side of every
  cited line. One step earlier, an analyst's claim that still fails the code's check after two repairs is left
  out with every draft line that uses it, and `claim_attempts.json` records what was left out. A ticker run
  with no seeker registry goes on, with its spinoff parts "not applicable".
- **What AI got wrong: a repair message the model could not act on.** In a practice run on Lowe's, one claim
  of 29 gave "sixth consecutive quarter" as its value. The check sent it back twice as "a substring of a
  larger value". The model sent the same claim each time, and the whole run would have stopped. With the
  leave-out it went on, but the paragraph that used the claim held seven good claims, and six of them left
  the report with it (the seventh is used elsewhere). The message now says the value holds no number and
  that the fact can be written in words. In the next run on Lowe's the model again gave "sixth" as a value,
  got the new message, and mended it in one repair, with nothing left out.
- **What AI got wrong: text in the Windows code page.** Code written on a Mac read and wrote files without
  naming UTF-8. On Windows the worksheet could not find its own rule "owner cash flow ÷ 10%", and stopped.
  We caught it when the test that copies the repository ran on Windows without UTF-8 mode. The desk's
  programs now start themselves in Python's UTF-8 mode on Windows (`utf8_mode.py`).
- **What AI got wrong: one sentence after the worksheet's JSON.** In the same run the agent team finished,
  the Verifier included, and the worksheet then stopped: its one model call returned the fenced JSON and one
  more sentence ("No Insight is offered..."), and the parser accepted nothing but the JSON. The worksheet
  now reads the first JSON object of the reply; the whole reply stays saved in the run folder, and code
  still checks the object's keys and that it holds no digit.
- **What AI got wrong: a fiscal-year label read as a number.** In the run after that, the Verifier wrote
  "fy 2025," in two of its 178 reasons and corrections, quoting the `fy` field of `facts.json`. The check
  allowed "fiscal 2025" and "FY2025" but not "fy 2025". Unlike the analysts, the Verifier had no leave-out,
  so the run stopped after all 89 of its marks were made. The check now reads "fy 2025" as a fiscal year,
  and a Verifier reason that still fails after its repairs is replaced by a fixed sentence; its mark stays.
- **What AI got wrong: no second try for a reply that never came.** The third run on Lowe's passed every
  check, and then its connection to Anthropic dropped five minutes into the Verifier's call. Nothing in the
  desk made the call again, so the run stopped with no report: the same failure as the Week 4 live run. Now
  a model call whose reply never came (a dropped connection, a timeout, or the provider's server error) is
  made once more after thirty seconds, and the role's `dropped_connections.json` records it. A reply that
  came, however bad, is never asked again. The worksheet's one call does the same.
- **What AI got wrong: no rule for a missing price.** In the run after that (2026-11-20), the agent team
  finished: the Verifier flagged one claim, and its line was left out as designed. The worksheet then stopped
  at the hook. LSEG was closed, so there was no price, and the price criterion scored 0; the hook had a rule
  for that criterion only when both the price and the low value were known, and refused the line. It now
  expects 0, the persona's score for absent evidence, as it does for the other five criteria; a 2 still needs
  both, verified. So the README's "prices are optional" was not true until this fix. Two reasons the
  worksheet's own code prints held a digit the hook cannot trace ("3 comparable fiscal years", and the count
  of trading days for liquidity); they are now written without one, and the counts stay in the worksheet's
  JSON. The worksheet also printed a raw `None` as its price evidence; it now says "not computed".
- **What AI got wrong: a float read as exact.** The hook compared a return on equity saved as a binary float
  with the exact decimal of its formula and refused a correct number. A practice run on Lowe's found it.
- **What AI got wrong: a home folder in the public repository.** The error-review files saved one member's
  full path to the repository. The audit found it; the paths are now relative to the repository.
- **Tests.** On Windows 11 and Python 3.13 on 2026-11-20, with Jackson's Windows changes of that day merged
  in, the four test folders ran 607 tests with no failure; the four that create a symlink were skipped.
  That is the Windows run his entry asks for. A Mac run of the merged folders is still to be done.
- **Open.** The worksheet reads its owner-cash-flow inputs from the 10-K's text and found none for Walmart.
  Without LSEG Workspace open, the closes reader has no price, and the view is "not computed". A leave-out
  removes the whole draft line, so good claims on the same line go with the bad one.
- **What we will not delegate again.** We will not delegate final acceptance of user-facing claims, visual accuracy, or release readiness without a human comparing the interface with the specification and saved evidence.

## 2026-11-20: an audit of the whole desk, and what it found

Greg asked for a full audit after the merge. It read the newest complete report (a practice run on Lowe's)
against its filings, re-checked the live record on EDGAR, and read the code behind each defect.

- **What AI got wrong: a rule the team had already written down.** Debt to equity used the `LongTermDebt` total
  tag. For Lowe's that was its debt maturity schedule's total, $39,819 million; the balance sheet's two lines
  give $39,921 million. The report printed -4.015 where the course's definition gives -4.03: an auditor marks
  that claim wrong, and one wrong claim fails the "Adopted" gate. Entry 9 of this log already said that the
  total tag is never the amount; the joined desk had not carried the rule over. It also added short-term
  borrowings, which the course's definition leaves out (Walmart: 0.449 where it should be 0.383). The desk now
  reads the balance sheet's noncurrent and current lines as one pair, as the base desk does.
- **What AI got wrong: a first line the live record could not read.** The joined desk wrote
  "Filings read: 10-K ..., 10-Q ..., 8-K ..." with no CIK, and `live_record.py` read no 8-K from it; the
  final report had a second, different first line. A Week 6 live run would have shown "names no 8-K". Both
  desks now write one line, with the release's exhibit, each Accepted time and the CIK.
- **What AI got wrong: reading the filings.** Three readers failed on real filings, each found by reading a
  report against its sources: the MD&A extractor took a split cross-reference ("see Item 7, ...") for the
  heading and gave the analysts Lowe's risk factors as Item 7; the release reader read no quarter for any
  company, because Lowe's says "Net sales" and Walmart's years sit under merged headers; and the worksheet
  read no owner cash flow, because Lowe's statement is "of Earnings" with a "% Sales" figure after each amount
  and Walmart prints "January 31," above columns of years. Each reader now handles those layouts, with tests
  on the filings' own shapes, and the hook reads the statements the same way the worksheet does.
- **What AI got wrong: a report that chose its own core claims.** The base desk printed the 11 core claims
  from code; the joined desk left them to the roles, and a report left out revenue growth that the desk had
  computed. The 11 are printed by code again, under the Overview.
- **Smaller fixes.** A client report printed "11.766682891778505%" and "$-9.917 billion"; percentages now
  show two decimals, ratios three, and a deficit "-$9.917 billion". A per-share value prints to the cent.
  `.env.example` names `MODEL` and the group desk's LSEG settings. The release readers took a table's unit
  only from its own cells; Lowe's prints "In Millions" just above its table, so the desk gave the analysts
  its net sales as "USD as shown" and left the unit to a guess. They now read the lines just above the
  table too, but never an earlier table's.
- **Not changed, on purpose.** The role prompts, the persona and the worksheet rules carry no course footer:
  members wrote them, the desk sends them to the model word for word, and a test checks that they are
  unchanged copies. A member's home folder path stays in commits made before 2026-11-19; removing it would
  rewrite `main`'s history, which this team does not do. Table values such as "(10,055)" keep the unit the
  filing prints beside them, because one release table mixes dollars, share counts and percentages.
- **The page, end to end.** On 2026-11-21 two runs started from the page passed the inputs, the pick and
  the seven data steps on Lowe's, with every hook check: debt to equity (37,490 + 2,431) / -9,917, in USD
  millions, from the balance sheet's two lines, and the quarter's net sales of 22,756 and 20,813 (USD
  millions) and diluted EPS of $2.98, each quoted from the release's table. Both stopped at the first model
  call, which the provider refused because the model account was out of credit. The roles, the Verifier,
  the worksheet and the final report have not run since the fixes.
- **Tests.** On Windows 11 and Python 3.13 on 2026-11-21, the four test folders ran 635 tests with no
  failure; the four that create a symlink were skipped. The new tests copy the layouts above from Lowe's and
  Walmart's filings. A Mac run is still to be done, and no Google or OpenAI key has run the desk end to end.
- **What we will not delegate again.** We will not delegate final acceptance of user-facing claims, visual accuracy, or release readiness without a human comparing the interface with the specification and saved evidence.

## 2026-11-21: the LSEG session check passed with Workspace closed

- **What AI got wrong: a check that could not fail.** On Windows, `check_lseg.py --session` printed
  "Desktop session opened and closed" while LSEG Workspace was closed and nothing listened on its API ports.
  The LSEG library's `open()` returns without an error when it cannot reach Workspace and leaves the session
  closed; the check caught only errors. Its tests replaced the worker with a mock, so the probe itself never
  ran in a test. A member who trusted it would have learned at the live run that there was no price.
- **The fix.** The probe passes only when the session reports `Opened`. Two tests run the probe itself on a
  stand-in library, one whose session stays closed and one whose session opens; against the old probe, the
  first test fails. With Workspace closed, the check now prints "Desktop connection failed".
- **Windows setup.** On 2026-11-21 `.venv-lseg` was created on Windows from `requirements-lseg.txt`: the
  install and `pip check` passed, and `check_pipeline.py` and the offline `check_lseg.py` printed ok. With
  Refinitiv Workspace open and signed in, the session check printed ok, and the closes reader returned
  Lowe's close for 2026-11-17 from LSEG.
- **Footers.** `docs/lseg-setup.md`, the error review, the hit-rate table and the page's review wrote their
  own second line ("The team confirms that a human reviewed and verified the documented evidence and findings.", "Calculations use saved views and sourced
  closes.", or none), and the hit-rate table printed its footer before its agreement count. All four now
  end with the course's three lines word for word; a test checks each. The error documents already in the
  live-run folders keep their wording: those folders are the live record, and their files are not edited.
- **Tests.** On Windows 11 and Python 3.13 on 2026-11-21, the four test folders ran 663 tests with no
  failure; the four that create a symlink were skipped.

## 2026-11-22: the full audit

The whole desk was audited on branch `full-audit`: every part was driven with made-up filings, made-up
replies and failing networks, and the findings are in [code-audit-2026-11.md](code-audit-2026-11.md), each
with its test. No model was called and no real run was made: the model account had no credit. This entry
records what AI got wrong and how each thing was caught. Every item below was written or copied in by a
coding agent in the weeks before, and passed that agent's own tests.

- **What AI got wrong: a rule fixed in one desk and not in the other.** The group desk was built beside
  the base desk, and four rules that this log records as fixed were fixed in the base desk only. The group
  desk did not check that EDGAR's company facts were those of the 10-K it read (entry 14), so a 10-K filed
  days ago could be reported with last year's annual claims. It took the first index file named "99.1" as
  the release, without looking for an income statement (entry 3), and when the newest earnings 8-K had no
  such file it went back to last quarter's 8-K without a word. It took last year's amounts from last
  year's 10-K, where the checklist computes growth "from the two years in the same filing". **How it was
  caught:** a table of every past failure in this log was made, and each fix was looked for in both desks.
  The three rules are now in `desk_rules.py`, which both desks import, with tests on made-up facts.
- **What AI got wrong: a reader that returns a wrong cell instead of refusing.** Three of the group desk's
  four release readers had no test. On made-up tables, a loss in parentheses made last year's EPS this
  quarter's, a third dated column gave the prior quarter, two change columns gave a growth of 900%,
  "Revenue from services" was read as total revenue, EPS from continuing operations was read as the
  quarter's EPS, and "Aug 30, 2026" stopped the run. **How it was caught:** by writing the tables an
  earnings release can print and reading the output for each, before reading the code. One function now
  reads a row's amounts for every reader, a row is read only when it holds one amount for each period
  column, and a table that cannot be read is skipped. The saved Lowe's and Walmart releases give the same
  figures as before.
- **What AI got wrong: code that changed a number's scale.** Inside an Item under "(amounts in millions)",
  the ledger wrote "million" after every dollar value: "$1.16 million" for a dividend, "$20 million" for an
  hourly wage. A header worded "(in millions, ...)", which both live filers use, was not read at all. A
  loss in parentheses could be cut out of them and published as a gain. **How it was caught:** by sentence
  shapes a real filing holds, run through the ledger. The scale now goes only on whole dollars with a
  thousands separator; a per-share or per-hour amount keeps its own unit; anything else in doubt is refused
  with the reason.
- **What AI got wrong: checks on a model's text that a model's text could pass.** A scale, a sign or a
  multiplier typed next to a checked claim passed ("$9,200 [cited] billion", "twice $4.1 billion"). So did
  a number in words ("eleven per cent"), in other numerals, a typed citation, a table that reads as the
  desk's own, and a reference followed by a scale ("Sales of Item 12 million"). A Verifier reason with a
  line break published free text outside the marks table. A number the Verifier marked wrong was left out
  of its own part and printed two parts later through another role's reference to it. **How it was
  caught:** by writing replies meant to pass, not replies meant to be right. Each form is now refused, with
  a test. What is still open is listed in the audit file: the label beside a correct number is not checked.
- **What AI got wrong: tests that could not fail, and a required check that did not run them.** The
  required command ran 448 of 663 tests and neither seeded check, and on Windows it failed as written
  (44 errors) unless Python was started in UTF-8 mode. Each formula of the group desk was changed on
  purpose (operating margin to net income over revenue, average equity to year-end equity, and so on) and
  20 of 21 changes passed every test: the formula tests were the base desk's. **How it was caught:** by
  running the required command exactly as `AGENTS.md` wrote it, and by changing the code to see which
  test noticed. `check_all.py` now runs everything, a test fails when a test folder is left out of it,
  `tests/test_group_formulas.py` fails on each changed formula, and every file is opened as UTF-8 by name.
- **What AI got wrong: a run that could not survive ordinary trouble.** A rate limit (429) was never
  tried again, by either copy of the retry rule; Google's "model is overloaded" ended a run because its
  error carries `code`, not `status_code`; a stalled call to an Anthropic or Google model hung for good;
  one 429 or 503 from SEC EDGAR ended a run; a failure in the worksheet, the last model call, threw away a
  finished and paid-for team report; Ctrl+C left the folder "running" for good; and `live_record.py` read
  the report of a failed run as a live report. **How it was caught:** by a stand-in transport that fails
  in each way, for each provider. There is one retry rule (`model_calls.py`), a time limit, SEC back-off,
  `desk.py --resume`, a recorded stop, and a live record that reads the run's state.
- **What AI got wrong: settings found wrong late.** The setup check printed "ok" for the README's own
  example lines and for an Anthropic key with an OpenAI model. With no `MODEL` the team ran on a Gemini
  model whatever the key. The worksheet took `ANTHROPIC_API_KEY` from the shell before the team's
  `API_KEY`, so one run could use two accounts. The error review sent an OpenAI key to Anthropic. **How it
  was caught:** by reading where each program takes each setting, then running each with made-up keys and
  a stand-in for the network. The desk now checks the three settings as its first step.
- **What AI got wrong: licensed data on its way to a public folder.** With LSEG Workspace open, the
  worksheet printed the last 60 days of closes and volumes in the worksheet, which the final report
  includes, and a live run commits its folder. No practice run showed it, because Workspace was closed
  each time. **How it was caught:** by following what the closes reader returns to every file it reaches.
  A member decided on 2026-11-22: the report prints the result only, and the rows stay in a folder git
  ignores. `check_public.py` fails on rows, keys, values of `.env` and home-folder paths before a push.
- **What AI got wrong: the page.** A report's link could run script on the page; `2*3*4` was displayed as
  234; a network path in the address reached the filesystem; drafts that never passed the audit were
  served; the setup banner said "passed" when the check itself crashed; on Windows two pages shared one
  port. **How it was caught:** by sending the page requests no browser form sends. Thirteen tests. One of
  these fixes then went too far: the page refused every request that named another website, and a click
  on the page's address in the README on GitHub is such a request. It was caught by reading the check
  against the headers a browser sends for a clicked link, before the commit; a fourteenth test holds it.
- **What AI got wrong: one company's wording as a rule.** Step 6 turned the sentence "non-recurring
  benefit of $X per diluted share" into a metric. `AGENTS.md` says nothing in the code names a company.
  Removed, with a test.
- **What AI got wrong in this audit, and how it was caught.** Four fixes were too strict at first and
  refused honest text. Two were caught late, and not by a test: the rule against text typed next to a
  claim refused a claim in parentheses and "percent" after a bare table cell, and both stand in the
  replies a real model gave on 2026-11-20 ("gross margin was 32.95 percent of sales", from a table's
  percent-of-sales column). The tests of that rule were sentences the coding agent wrote itself. It was
  caught by replaying the 17 replies the practice runs saved through the old ledger and the new: the new
  one gave 18 more errors. The rule now refuses a scale, a sign and a multiplier only, the two honest
  forms are in the tests, and the replay gives the same errors and the same rendered text as before.
  The other two: a dash after a claim was read as a minus sign in a range ("$18 billion to $22
  billion" written with a dash), and every heading that starts with a number was refused with the forged
  table titles. A rule that left out a reference to a redrafted claim was too strict, and left out
  references whose value had not changed; it now compares the values. Each was caught by a test of honest text,
  which is why those tests were run after every change. One planned fix was not made: applying the
  half-day close to the price would have made the worksheet and its hook disagree, so the limit is
  written down instead (README, "What can go wrong", item 5).
- **What was not done.** No real model, SEC or LSEG run of the changed code. The saved pages and replies of
  two companies were replayed, which is not a new run on a new company. The files no AI writes were not touched,
  and nothing under `runs/live/` was changed.
- **Tests.** On Windows 11 and Python 3.13 on 2026-11-22, `python check_all.py` ran 840 tests with no
  failure, four skipped, without UTF-8 mode. Before the audit the four folders held 663.
- **What we will not delegate again.** We will not delegate final acceptance of user-facing claims, visual accuracy, or release readiness without a human comparing the interface with the specification and saved evidence.

## 2026-11-22: an independent review of the audit's own commit

The audit above was committed as `086a312`. Before anything was pushed, six reviewers that had no share in
writing it read the commit, one part each (the data steps, the ledger, the run's control, the model calls and
sources, the page, and the tests), and each had to prove a finding on made-up data. They returned 50
findings, all reproduced again before any change. 26 had come with the audit's own commit, one of them
critical and six high. The table is in [code-audit-2026-11.md](code-audit-2026-11.md), rows V1 to V27.

- **What AI got wrong: fixes that made a right answer wrong.** The audit's new row reader counted "(5" as
  an amount when a negative change is printed "(5" then ")%", dropped the row, and published another row's
  figure: a count of shares, "$204", as GAAP diluted EPS. Its new scale rule printed "$43,440" bare for
  $43,440 million, because "a year ago" read as "a year", and "$4,828 thousand" for millions, because a
  row's own unit read as a header. Its time limit was itself retried, so a stalled role was called a second
  time beside the first. Its `--resume` could be used once: a second was refused for the files the first
  had moved. Its page check refused the repository's own files on a network drive. **How it was caught:**
  each reviewer wrote the inputs the author had not thought of, and ran the code before the audit beside
  the new code, so that "worse than before" could be told from "still not right".
- **What AI got wrong: rules that refused honest text.** The ledger's new word rules refused "a third
  party", "double taxation", "twice in the filing" and "Basel III points to", and left "double-digit" no
  way through at all. Of 147 honest analyst sentences the first commit refused 50 that the old ledger
  accepted. The setup check told a member named Fillmore to write a name and email, on every run, because
  the example says "fill in". **How it was caught:** by writing sentences a person would write, not
  sentences that attack. The rules are narrowed to what changes a number; 11 of the 147 are still refused,
  each a typed sign, scale, citation or number in words.
- **What AI got wrong: "fixed" in the audit file, and not fixed.** A UTF-16 `.env` was listed as handled;
  `desk.py` itself still printed the codec error and left an empty run folder. The registry field was
  listed as refusing a network path; it did not. An image was listed as shown by its words; it vanished
  with them, and its test used an image with no words. **How it was caught:** the reviewers read each row
  of the audit's table against the code, not against the audit's tests.
- **What AI got wrong: tests that could not fail, again.** One page test failed about one run in eight
  on Windows and never reached the rule it named. The test of a 53-week year used a 52-week year. Several
  rules of the first commit could be deleted with no test failing. **How it was caught:** by deleting each
  rule in a copy and running its tests. Each now has a test, and each bound of the one-year rule was broken
  on purpose to see a test fail.
- **What was older than the audit and the audit had missed.** A non-GAAP statement read as GAAP when its
  title was a row of its own table; two change columns giving a growth of 8,909%; a run made on Windows
  that does not recheck from a clone, because git stored other line endings than the run had sealed; two
  reply shapes that crashed the run where a repair was due.
- **What AI got wrong in these fixes, and how it was caught.** The first fix of the table's unit lost the
  unit of a real release, which prints it beside its years: the replay of the saved Walmart pages showed
  "USD as shown" where the commit had read "USD millions". The widened scan for lists of closes called the
  one price a run saves a list, which would have failed the first live run that had a price: the test of a
  whole run caught it. A key-shaped string in a new test tripped the repository's own scan. All three were
  caught by checks the audit had added.
- **What was not done.** Still no real model, SEC or LSEG run. The fixes were checked in a worktree, not in
  a second fresh clone. Six things the review raised are left open, with the reason (rows W1 to W6).
- **Tests.** On Windows 11 and Python 3.13 on 2026-11-22, `python check_all.py` ran 928 tests with no
  failure, four skipped.
- **What we will not delegate again.** We will not delegate final acceptance of user-facing claims, visual accuracy, or release readiness without a human comparing the interface with the specification and saved evidence.

## 2026-11-22: Dell's current debt line, read when the company's own total checks it

- **What the dry run showed.** Before the Week 6 live run, the seven data steps ran on Dell's current filings
  with no model. Ten of the eleven core claims were stated. Claim 7 was not: Dell's 10-K for fiscal 2026
  (0001571996-26-000008) files its balance sheet's current debt line as `DebtCurrent`, not
  `LongTermDebtCurrent`, so entry 9's rule found no pair. An auditor would mark the claim missing.
- **What the filing says.** EDGAR describes `DebtCurrent` as "short-term debt and current maturity of
  long-term debt", so the tag alone can hold short-term borrowings, which claim 7 leaves out. In Dell's 10-K,
  `LongTermDebt` (31,503 million) equals `LongTermDebtNoncurrent` (23,513 million) plus `DebtCurrent` (7,990
  million). The debt note lists senior notes, legacy notes and DFS debt, and says no commercial paper was
  outstanding at January 30, 2026.
- **The rule now.** When no pair from entry 9 is filed, `DebtCurrent` is read as the current portion only
  when `LongTermDebt`, in the same filing at the same date, equals `LongTermDebtNoncurrent` plus
  `DebtCurrent`. Then nothing in that line lies outside the company's own long-term debt. The amount is still
  the two balance-sheet lines; the total tag is only the check, as entry 9 requires. Both desks read it the same
  way (`equity_research_desk.py`, `lab02_desk.py`).
- **The result on entry 9's 17 companies, with Lowe's and Walmart.** Rerun from the same saved EDGAR
  responses: one changed. Dell went from not stated to -12.754; its stockholders' equity is negative, as Lowe's
  is (-4.026). The other 18 are unchanged, and Mercury Systems, Sonos, Oracle and Super Micro stay not stated.
- **How we caught it.** A dry run of the data steps on the week's chosen company, the day before its release.
- **Tests.** Five new cases in each desk's tests: Dell's numbers, a line that does not add up, no total tag, a
  line from another filing, and the current-maturities line chosen first. `python check_all.py` ran 938 tests
  with no failure, four skipped (Windows 11, 2026-11-22).
- **What we will not delegate again.** We will not delegate final acceptance of user-facing claims, visual accuracy, or release readiness without a human comparing the interface with the specification and saved evidence.

## 2026-11-23: the worksheet's view was "not computed" for most companies

- **What the practice run showed.** A whole run on Dell on `main` (`bb7fc74`) passed all six parts, but the
  worksheet's view said "not computed": the worksheet established no capital-spending row and no share count.
  Lowe's had a view the night before.
- **How big it was.** The worksheet's statement reader (`skills/spinoff-worksheet/scripts/statements.py`) was
  run on the saved 10-K and 10-Q of 16 companies (Workday, Dell, Lowe's, Walmart, Best Buy, Cisco, NVIDIA,
  Autodesk, HP Inc., Nutanix, Analog Devices, Medtronic, Dollar Tree, Zoom, Agilent, HPE). It established three
  years of owner cash flow and a share count for 3 of them, the retailers it was written for on 2026-11-20.
- **Causes, each read in a real filing.** "Year Ended January 31, 2026 2025 2024" (Workday, Autodesk) was read
  as one date, so three columns of amounts met one date and were dropped; "Jan 25, 2026" (NVIDIA) was read as
  none. "Net income (loss)" (Dollar Tree) was not an earnings row. Cisco's, Dell's and NVIDIA's capital-spending
  rows had other names. Cover pages give the count in more layouts than the three the reader knew. Analog
  Devices prints "(thousands)" without "in": the reader would have taken its amounts as dollars, a thousand
  times too small, once its other rows were read.
- **What changed.** The reader reads those dates, units, rows and cover layouts; the hook
  (`hooks/worksheet_format.py`) reads the same dates, units and cover layouts, so it checks each new citation
  against the saved text. The method, the rates and the rules file are unchanged. Not read, on purpose: a
  depreciation row that adds other items ("Depreciation, amortization, and other"), a rounded count ("24.1
  billion"), a count "approximately" stated, and one class's count when the cover names a second class and no
  total.
- **The result on the same 16.** Both inputs for 6 (Lowe's, Walmart, Best Buy, Dell, Dollar Tree, Agilent).
  Owner cash flow, without an eligible count, for Workday, NVIDIA and Zoom. Every input read for Dell, NVIDIA,
  Lowe's, Dollar Tree, Agilent, Zoom and Workday was compared with the company's XBRL facts for the same year:
  63 of 63 match (Workday's depreciation under its own tag, `OtherDepreciationAndAmortization`). The hook passed
  every citation the reader made. The amounts for Lowe's, Walmart and Best Buy are unchanged.
- **A whole run.** On the fixed reader Dell's run passed all six parts; the worksheet read owner cash flow of
  5.11 billion and 635,812,750 shares, a low value of 80.37 per share, and a view of "down".
- **Not done.** HPE's spending row matches its XBRL, but the hook reads HPE's cash flow statement on to the
  next statement heading, through notes that print a pound sign, and refuses it; the row is left out until the
  hook ends a statement where the reader does. Medtronic's and Nutanix's statements are still not read.
- **Tests.** Eleven new cases, five for the reader and six for the hook, including one that the reader and the
  hook read every date layout the same way. `python check_all.py`: 949 tests, no failure, four skipped.
- **What we will not delegate again.** We will not delegate final interpretation of filing line items, XBRL tags, units, periods, or financial ratios. A human will reconcile material claims to the original filing and independently check the arithmetic.

## 2026-11-23: a run stopped after its agent team had finished, because the manager sent a part back

- **What happened.** A practice run on Dell with Claude Sonnet 5.5 (`MODEL` set for that run only). The
  Strategy Manager sent the Research Analyst's part back once; the rewrite was saved as `Research_Analyst_2`;
  the manager's second call compiled the report, and the Verifier marked its 156 claims correct. Then the final
  check of the team part refused `nodes/Strategy_Manager_1/output.json` ("Overview must select the latest saved
  draft of Research Analyst") and stopped the run.
- **Cause.** The check of a saved manager output compared its selections with the newest draft in the run, not
  with the drafts that call was given. The first manager had selected `Research_Analyst_1`, the newest draft when
  it ran. Any run in which the manager sends a part back stops the same way, whatever the model; the Opus run on
  Dell the same morning sent nothing back.
- **What changed.** A saved manager output is checked against the drafts its saved input records
  (`role_files`); the check as each manager call returns is unchanged. A saved input that names a file the desk
  does not write is refused (`desk_role_contracts.py`, `desk_hook.py`).
- **How we checked.** The replay of the stopped run, from its saved files, rechecked every saved output with no
  error; before the change it printed the same refusal. A new test fails on the code before the change and
  passes after it. `python check_all.py`: 950 tests, no failure, four skipped.
- **The two models on Dell, one run each.** Opus 5.5: the team part 779 seconds, the Verifier 229 correct and 1
  unsupported, two or three replies for each role. Sonnet 5.5: 281 seconds, 156 correct, one reply for each role,
  one part sent back. One run each is not enough to choose a model.
- **What we will not delegate again.** We will not treat an automated error count or model judgment as a verified finding. A human will inspect the cited source, reproduce material calculations, and approve classifications.

## 2026-11-25: the error review misread the group desk's live run

- **What happened.** The Workday live run (Week 6) is the first run of the group desk (`desk.py --live`) in
  `runs/live`. Before its error report was written, the review's code checks were run on it without saving
  anything. They reported ten confirmed type errors: each role's `claim_attempts.json` and `raw_responses.json`.
  They also reported the Verifier and the hook as "not checked", although the run had saved 260 Verifier checks
  and 60 hook records, and its stop and resume were in those files. Published, the report would have stated ten
  errors that are not errors and left out what happened in the run.
- **Cause.** `desk_error_review.py` was written for the base desk's run folder (`verification.json`, one
  `hook.json`). The group desk saves those two role files as lists, its Verifier's checks in
  `nodes/Verifier/output.json`, one record for each hook check in `hook/`, and its published report as
  `final_report.md`, which the review did not read.
- **What changed.** The review accepts the two list files, reads `final_report.md`, reads the group desk's
  Verifier checks (a "wrong" or "unsupported" mark stays unconfirmed, as before), reads the hook records (a
  refusal is a confirmed finding, one for each distinct refusal), and reports a part that failed in a run that a
  resume finished. Runs of the base desk are read as before.
- **Also fixed, found in the first draft of Workday's review.** Both reports printed "Run Time: Run time: ...",
  and put the footer's first line straight under the last sentence or bullet, so Markdown joined the footer to it;
  the Cisco review shows both. The findings file, which is public, held the full paths of its history folder and
  its outputs, which name a member's home folder: `check_public.py` refused that draft before anything was
  committed. The file now holds those paths relative to the repository, as the Cisco and NVIDIA files do.
- **How it was caught, and how we checked.** By reading the findings of that dry run against the run's own files
  before publishing, then the draft review as it renders. Nine new tests on made-up runs; eight fail on the code
  before the change. The first version of the change cited the claim's line instead of the Verifier's reason: it
  matched only the first 80 characters, and this run's reasons begin with the claim. A test now reproduces that. On the Workday run, the changed review
  gives the worksheet's failed attempt and the resume (confirmed), the hook's refusal of "zero" (confirmed), and
  the Verifier's two "wrong" marks (unconfirmed). The synthetic evaluation is unchanged: no misses and no false
  alarms. `python check_all.py`: 959 tests, no failure, four skipped.
- **What we will not delegate again.** We will not treat an automated error count or model judgment as a verified finding. A human will inspect the cited source, reproduce material calculations, and approve classifications.

## 2026-11-25: the worksheet's "zero" was refused as it should be, and its Insight label was printed twice

- **What happened.** In the Workday live run the worksheet's model wrote that the price-against-value criterion
  "would move off zero"; the hook refused the word and the run stopped after the agent team had finished. Its
  final report also printed "Insight: Insight:". The first version of Workday's error review (revision 1, by
  Claude Code) called the refusal a suspected false refusal, and Claude Code then proposed to stop the hook
  counting "price" inside a hyphenated name such as "price-against-value".
- **What the code shows.** The refusal was the intended behavior. The worksheet tells its model to explain the
  supplied scores without generating numbers (`skills/spinoff-worksheet/scripts/worksheet.py`), and the hook's
  list of financial words includes "score" (`hooks/worksheet_numbers.py`). "price" was only the word that the rule
  met first. The proposed change would have let a score written in words through, so it was not made, and the
  hook is unchanged. The instruction named digits ("all with no digits") but not number words.
- **What changed.** The worksheet's instruction now says to write no number words either, such as zero, one or
  two, and to describe a criterion as absent, met or not established. The worksheet prints the label "Insight:"
  itself, so a label that the model writes at the start of its insight is removed; the saved model output keeps
  what the model wrote. Revision 2 of Workday's error review restates the finding as the model's wording against
  its instructions; revision 1 is unchanged.
- **How we checked.** Two new tests; each fails on the code before the change. The instruction can lower the
  chance that a model writes a number word, not remove it: a word that gets through still stops the run at the
  hook, and a run that stops after its team can be finished with `desk.py --resume`. `python check_all.py`: 961
  tests, no failure, four skipped.
- **What we will not delegate again.** We will not treat an automated error count or model judgment as a verified finding. A human will inspect the cited source, reproduce material calculations, and approve classifications.

## 2026-11-25: a debug session on real filings and saved replies

- **What was run.** No new model call. (1) A practice run on Lowe's on 2026-11-22, after the audit was merged,
  passed all six parts in about nine minutes; reviewers then read its saved files. (2) On 2026-11-25 the
  seven data steps ran, with no model, on the current filings of 22 companies the desk had never met (CRM, SNOW,
  CRWD, OKTA, MRVL, DG, KR, ULTA, LULU, DOCU, ZS, MDB, FIVE, CPB, HRL, SNPS, VEEV, AVGO, COST, ADBE, AZO, P), then
  step 6 again on each company's release of a year before and on three older releases: 54 real releases in all,
  kept outside the repository. (3) Every saved model reply of twelve practice and live runs (103 replies) went
  through the ledger again. (4) Independent reviewers read the Workday live record and two Dell practice runs, and
  tried to break the code changed since the audit. A second reviewer tried to refute each finding.
- **No stated annual claim was wrong** on the 22 companies: each equals the 10-K's own XBRL fact and the 10-K's
  text. Every quarter claim that was stated on a current release ties to the company's XBRL facts.
- **Wrong, and fixed: last year's quarter published as the latest.** In a fiscal year of 53 weeks the fourth
  quarter has a week more than a year before, and each column has its own header: "17 Weeks Ended" beside "16
  Weeks Ended". `quarter_group` took the two for two groups of columns and chose the shorter. On three real
  releases (Costco, 2023-09-26; Ulta, 2024-03-14; Five Below, 2024-03-20) step 6 stated last year's revenue and
  EPS as the latest quarter's. This rule came with the audit of 2026-11-22, written by Claude Code, and no test
  had such a header. Spans one week apart are now one group, and the words printed are the latest column's. A
  second guard: the quarter's column must hold the table's latest date, or the table is not read (three quarters
  side by side with one column for the year were cut in two equal parts; found on a made-up table).
- **Lost, and now read: the quarter's three claims.** They were not stated for 11 of the 22 companies, and are
  now for 8. Two causes are fixed. A company with a loss prints one row for both figures, "Net loss per share, basic and
  diluted", which was not an EPS row (Snowflake, Zscaler, MongoDB a year ago). A per-share amount printed with no
  zero, ".48" or "(.23)", was not an amount (Campbell's). On the 54 releases, 34 were read before and 38 now;
  three more changed from wrong to right, and the other 47 read the same. The four new readings tie to XBRL, or
  to the year less nine months for a fourth quarter.
- **A stop after the paid roles: amounts of seven digits.** The worksheet printed its equations with six
  significant digits ("1.28565e+09 + ..."). The hook adds up what is printed and got another sum for a company
  that reports in thousands. The worksheet part then failed after the agent team had finished, and a resume met
  the same numbers. Every digit is printed now (`exact`). Found on made-up statements; the companies the desk had
  run on report in millions.
- **A wrong amount that the hook passed.** The worksheet's statement reader takes the unit and the years from
  the lines above a row, and the hook reads the same lines the same way. A unit line the reader does not know
  ("($ millions)") was read as dollars; the years of one real 10-K (Hormel) were dated a day or three wrong; a
  noncontrolling interest's row could be read as the company's earnings. A row is now used only when the
  company's own XBRL facts, which the run has saved, hold it for that year (`in_the_facts`). And a cover-page share
  count is not used when a later cover fact differs from it by more than five percent: for CrowdStrike the reader
  had fallen back to a count from before a four-for-one split. On 25 real 10-Ks the six companies that had an
  owner cash flow keep the same one, and the eleven share counts that matched the newest cover still do.
- **Honest text refused as a number.** Seventeen of the 103 saved replies held a number refused as typed that was a period or a name:
  "November 2026", "Q3 2026", "2026 and 2025", "(2025 Term Loan)", "364-day revolver", "the Fortune 500", "the
  next 12 months", "Note 17", the release's file name, a heading "**1. Thesis**", and "{c1} minus {c2}" read as a
  sign. One is left ("'10k_mda'", an old key name). Nineteen replies had been refused for their form; ten of them, a
  sentence before a valid JSON object, are now read. Anything after the object is still
  refused: it may be a second answer. In the four newest runs the authors and the Verifier made 30 replies and 13 were
  refused; the changed code accepts 11 of the 13 as they are, among them the Research Analyst's, the Financial
  Analyst's and the Verifier's in the Workday live run. The other two hold text after the object. In the Dell run on Opus, 515 of
  739 role seconds went to refused replies, none of which held a wrong number.
- **The framework asked to upload the run.** CrewAI offered, twice in every run, to share "this execution trace":
  every prompt and reply, with the members' personas and the LSEG price. The desk gives each run a new framework
  folder, so each run looked like a machine's first. One "y" would have sent it. `model_calls.py` now sets
  CrewAI's own switches for tracing, usage reports and the version check to off, whatever the environment says.
- **Also changed.** The Verifier is shown the heading of a table (title, unit, period columns) when a figure is
  cited from inside it; it had named the period without seeing it, rightly, in the Lowe's and Dell runs. A replay
  of a folder without the licensed rows says so. A refusal for text after a closed JSON fence no longer says the
  fence is "unmatched", and the repair message asks for the object "with nothing before or after it".
- **What AI got wrong in this session, and how it was caught.** (1) Claude Code named a helper of a new test
  class `run`, which replaced the test runner's own method: the class's tests "passed" without running. Caught
  because tests that had to fail first did not. (2) It concluded that `desk.py` does not guard the console's
  encoding; it does (`utf8_mode.ensure`), as a reviewer's reproduction showed, and no change was made. (3) Two
  patches written through a shell lost their backslashes; each was refused by its own check before it changed a
  file. (4) The new XBRL rule stopped two whole-desk tests: their made-up 10-K printed three years that their
  made-up facts did not hold. The made-up facts were completed. (5) A first test of the share-count rule assumed a
  header of two different quarters is not read; the reader reads it, as before, and the test was corrected.
- **How we checked.** Every change has a test on made-up data that failed first. Copies of the Lowe's, Dell and
  Workday runs replay with the changed code, and each final report is byte for byte as saved. `python
  check_all.py`: 991 tests, no failure, four skipped (Windows 11, 2026-11-25); 961 before.
- **Not done, each seen on real data.** Quarter headers the reader does not know: "Second Quarter" beside
  "Year-to-Date" with no "Ended" (Kroger, Lululemon, Pure Storage); a third column for the quarter before
  (Broadcom, Marvell); a statement split over two tables at a page break (Synopsys); a label in the second cell
  (AutoZone); one percent sign for two columns (Dollar General). The newest Item 2.02 8-K is not always an
  earnings release (Marvell's was a merger release, Veeva's an investor-day slide): the desk then states no
  quarter claim, but its first line still calls the exhibit the earnings release. Debt to equity is not stated
  when the 10-K tags only the noncurrent line and a 10-Q holds the pair (Workday). A release table's unit printed
  under its period row is "USD as shown" (Dell). The worksheet has no repair call: any refused judgment stops the
  run after the team, and `--resume` finishes it. Its number-word rule still passes an amount in words after the
  noun ("revenues were five billion"). Return on equity is printed for negative equity (-55.11% for Lowe's): true
  to the definition and easy to misread. The error review calls two list files of the group desk type errors.
  Kroger's debt to equity (2.678) comes from its debt note's lines, which leave out finance leases; its balance
  sheet's lines include them (2.964). None of these was changed.
- **What we will not delegate again.** We will not delegate final acceptance of user-facing claims, visual accuracy, or release readiness without a human comparing the interface with the specification and saved evidence.

## 2026-11-30: a practice run on Bloom Energy stopped on its shareholders' net income

- **What happened.** On 2026-11-29 a first-time user ran the desk from the README, on a Mac, on Bloom Energy
  (BE). The run stopped in the agent team's data steps, before the team's first model call:
  `facts.json: net_income_attributable_to_parent.value does not match saved SEC XBRL evidence`. It stops the same
  way on the `main` of 2026-11-30 (`00dd8f8`).
- **What the code shows.** Bloom's 10-K for 2025 (0001628280-26-006516) files its consolidated net income
  (`ProfitLoss`, -87,140,000) and the minority's share of it (`NetIncomeLossAttributableToNoncontrollingInterest`,
  1,294,000), and no figure for its own shareholders: its `NetIncomeLoss` facts end with 2023. The desk read the
  minority's share only under the tags for its redeemable and nonredeemable parts, found neither, and took the
  consolidated loss for the shareholders' (`equity_research_desk.py`, since the overhaul of 2026-11-19). It tagged
  that figure "ProfitLoss (no NCI income fact reported)", and the hook (`desk_hook.check_facts`) looked that text up
  as an XBRL tag, found nothing and stopped the run. A figure computed as consolidated less the minority's share,
  tagged "computed from ...", would have stopped it the same way. The stop kept a wrong number out of the report:
  Bloom's filed diluted EPS, -0.37 on 240,402,000 diluted shares, fits its loss less the minority's share
  (-88,434,000, or -0.368 a share), not the consolidated loss (-0.362).
- **What changed.** The desk reads the plain tag first. A shareholders' figure that the desk computes now names the
  filed facts it comes from, each with its sign (`inputs`, and `prior_inputs` for last year's). The hook finds each
  one in SEC's saved company facts, at the fact's own period end and in a filing the fact cites, and checks the
  value against their signed sum, exactly. A fact with no inputs is checked as before, and the tags that reports
  print are unchanged. A row of the README's troubleshooting table explains the message.
- **How we checked.** Eleven new tests on made-up facts (`tests/test_group_formulas.py`): the plain tag is read,
  and return on equity uses the result; the hook passes the computed figure and the consolidated one, and refuses
  a sum that is off by one, a wrong prior-year value, an input that SEC does not hold, an input of another year or
  from a filing that the fact does not cite, a sign that is not plus or minus one, and a descriptive tag with no
  inputs. The tests that read the tag and pass the two figures fail on the code before the change. Bloom's seven
  data steps, run again with no model: the hook's fact and calculation checks pass, the shareholders' loss is
  -88,434,000 (last year -29,227,000), and return on average equity is -13.29% (-13.09% with the consolidated
  loss). `python check_all.py`: 1008 tests, eleven of them new, no failure, four skipped (Windows 11, 2026-11-30).
- **Not done.** A filer that files the minority's share only in its redeemable and nonredeemable parts, with no
  total: the desk reads one of the parts. The whole run, with its models, was not repeated on Bloom. On Bloom, step
  6 states no quarter claim (the release reader found no table row), and the worksheet's statement reader finds
  no earnings row in the 10-K, so the worksheet states no owner cash flow; neither was looked into.
- **What we will not delegate again.** We will not delegate final acceptance of user-facing claims, visual accuracy, or release readiness without a human comparing the interface with the specification and saved evidence.

## 2026-11-30: a dry run on the 34 U.S. companies reporting in the week of November 30

- **What happened.** To choose the Week 7 live record, the desk's seven data steps were run with no model and no
  price on every company on Nasdaq's earnings calendar for November 30 to December 4 (read 2026-11-30) that is
  worth more than $5 billion and files a 10-K: 34 companies. The banks of Canada and Descartes (40-F) and BHP,
  Trip.com, NIO, VinFast and KT (20-F) were left out; the desk does not read those forms. No run stopped, and the
  hook's checks of facts and of calculations passed for all 34. But the quarter's three claims were not stated
  for 11 companies, debt to equity for 22, and free cash flow for one. Rubrik's return on average equity was
  +65.00% for a loss of $348.8 million, and Netskope's +466.84%.
- **What the code shows.** Nine of the eleven releases print their income statement in a layout the reader did
  not know: a revenue row named "Total service revenues and vehicle sales" (Copart) or "Sales" (Kroger); an EPS
  row named "Basic and diluted" under "Net loss per share:" (Asana), "Net EPS – diluted" (Donaldson), "... per
  diluted common share" after "attributable to" (Kroger, Victoria's Secret), or "Diluted net (loss) income per
  common share" (PVH); headers "SECOND QUARTER" and "YEAR-TO-DATE" with no "Ended" (Kroger); the date inside each
  header cell, "13 Weeks Ended August 1, 2026" (Macy's); dates in figures, "8/2/26" (PVH); a share of sales
  beside each amount with one percent sign for two columns (Dollar General); and the span only in the title above
  a table of years (Brown-Forman). The other two newest Item 2.02 8-Ks hold no income statement (Marvell's of
  November 2, Veeva's investor day of November 5). For claim 7: Okta's convertible notes stand on two lines of
  their own; Marvell's current line is tagged ShortTermBorrowings, and with its noncurrent line it adds up to
  LongTermDebt; Macy's files DebtCurrent as zero beside one noncurrent line; American Eagle and ServiceTitan file
  LongTermDebt as zero. The ratio over negative equity is the course's definition, but nothing said what its sign
  meant: a loss over a stockholders' deficit reads as a return.
- **What changed.** The release reader reads the nine layouts (`equity_research_desk.py`: `REVENUE_TIERS`,
  `EPS_ROW`, `SPAN`, `cell_period`, `span_date`, `read_quarter_table` and `row_amounts`); the two new revenue
  tiers come last, so "Total revenues" and "Net sales" still win where a table has them. Claim 7 has three more
  proofs, each from the same 10-K at the same date, and each only when no other line of long-term debt holds an
  amount there: a current line filed as zero, a pair of convertible-note lines, and a total filed as zero, which
  is no long-term debt. ShortTermBorrowings is read as the current portion under the proof that DebtCurrent
  already had: the two lines add up to LongTermDebt in the same filing. A return on average equity over negative
  average equity, and a debt to equity over negative equity, keep their figure and now carry a note, which the
  claims table prints beside the formula.
- **How we checked.** New tests on made-up data (`tests/test_quarter_layouts.py`, `tests/test_debt_pairs.py`,
  `tests/test_group_formulas.py`, `tests/test_core_claims.py`): one for each layout, proof and note, and tests
  that a convertible pair beside another line of debt, a zero beside another line, a total that disagrees,
  short-term borrowings that do not add up, one line of convertible notes alone, a title that names two groups
  and an adjusted EPS row are still refused. Each new reading fails on the code before the change. One older test
  used "Total sales" as a label no reader knew; it now uses "Total turnover", and checks that "Total sales" is
  read in the quarter's own column. The dry run again on the 34 companies: no run stopped and the hook passed all
  34; 32 claims are stated that were not (the quarter's three for nine companies, debt to equity for five), and
  each was checked by hand against the release or the 10-K; the 348 claims stated before read the same, and four
  of them now carry the note (Rubrik's and Netskope's return on equity, Box's return on equity and debt to
  equity). Sixteen companies have all eleven claims, from six. `python check_all.py`: 1033 tests, 25 of them new,
  no failure, four skipped (Windows 11, 2026-11-30).
- **Not done.** Eleven of the companies file no line of long-term debt at all, and four only one line of
  convertible or senior notes (Rubrik, Netskope, Snowflake, Guidewire): their facts do not show that the rest is
  zero, so claim 7 is still not stated for them. Cooper files no LongTermDebt total that would show its DebtCurrent line, which
  holds short-term borrowings, to be a current portion; Asana's term loan is current and has no line of its own on
  the balance sheet; neither is read. Veeva's cash flow statement has one investing line, "Long-term assets",
  tagged PaymentsForSoftware, so claim 8 is not stated. Marvell's and Veeva's quarter claims wait for their
  releases of December 1 and 3; the entry of 2026-11-25 found a third column for the quarter before in Marvell's
  release table, which the reader does not read. No whole run with the models was made on these companies.
- **What we will not delegate again.** We will not delegate final acceptance of user-facing claims, visual accuracy, or release readiness without a human comparing the interface with the specification and saved evidence.

## 2026-12-01: NVIDIA's quarter claims were not stated, because its release indents "Diluted"

- **What happened.** Before the presentations the desk's seven data steps were run, with no model and no price, on
  the three companies of the live record, on the `main` of 2026-12-01 (`f65b780`). No run stopped and the hook
  passed all three. Cisco stated all eleven core claims. Workday stated ten: debt to equity is not stated, as in its
  live run (one line of long-term debt, no proof of the current portion). NVIDIA stated eight: the quarter's
  revenue, its growth and its diluted EPS (claims 9 to 11) were missing. The Week 5 live report on NVIDIA came from
  the base desk, so the group desk's reader had never been run on this release.
- **What the code shows.** In NVIDIA's release of 2026-11-17 (8-K 0001045810-26-000088, Exhibit 99.1) the income
  statement prints "Net income per share:" and then "Basic" and "Diluted" in the second cell of their rows, after
  an empty first cell. `read_quarter_table` (`equity_research_desk.py`) took the first cell for the label, so the
  row had no name, no EPS row was found, and the table was not read.
- **What changed.** When the cells before it are empty, the first cell that starts with a letter is the row's label.
  A row whose first filled cell is an amount, a currency sign or a dash has no label, as before.
- **How we checked.** Five new tests on made-up data (`tests/test_quarter_layouts.py`). The two that read an
  indented "Diluted" row and an indented revenue row fail on the code before the change. The three refusals pass
  on both: an indented count of diluted shares is not the EPS, an indented row under a non-GAAP heading is not
  read, and a row of amounts with no words gets no label. The data steps again on the three companies: NVIDIA
  states all eleven claims, and its three new ones were read against the release by hand (revenue 115,844 and
  57,006 in millions, diluted EPS 2.70). On the 34 companies of the sweep of 2026-11-30: none stopped, the hook
  passed all 34, 381 claims read the same and none was lost; Copart's three quarter claims changed, because Copart
  published a new release that morning. `python check_all.py`: 1048 tests, five of them new, no failure, four
  skipped (Windows 11, 2026-12-01).
- **Not done.** NVIDIA's EPS claim cites the first line of the release that prints the label and the value, which
  is in the summary table above the income statement; the value is the same. No whole run with the models was made
  on the three companies after the change.
- **What we will not delegate again.** We will not delegate final acceptance of user-facing claims, visual accuracy, or release readiness without a human comparing the interface with the specification and saved evidence.

## 2026-12-02: a practice run printed a P/E of 105,714, from a close in Colombian pesos

- **What happened.** On 2026-12-01 two whole practice runs were made on NVIDIA from `main` (`6c1d9b0`). The first,
  with LSEG Workspace closed, finished with no price. The second, with Workspace open, finished in 10.6 minutes;
  the Verifier marked all 172 claims correct and the hook passed every part. Its report printed "the saved P/E is
  105714.286 times", from a close of 518,000 on 2026-11-17. Nothing from that run was published: it is a practice
  run, and `runs/practice/` is not committed.
- **What the code shows.** The closes reader (`closes_reader.py`) asked LSEG for the bare ticker, and converted it
  to a RIC only when LSEG could not resolve it. LSEG reads a bare ticker as a RIC of its own. For this ticker that
  RIC is the company's line on the Bolsa de Valores de Colombia, quoted in pesos; the Nasdaq line, `NVDA.O`, closed
  at 155.46 U.S. dollars that day, which gives the P/E of 31.7 that the Week 5 live report printed. The reader
  asked for the currency only with the worksheet's volumes, and checked it nowhere. The Verifier and the hook
  check a number against its saved source, and the source said 518,000. The Week 6 live report is not affected:
  LSEG cannot resolve "WDAY", so the reader converted it to `WDAY.O`.
- **What changed.** A bare ticker is converted to its one regular U.S. equity RIC before any close is asked for;
  when the conversion gives no single RIC, the ticker is asked for as before. Every request asks for the close's
  currency, and closes in any currency but U.S. dollars are refused: the run has no price, its P/E is not stated
  and the worksheet's view is "not computed". A request that LSEG fails with an error of its own is made again
  after 3 and then 6 seconds: on 2026-12-01 about one request in three failed with "The unexpected error occurs
  during data collection" and passed when made again, and two requests of the second run's worksheet failed that
  way.
- **How we checked.** Twelve new tests on made-up tickers with a stand-in LSEG library
  (`tests/test_lseg_instrument.py`). Of the nine on the instrument and the currency, five fail on the code before
  the change; the other four hold on both. Three test the retry. With Workspace open, the changed reader was asked
  nine times for NVIDIA, Cisco and Workday: each answer came from `NVDA.O`, `CSCO.O` or `WDAY.O`, in U.S.
  dollars. `python check_all.py`: 1060 tests, twelve of them new, no failure, four skipped (Windows 11,
  2026-12-02).
- **Not done.** No whole run was made with the changed reader. A close with no currency printed beside it is kept,
  because LSEG does not always print one. The legacy closes reader (`closes.py`, the hit-rate table's) was not
  changed. Neither the Verifier nor the hook checks that a P/E is of a plausible size.
- **What we will not delegate again.** We will not delegate final acceptance of user-facing claims, visual accuracy, or release readiness without a human comparing the interface with the specification and saved evidence.

## 2026-12-02: a run stopped in its worksheet on the fifteenth digit of the purchase fraction

- **What happened.** After the closes reader was fixed, whole practice runs were made on the three companies of the
  live record from `main` (`7f3a568`), with LSEG Workspace open. NVIDIA's finished in 9.1 minutes: its close came
  from `NVDA.O` in U.S. dollars and its P/E read 31.727. Workday's finished in 6.0 minutes. Cisco's stopped in its
  worksheet after its team report was finished and checked: "Purchase fraction does not match its source or printed
  inputs".
- **What the code shows.** The worksheet (`skills/spinoff-worksheet/scripts/worksheet.py`) computed the median of
  the daily close times volume, the purchase as a fraction of it, and the daily capacity in binary floating-point
  arithmetic, and printed each to fifteen significant digits. The hook (`hooks/worksheet_format.py`) computes the
  same three in decimal arithmetic from the saved rows and compares each printed figure at its last digit. For
  Cisco's sixty days the two fractions differed in the fifteenth digit. Nothing in the data was wrong. A run with
  no price never reaches this check, and before 2026-12-02 few runs had a price.
- **What changed.** The worksheet computes the three figures in decimal arithmetic, as the hook does, and saves
  each as the number its fifteen printed digits name. The hook is unchanged.
- **How we checked.** Four new tests (`skills/spinoff-worksheet/tests/test_liquidity_digits.py`) on 400 made-up
  series of closes and volumes: every printed median, fraction and capacity agrees with the hook's arithmetic, and
  the required days are the same. On the code before the change the fraction disagrees for 18 of the 400 series,
  about one run in 22. On the saved rows of the stopped run, the old fraction disagrees with the hook's and the new
  fraction, median and capacity agree. `python check_all.py`: 1064 tests, four of them new, no failure, four
  skipped (Windows 11, 2026-12-02).
- **Not done.** The stopped run was not finished: `desk.py --resume` from `main` would stop the same way until this
  change is there. No whole run was made with the change. The worksheet's other printed results (owner cash flow,
  the value range) are still computed in binary arithmetic; the value range has printed to the cent since
  2026-11-20 for the same reason. The worksheet's view was "not computed" in all three runs: it found no exact
  count of shares outstanding for NVIDIA or Workday.
- **What we will not delegate again.** We will not delegate final acceptance of user-facing claims, visual accuracy, or release readiness without a human comparing the interface with the specification and saved evidence.

## 2026-12-02: the worksheet's view was "not computed" for all three companies of the live record

- **What happened.** The whole practice runs of 2026-12-02 on Cisco, NVIDIA and Workday each ended with the
  worksheet's view "not computed", and Workday's stated no debt to equity (claim 7). A dry run of the data steps
  on 37 companies the same day (the three, and the 34 of the 2026-11-30 dry run) stopped on none, but read no
  quarter from the releases Credo and Marvell filed on 2026-12-01 (claims 9 to 11).
- **What the filings show.**
  - NVIDIA's cover pages word the share count: "24.1 / billion." on its 10-Q, and its XBRL cover fact holds the
    same 24,100,000,000. No filing states the count more closely.
  - Workday's cover pages give a count for each class and no total: "approximately / 194 / million shares of
    the registrant's Class A common stock and / 44 / million shares of the registrant's Class B common stock
    outstanding."
  - Workday's balance sheet has one debt line, "Debt, noncurrent", and files no current line and no total. Its
    debt note ends at that line: total principal of 3,000 less unamortized discount and issuance costs of 13 is
    2,987 (USD millions), the noncurrent line, all three tagged in the same 10-K at the same date.
  - Credo's and Marvell's statements print three columns under "Three Months Ended" (the latest quarter, the
    quarter before it, the same quarter a year before) and two under "Six" or "Nine Months Ended". The release
    reader divided the period columns evenly among the groups, and five do not divide by two.
  - Cisco's cash flow statement prints "Depreciation, amortization, and other" (2,540 in USD millions for fiscal
    2026). The row is in a tag of Cisco's own, so SEC's company facts do not hold it, and the reader uses a
    statement row only when they do (2026-11-25).
- **What changed.** On 2026-11-23 a worded count and a count for each class were left unread on purpose. That is
  reversed here, on Greg's instruction that the desk compute a view for the companies of the live record: the
  rules file asks that every figure be cited by filing, section and date, and a cover page's own count meets that.
  - `skills/spinoff-worksheet/scripts/statements.py` reads a count the cover words, and two classes that each
    state a count, exact or in words, which it adds; the sum is printed in the citation. A cover that names a
    third class is not read, and neither is one class's count alone. The worksheet's "Not known" list says when
    the cover's count is rounded. `hooks/worksheet_format.py` checks each new citation against the saved cover.
  - `equity_research_desk.py`: a noncurrent debt line stands alone, with no current portion, when
    `DebtInstrumentCarryingAmount` less `DebtInstrumentUnamortizedDiscountPremiumAndDebtIssuanceCostsNet` in the
    same 10-K at the same date equals it, no other line of long-term debt holds an amount, and the total tag, if
    filed, agrees. Groups of period columns of unequal size are read when the table's latest date marks exactly
    one column of each group, as its first or as its last (`uneven_groups`).
  - A depreciation row that adds other items is still not read. The worksheet's reason now says so in words: "the
    cash flow statement prints depreciation and amortization in one row with other items, which the method does
    not add back".
  - The worksheet's method, its rates and the rules file are unchanged.
- **How we checked.** Eighteen new tests on made-up data: eight on the cover counts
  (`skills/spinoff-worksheet/tests/test_worded_cover_counts.py`), each citation read by the reader and then
  checked by the hook, with wrong counts, dates and a third class refused; four on the debt note
  (`tests/test_debt_pairs.py`); six on the unequal groups (`tests/test_quarter_layouts.py`). One older test, which
  held that the three cover layouts are not read, now holds what each reads. `python check_all.py`: 1082 tests, no
  failure, four skipped (Windows 11, 2026-12-02). The dry run on the 37 companies: none stopped; of the 384 core
  claims stated for the 34 on 2026-11-30, 351 read the same, 30 changed (claims 9 to 11 of ten companies that had
  filed a new release) and Credo's three were lost to its new release's layout; after the change Credo's and Marvell's claims 9 to 11 are stated, and each agrees with the sentence of its own
  release (Credo: revenue of $540.2 million, up 101.5% year over year, GAAP diluted $0.80; Marvell: net revenue of
  $3.155 billion, $0.75 per diluted share). Whole runs from the changed code with LSEG Workspace open
  (practice runs, not committed): all three finished, and each final report states all eleven core claims.
  NVIDIA's worksheet computes a low value of 30.23 and a mid value of 43.19 USD per share from 24.1 billion shares,
  against a close of 156.67, and its view is "down". Workday's computes 40.50 and 57.86 from 238 million shares,
  against 173.20, view "down"; its debt to equity reads 0.383 (2,987 / 7,805). Cisco's view is "not computed",
  with the reason above. The hook passed each worksheet.
- **Not done.** Cisco's view stays "not computed" until the team decides whether its row with other items is the
  method's depreciation and amortization; that is a choice about the method, and it is the team's. Debt to equity
  is still not stated for 17 of the 37, which file no line of debt that the desk can prove complete: a missing
  line is never read as zero. Veeva's newest Item 2.02 8-K on 2026-12-02 is an investor-day exhibit with no statement, so its quarter
  is not stated until it files its release. A value per share from a rounded count carries the cover's rounding
  (NVIDIA's is to the nearest 0.1 billion shares). The reports of the live record are not changed.
- **What we will not delegate again.** We will not delegate final acceptance of user-facing claims, visual accuracy, or release readiness without a human comparing the interface with the specification and saved evidence.

## 2026-12-02: a depreciation row with other items is read as the method's depreciation and amortization

- **The decision.** The entry above left Cisco's view "not computed" until the team decided about its row
  "Depreciation, amortization, and other". Greg decided the same day: use the row as the filing prints it.
- **What the filing shows.** Cisco's cash flow statement has no other row of depreciation and amortization. The
  row reads 2,540, 2,811 and 2,507 (USD millions) for fiscal 2026, 2025 and 2024. The filing does not say how much
  of it is the other items. Cisco files the row in a tag of its own, so SEC's company facts do not hold it.
- **What changed.** `skills/spinoff-worksheet/scripts/statements.py` reads such a row as the method's depreciation
  and amortization, cited under the filing's own label. Since 2026-11-25 a statement row is used only when the
  company's XBRL facts hold it; that check guards against a misread unit or year. For this row it cannot be made,
  so the row is used only for a year whose capital-spending row, in the same statement, the facts hold: the same
  heading gives both rows their unit and their columns. The worksheet's "Not known" list says the row holds other
  items. The hook is unchanged: it already checks a cited row against the saved statement under its label. A row
  that adds accretion is still not read. The rules file is unchanged.
- **What it does to the figure.** Owner cash flow is higher by whatever the other items are, and so are the low
  and mid values. The worksheet prints the label, so a reader sees which row was used.
- **How we checked.** Three new tests in `skills/spinoff-worksheet/tests/test_worded_cover_counts.py` on made-up
  statements: the row read and passed by the hook when the spending row vouches for it, a year left out when the
  facts hold another spending amount, and the row not taken by a method of depreciation alone. One older test,
  which held that the row is not read, now holds that it is read and marked. On the 37 saved dry-run folders the
  reader's result changes for Cisco alone. `python check_all.py`: 1084 tests, no failure, four skipped (Windows
  11, 2026-12-02). A whole run on Cisco from the changed code with LSEG Workspace open (a practice run, not
  committed): it finished, its final report states all eleven core claims, and its worksheet computes a low value of
  32.67 and a mid value of 46.67 USD per share from 3,942,448,184 shares, against a close of 101.68; the view is
  "down". The hook passed the worksheet.
- **Not done.** Of the 37 companies, the worksheet's reader establishes both of its inputs for 6; for the others
  the view says "not computed", with the reason.
- **What we will not delegate again.** We will not delegate confirmation of market-data availability, currency, timestamps, or entitlement status. A human will validate the actual data and distinguish a successful connection from a successful price retrieval.

## 2026-12-03 — Salesforce live record review

The saved role attempts record rejected drafts from the Research Analyst, Financial Analyst, Investment Advisor and Verifier. The final Financial Analyst attempt lists four omitted claim IDs. The review code now reads those attempt logs. A synthetic test reproduced the missed rejections before the review rule changed. The original desk run completed and its 58 hook records show no refusal.

The [Salesforce error report](<../runs/live/CRM_2026-12-03_08-07-23.550263/Error Documentation Salesforce, Inc., 4.md>) compares the buyback timing and debt discussion with the saved 10-Q and traces the missing worksheet inputs to the annual cash flow statement. The effect on the Hold rating is unknown.

## 2026-12-06: the worksheet's hook ends a statement where its reader does, and Markdown bold is not arithmetic

- **What went wrong.** Three defects that `main` had carried since 2026-11-19 (commit `927033d`, whose message
  names no AI tool, so whether AI wrote that code is the team's to say), each stopping a run in its worksheet after
  the paid team part:
  - the hook read a 10-K's last statement on to the end of the filing, so one non-dollar currency mark in the notes
    made it refuse every cash-flow number the worksheet cited (audit finding S3-01);
  - the hook averaged owner cash flow only over fiscal years whose end dates' year numbers differ by exactly one, so
    it refused a 52/53-week year that ends in early January after one that ended in late December (S3-01);
  - the worksheet's numeric check read Markdown asterisks in the model's judgment as arithmetic (L2-01).

  A fourth, in a test: a seeded test gave a second Python process 60 seconds, and failed `check_all.py` once on 2026-12-06 when
  the computer was slow. Why it was slow that once is not known.
- **How we caught it.** The audit's fresh-clone run on a company the desk had never seen stopped in its worksheet
  (2026-12-01), and its sweep found the second cause. The test's time limit was caught by running `check_all.py`
  on `main` before Checkpoint 4 and reading the saved log.
- **What changed.** Four commits of the audit branch were brought to `main` with `git cherry-pick -x` (their
  messages name the originals): the hook ends a statement no later than the reader does and counts fiscal years as
  the reader does; the worksheet ignores Markdown asterisks in its numeric check. The seeded test's limit is 300
  seconds; what it asserts is unchanged. One comment block conflicted with the 2026-12-02 decision on a depreciation
  row with other items: both facts are kept, and the row's reading is unchanged.
- **How we checked.** Each fix came with its tests on made-up filings (15 new tests): a worksheet of that shape
  passes, and a currency mark inside the statement, a row from the notes and an amount changed by one are still
  refused. `python check_all.py`: 1109 tests, no failure, five symlink tests skipped (Windows 11, 2026-12-06).
  Nine saved runs were replayed as copies with the network blocked, among them three with a computed view and the
  Week 7 live run: each passed with its final report unchanged.
- **Not done.** No whole run with models was made from this code. The rest of the audit branch is not merged.
- **What we will not delegate again.** We will not treat an automated error count or model judgment as a verified finding. A human will inspect the cited source, reproduce material calculations, and approve classifications.

## 2026-12-06: the legacy setup check failed a working LSEG setup, and no check asked anyone before a run

- **What went wrong.** Two things a new user meets in the README's step 3, before a first run:
  - `check_env.py` printed `FIX`, "Run: python -m pip install lseg-data", and ended with exit code 1 whenever
    `LSEG_APP_KEY` was set and the Python that ran it had no `lseg-data`. The line was right when it was written
    (2026-11-11, commit `5941fb3`, whose message names Claude as co-author). It stopped being right on 2026-11-21:
    commit `12b1711` moved LSEG into a separate environment, which a closes reader uses when its own Python has no
    library, and left this line as it was. That commit's message names no AI tool, so whether AI wrote it is the
    team's to say. In `.venv-desk`, which never holds the library, the check then failed on a working setup, and
    its advice put an unpinned library into the environment whose versions are pinned (audit finding B-2; the
    team's November code audit lists the line as D8).
  - The group desk had no check that asks anyone. `check_pipeline.py` passed while the model key had no credit:
    on 2026-11-21 and again on 2026-11-29 a run found that out at its first model call (the README's row on the
    page; audit findings L7-11 and L7-14).
- **How we caught it.** The audit's fresh-clone run followed the README with the team's settings (2026-12-01): the
  step's key check ended with exit code 1 in each of its three attempts. The audit's own runs stopped at their
  first role call on 2026-11-29, when the key ran out of credit the second time.
- **What changed.** In `check_env.py`, when its own Python has no `lseg-data`, the separate environment's own check
  decides, the one `check_lseg.py` runs: it imports the library there, opens no session and asks no price. With the
  key set and no Python here that can read LSEG, the line is still `FIX`, now with that check's reason and
  `docs/lseg-setup.md`. The audit's preflight commit was brought to `main` with `git cherry-pick -x` (its message
  names the original): `check_pipeline.py --online` asks SEC EDGAR once, the model provider for at most one output
  token, and LSEG for a session for about 20 seconds, then prints `ready` or `not ready`. Without `--online` the
  check asks no one, as before, and that is the one the page runs.
- **How we checked.** Seven new tests of the LSEG line and the audit's fifteen of the preflight, on made-up
  settings with every request, model call and LSEG check stubbed; on the code before the change, four of the seven
  failed. `python check_all.py`: 1131 tests, no failure, five symlink tests skipped (Windows 11, 2026-12-06). The
  changed `check_env.py` was run on made-up settings in `.venv-desk`: exit code 0 with a separate environment
  named, exit code 1 without one. The preflight was run once for real in a fresh clone (2026-12-06, 17:32
  Eastern): SEC EDGAR answered, the model answered a one-token request, and it printed `ready` after 12 seconds.
  Nine saved runs were replayed as copies with the network blocked: each passed with its final report unchanged.
- **Not done.** No whole run with models was made from this code. The preflight's LSEG line has not been seen to
  pass on this code: the clone had no LSEG environment, so that line was a note. The page does not offer the
  preflight. The code audit's row D8 still says "open"; that file is the team's to edit. The rest of the audit
  branch is not merged.
- **What we will not delegate again.** We will not delegate final acceptance of user-facing claims, visual accuracy, or release readiness without a human comparing the interface with the specification and saved evidence.

## 2026-12-06: a reply's length limit went to every provider under one name, and OpenAI refused it

- **What went wrong.** For a model that is not Claude, the worksheet's one model call set the limit on the reply's
  length as `max_tokens=4096`, whatever the provider (commit `086a312` of 2026-11-22, whose message names Claude as
  co-author). The preflight's one-token request, brought to `main` on 2026-12-06, did the same. OpenAI's chat
  models take that limit as `max_completion_tokens`, and its newer ones refuse `max_tokens`. CrewAI 1.15 passes the
  name on as it is given. A run on an OpenAI key therefore paid for the five roles and the Verifier, finished the
  team's verified report, and stopped in the worksheet with no final report. The roles' calls set no such limit.
- **How we caught it.** A member's run on an OpenAI key, on Walmart: the desk produced a verified report, and the
  worksheet stopped because OpenAI rejected the setting (the member's note in `manual.md`, committed 2026-12-01).
  The note says the worksheet passed after the setting was changed. That change was not on `main`: on 2026-12-06,
  in a read of `main` before the talk, both calls still sent the old name.
- **What changed.** `model_calls.reply_limit` gives the limit under the name the model's provider takes:
  `max_completion_tokens` for a model written `openai/...`, and `max_tokens` for every other provider and for a
  server of your own that `LLM_BASE_URL` names. The worksheet's call and the preflight's both use it. Nothing else
  of the worksheet changed: not its rules, its prompt, its view or its checks.
- **How we checked.** Eleven tests in `tests/test_reply_limit.py` and one in the worksheet's tests, with made-up
  model names. Two of them build CrewAI's own client for an OpenAI model, call nothing, and read the limit in the
  body of the request it would send: `max_tokens` with the old setting, `max_completion_tokens` with the new one.
  The tests of the desk's two calls failed on the code before the change. `python check_all.py`: 1206 tests, no
  failure, five symlink tests skipped (Windows 11, 2026-12-06).
- **Not done.** No run on an OpenAI key was made on this code: the computer the change was made on holds an
  Anthropic key only. Whether an OpenAI model refuses another setting the desk sends is not known.
- **What we will not delegate again.** We will not delegate final acceptance of user-facing claims, visual accuracy, or release readiness without a human comparing the interface with the specification and saved evidence.

## 2026-12-06: the core claims named a tag or line numbers, and no line of the filing

- **What went wrong.** The final report's table of the 11 core claims gave each annual claim's source as an XBRL
  tag with its period and accession number, each computed claim's as "computed in code" with its formula, and each
  release claim's as a file name with line numbers (`desk_role_contracts.core_claims_table`, first written in
  commit `004a1f0` of 2026-11-21, whose message names Claude as co-author). The course's reader spot-checks one
  core claim of the report the desk writes in the talk, and asks whether it carried a line the filing contains. A
  tag is not such a line, and neither are line numbers of the desk's own saved text file.
- **How we caught it.** The team's audit of the desk listed it (finding L7-06). On 2026-12-06 the Week 7 live
  report was read against the course's ranking questions: none of its eleven claims carried a printed line.
- **What changed.** `core_claim_lines.py` finds, in the 10-K text a run saved, the row that prints each annual
  fact: a label of words and the two years' figures, both from the saved facts. It looks for the figures as a
  statement prints them, in millions (whole or with one decimal), in thousands or in dollars, and uses no list of
  line names. The figures may stand in three orders: this year then the prior year, the older year first, or one
  other figure between the two (a statement that prints each year's share of sales beside the year). Cells that
  print nothing are passed over, and so is a note in brackets between the label and the figures. A label only
  chooses between rows that print the same two figures: the row that names dilution for diluted EPS, the row that
  says "current" for the current portion of debt, and a row labelled only "Total" after every other. The desk
  saves the rows as `core_claim_lines.json`. The final report's table prints each beside its claim's source, and
  the release claims print the line their saved source quotes. The hook finds the rows again and refuses a saved
  file that differs. A row that is not found leaves its claim and its source as they were. The team's report,
  everything a role or the Verifier reads, and every stated value are unchanged. This was one member's decision
  (gkotsivi-ui, 2026-12-02); its pull request says so, so that the other two members can object.
- **How we checked.** 49 tests on a made-up 10-K (`tests/test_core_claim_lines.py`); the whole-desk test now
  asserts the lines in its final report and their absence from the team's report. Nine saved runs, on eight
  companies, were replayed as copies with the network blocked: each passed with its final report unchanged, since
  none had saved lines. Each copy was then composed again with lines and replayed: all nine passed, only rows of
  the core table differed, and `report.md` and `verified_report.md` were byte for byte what they were. The row was
  found for 74 of the 76 annual facts that have a value, and each of those lines was read: its label names its
  fact. The finder was then run, with no model and no request, on every 10-K text that earlier runs and data-step
  sweeps had saved on the computer, with the facts saved beside each: 99 filings of 98 companies. It found the row
  for 740 of 785 facts, and every row in 65 of the 99 filings. Several of the rules above come from that sweep.
  The first version looked for this year's figure before the prior year's, in whole millions, thousands or
  dollars: it missed statements that print the older year first (31 of the rows now found) or millions with one
  decimal (46), and it quoted a year's repayments of debt as the current portion where the two amounts were
  equal. Each quote was checked to be the text's own lines. The sweep lists every row whose label holds none of
  the words expected for its fact: 11 of the 740, each read, each the fact under another name (for example
  "Operating cash flows", "Long-term obligations", "Earnings before interest and taxes"). The page shows the
  table with its lines as a table of four columns. `python check_all.py`: 1206 tests, no failure, five symlink
  tests skipped (Windows 11, 2026-12-06).
- **Not done.** No whole run with models was made from this code. In the sweep 45 of the 785 facts got no line: 23
  have a zero in one of the two years (19 of them a current portion of debt, as are the two not found in the nine
  runs), 8 are two round figures, 9 are figures of two filers that the 10-K text prints in no form tried, 2 are
  debt figures whose two years the filing prints in no one row, 2 are a total or a per-share row with no label
  cell, and 1 has no prior year saved. A figure beside a zero or a dash says too little to tell its row from another. A line
  is no condition for stating a claim; making it one is the team's to decide. The row quoted is the first that
  prints the two figures, which may stand in a table before the statement itself. The label is quoted and not
  judged: where a filer files a tag for something other than the claim's name, the line shows it and the claim
  does not (the next entry). The legacy desk's report is as it was. The table still prints a per-share figure
  without its last zero ("$7.8" where the filing prints 7.80): the table with lines states every value exactly as
  the table without them, and a change to how a figure prints changes the text of every report.
- **What we will not delegate again.** We will not delegate final acceptance of user-facing claims, visual accuracy, or release readiness without a human comparing the interface with the specification and saved evidence.

## 2026-12-06: a part of a company's revenue was read as its total revenue

- **What went wrong.** The desk reads total revenue as the first tag of its list that states the year, and
  `Revenues` comes first (the order came with commit `927033d` of 2026-11-19, whose message names no AI tool, so
  whether AI wrote it is the team's to say). A 10-K can file `Revenues` for a part of the business. NetApp's 10-K
  for the year ended 2026-04-24 (accession 0001193125-26-259683) does. SEC's company facts hold 6,237 million
  under `Revenues`, which is the 10-K's row "Hybrid Cloud segment net revenues", and 6,925 million under
  `RevenueFromContractWithCustomerExcludingAssessedTax`, which is its row "Net revenues". A report on NetApp would
  have stated total revenue of $6.237 billion, growth of 5.59% and an operating margin of 26.84%, where the
  filing's total gives $6.925 billion, 5.37% and 24.17%. The hook would have passed all three: each is a filed
  fact, or computed from filed facts. No report on NetApp was ever written. The company filed an earnings release
  on 2026-12-01, so it can be the instructor's pick in the talk.
- **How we caught it.** By the filing lines of the entry above. On 2026-12-06 the line finder was run on every
  saved 10-K text and the labels of the rows it quotes were read. Beside one "total revenue" the label read
  "Hybrid Cloud segment net revenues".
- **What changed.** `Desk.total_revenue`, in `equity_research_desk.py`, checks the first tag's figure against the
  filer's own arithmetic: gross profit plus cost of revenue, from the same 10-K and the same year. When that sum
  is larger than the first tag's figure and is exactly what another revenue tag of the list states, the desk reads
  that tag, with its own prior year from the same 10-K. In every other case the first tag stands. Two simpler
  rules were considered and not used. "Take the larger tag" would state Brown-Forman's sales including excise
  taxes (5,082 million, against net sales of 3,928 million), on a filing saved here. "A first tag smaller than
  the contracts tag is never the total" has no proof behind it: a total that includes a loss on hedges is smaller
  than the revenue from contracts. The code names no company. The course's rule that a core claim is the filing's
  own number is the reason for the change; no view, conviction or factor is decided by it.
- **How we checked.** 14 tests on made-up facts (`tests/test_total_revenue.py`). The part is passed over for the
  total; either cost tag gives the proof; the prior year, the growth and the margin follow the proven tag; the
  hook finds the new fact in the saved company facts; and in eight other cases the first tag stands. Five of the
  14 failed on the code before the change. The code of `main` and the changed code each compiled the annual facts
  of the 126 distinct SEC company-facts files saved on the computer, of 99 companies: neither raised an error, and
  the facts of two companies differ, in revenue only. NetApp's are the figures above. Central Garden & Pet's total
  revenue goes from 2,943.3 million, a rounded figure of its segment table, to 2,943.353 million, its statement's
  own; its growth (-5.94%) and operating margin (9.70%) print as before. On the 99 saved filings the proof agrees
  with the first tag in 61, changes the tag in these 2, gives a smaller sum in 1, and is not there in 35, which
  file no gross profit; none of those 35 files a larger amount under another revenue tag. After the change the
  filing line beside both companies' total revenue is the statement's own: "Net revenues $ 6,925 $ 6,572" and
  "Net sales $ 2,943,353 $ 3,129,064". The revenue of the eight companies of the nine saved runs does not change,
  and the nine runs replayed with their final reports unchanged. `python check_all.py`: 1206 tests, no failure,
  five symlink tests skipped (Windows 11, 2026-12-06).
- **Not done.** No whole run with models was made from this code, on NetApp or on any company. A filer that files
  no gross profit gets no proof: 35 of the 99. The same kind of error stands for operating income. Two of the 87
  saved filings with an operating income file `OperatingIncomeLoss` for the total of their segments' operating
  income, and two for earnings before interest and taxes. No arithmetic of the filed facts tells these apart, so
  the README lists it as a known limit and the filing line shows the label. Where a filer's top line includes
  other income, total revenue is that line (one saved filing's row reads "Total Revenues and Other Income"). The
  legacy desk reads revenue as before.
- **What we will not delegate again.** We will not delegate final interpretation of filing line items, XBRL tags, units, periods, or financial ratios. A human will reconcile material claims to the original filing and independently check the arithmetic.

## 2026-12-06 — NVIDIA audit marks reconciled for Checkpoint 4

The draft's headline counted nine unsupported entries, but its table put the PP&E label on operating income, net income and diluted EPS. Rechecking the saved 10-K at lines 887, 894 and 897 reproduced all three growth rates. Line 1024 combines purchases of property and equipment with intangible assets. The [reconciled audit](../audits.md#2-week-5-live-report-nvidia-nvda) now marks the two spending amounts, their growth, five free-cash-flow measures and the recommendation that uses annual free cash flow. The totals remain nine unsupported and zero missing.

## 2026-12-07: release layouts that an audit branch read and `main` did not

- **What the AI got wrong.** Three fixes to the release reader were written and tested on a local audit branch
  between 2026-11-30 and 2026-12-02 and never reached `main`. The coding agent (Claude Code) then proved later
  changes on lists of companies it had picked by hand, and every company on those lists had a layout `main`
  already read, so the gap did not show.
- **How it was caught.** On 2026-12-06 the data steps of `main` were run, with no model and no price, on 76
  companies that had reported recently. Nine had the quarter's three claims left out ("the release reader found
  no table row"), and seven printed the quarter's revenue as "USD as shown". The audit branch's code, run on the
  same saved SEC answers, read five of the nine and every unit.
- **What changed.** The reader's part of `equity_research_desk.py` was merged with the audit branch's (its
  commits c6f0f93, e4f398a, cb83018 and cbca680), keeping the layouts `main` had added since. It now reads: change
  columns by their place in the header; a span named in the title above a table or without "Ended"; a cell that
  names its span and its date; an indented label; "assuming dilution"; a revenue section's "Total" row when the
  table names no total of revenues; and the unit in the forms filers print it. The audit branch's other changes
  (claims 7 and 8, the revenue tags, the filings line) were not taken. The code names no company.
- **How we checked.** 39 tests on made-up tables (`tests/test_release_layouts.py`, `tests/test_revenue_total_row.py`,
  `tests/test_statement_unit.py`); one expectation in `tests/test_quarter_layouts.py` changed, because a row
  labelled "Total sales" is now read from the table itself. `python check_all.py`: 1245 tests, no failure, five
  symlink tests skipped (Windows 11, 2026-12-07). The same 76 companies were read again from the same saved SEC
  answers: 60 unchanged in every claim, 16 changed. Claims 9 to 11 are now stated for 72 (67 before), for five
  more companies, each from a row of its release (43,398; 3,638; 1,994; 2,283.2; 6,594,879). Ten print the unit
  the release states in place of "USD as shown", with the figure unchanged. One stated value changed: a release
  whose revenue section lists net sales, finance income and other income now gives the section's total (12,115
  and 12,394) where it gave net sales (10,514 and 10,579). No claim 1 to 8 changed. An independent recomputation
  of the claims matched 814 (797 before) and differed in 12 (15): three on a segment revenue tag, three on a
  rounded summary table, two on the section total above, four on a unit label or a cited line. Eight saved runs
  replayed with the network blocked, with their final reports unchanged.
- **Not done.** No whole run with models was made from this code. Four of the 76 releases are still not read.
  For two companies the line cited beside the quarter's EPS is a nearby line that holds the same figure, not the
  statement's own row.
- **What we will not delegate again.** We will not treat an automated error count or model judgment as a verified finding. A human will inspect the cited source, reproduce material calculations, and approve classifications.

## 2026-12-07: the Strategy Manager was shown three files and required to read six

- **What the AI got wrong.** The desk's code gave the Strategy Manager two lists. `role_files` named the three
  drafts. The required-read check wanted six files: each author's checked `output.json` and its `draft.md`. The
  six were named only in a manifest at the end of the context, after the whole earnings release.
  When a role skipped the three outputs on 2026-11-21, the fix added one correction and left the two lists as
  they were. The seeded tests could not show the fault: their scripted model was given the list the check
  enforces, not the list the packet shows.
- **How it was caught.** On 2026-12-07 a teammate ran the README setup on an OpenAI key on a practice company
  and reported the result. The record of that run is on the teammate's computer and was not read for this
  change. As reported: the preflight passed, the seven data steps finished and the three analysts wrote their
  drafts; the Strategy Manager read each draft twice and no `output.json`; and the run stopped before
  `final_report.md`. One saved practice run of 2026-11-23 on an Anthropic model
  (`runs/practice/DELL_2026-11-23_11-30-56.311187`, node `Strategy_Manager_2`; practice runs are not in the
  repository) has the same first omission and recovered on the correction.
- **What changed.** One function, `author_files` in `desk_role_contracts.py`, pairs each author's `output.json`
  and `draft.md`. The role call builds the required list from it, and the Manager is shown the same pairs as
  `assigned_role_files`, with a sentence that says to read both files of every role. `role_files` keeps its
  saved shape, because a saved manager output is checked against it. For every role with assigned files, the
  task now gives the count and the exact names. The correction for unread files names the reads already
  recorded, says they may be read again, leads the packet and joins the role's goal. The check is as strict as it was: every assigned file,
  one correction, then the run stops. No role instruction file changed.
- **How we checked.** Eleven tests on made-up files (`tests/test_manager_read_list.py`): the list shown equals the
  list enforced for the Investment Advisor, the Strategy Manager and the Verifier; a reader of the list shown is
  accepted; a reader of each draft twice still stops the run. The seeded role chain on the real CrewAI loop now
  compares the Manager's saved input with the files the check enforced.
- **Not done.** No run with a model was made from this code, on any provider. That a model on an OpenAI key now
  reads all six files is not shown until such a run writes `final_report.md`. The Investment Advisor's
  `analyst_outputs` still names two of its four files beside the full list in its task.
- **What we will not delegate again.** We will not delegate final acceptance of user-facing claims, visual accuracy, or release readiness without a human comparing the interface with the specification and saved evidence.

## 2026-12-09 — What the Walmart and PG OpenAI runs tested

- On November 21 the full Walmart run `WMT_2026-11-21_14-18-33.908072` saved a verified team report. Its run record marks the worksheet FAIL and records the rejected `max_tokens` parameter. The separate local run `WMT_worksheet_check_2026-11-21_14-25-19.011088` exercised the worksheet alone. Its 10-K, 10-Q, earnings release and calculated facts were byte-identical to the first run's copies. It saved a model judgment and view. Both hook records (worksheet model input and worksheet output) say PASS. This supports the scope of [Elliot's original account](https://github.com/gkotsivi-ui/fin67110-desk/commit/bfaee4f328c85ec2cccf132d1d07516bca690d83).
- The [December 6 shared fix](https://github.com/gkotsivi-ui/fin67110-desk/commit/17eb8c29c40a533be09284e4877015de407ba948) corrected the reply-limit setting on the team branch. The December 6 entry describes testing on the fix author's computer that day.
- On December 7 Elliot ran PG from a fresh clone of [`6416de5`](https://github.com/gkotsivi-ui/fin67110-desk/commit/6416de5485f51fad083e88f9abfa8a2be2c24e00), which includes that fix. His local run record identifies `openai/gpt-4.1`, all six stages PASS, and overall status `complete`. The saved report has SHA-256 `70e6078ea6257948ac478d94c0097c82036e7c3bcab8352c939d3c1b43817525`. The [ready-check entry](https://github.com/gkotsivi-ui/fin67110-desk/blob/e27d56354fb3b42638803d178e05efb140d74461/audits.md?plain=1#L2) records the command and setup assistance. The practice artifacts are local. This run establishes end-to-end completion on the named revision.

This is a learning exercise, not financial advice.

AI assistance: Claude Code and OpenAI Codex. I verified the sources myself; the judgments are mine.

Any remaining errors are my own.
