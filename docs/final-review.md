# Final pre-submission review, 2026-12-10

A review of this repository against the course site
(https://cinderzhang.github.io/FIN67110-Fall2026/), made on `origin/main` at `f90f532` (2026-12-10 16:35 ET), the
evening before the project upload. Pages read: `grading.html`, `project.html`, `schedule.html`, `process.html`,
`reference/audit-checklist.html`, `reference/data.html`, `week-05/index.html`, `week-08/index.html` and
`week-08/lab-13-present.html`. The two Week 8 pages are stubs: they say they are published when Week 8 is rebuilt.
The site is quoted in short phrases; the rest is paraphrase.

An AI made this review. It grades evidence in the repository only. The project tier is a ranking against
other teams ("the top third of projects that pass the fail rule"), so no review of one repository can place it.

## 1. Rubric table

Course weights (`grading.html`): four checkpoints at 17.5% each, scored 100 or 0; the project tier 20%; the peer
evaluation 10%. Project tiers: Top 95, Standard 85, Submitted 70, Fail 0.

| Requirement | Site source | Evidence in the repository | Status | Gap |
|---|---|---|---|---|
| Fail rule: at least one live report, and a product manual | project.html, grading.html | `runs/live/` (4 runs); `manual.md` | Meets | — |
| Ready check: a teammate who did not write the README runs the desk from it, on a fresh clone | project.html ("Ready check"), process.html | `audits.md:2`: 2026-12-10, `desk.py PG`, fresh clone of `bb21a33` (a real commit on `main`), "Help needed: no". Rehearsal 2026-12-07 at `audits.md:4` | Meets top tier | The run's folder is on the member's laptop; the line is the evidence |
| Gate "Ran live": a report inside its 24-hour window in at least three of Weeks 4 to 7 | project.html | `docs/live-record.md`, `manual.md:37-42`: 4 of 4. Commit times checked again in git today: `88015f7` 2026-11-13 13:17 ET, `f55b170` 2026-11-18 08:52 ET, `ec23d8c` 2026-11-25 08:11 ET, `d0f9171` 2026-12-03 08:19 ET | Meets top tier | Accepted times come from each run's saved `filing_time.json` and the 2026-12-03 check; not fetched from EDGAR again today |
| Part 1, desk: one command, any U.S. EDGAR filer, from its ticker | project.html | `desk.py`; `README.md:15` quick start | Meets | — |
| Part 1, desk: a UI, so a person reads the report "without a terminal" | project.html | `page.py`, `start_page.bat`, `start_page.command`; `manual.md:9` | Meets | Not run in this review |
| Part 1, README enough for a teammate from a fresh clone | project.html | `README.md:15-245`; the ready check above | Meets | — |
| Part 2, live record committed in the repository | project.html | `runs/live/README.md`; four run folders | Meets | — |
| Part 3, two audits, error and missing counts at the top of each, ready-check line at the top of the file | project.html, audit-checklist.html | `audits.md:2` ready check; Cisco "Errors: 0. Missing: 0."; NVIDIA "Errors: 9 (0 wrong, 9 unsupported). Missing: 0." | Meets | See "Audits hold" |
| Ordering question 1, "Audits hold": the reader checks the first table against the filings; "Two or more wrong marks in one table fail this question" | project.html | The first table is Cisco's. This review read the ten cited 10-K lines (L1052, L1064, L1076, L1089, L1096, L1099, L1147, L1155, L1826, L1827) and release lines L94 and L117 in the saved filings. Each prints the figure in the table, and the four computed ratios reproduce | Likely meets | The NVIDIA table's nine "Unsupported" marks rest on one definition reading (combined PP&E and intangibles). A reader who reads that line differently would dispute them as a group |
| Ordering question 2, "The desk is general": the instructor's pick, run live through the UI; one core claim carries a filing line | project.html | `core_claim_lines.py` prints the filing's own line beside each core claim (since 2026-12-06) | Could not verify | Decided in the presentation (Session 13 or 14), which left no record here |
| Ordering question 3, "Honest reading": the manual says what the record supports, "including nothing, and no more" | project.html | `manual.md:77` (0 of 0 eligible comparisons, hit rate undefined); `:81` (what four weeks show); `:79` (says it used Compustat rather than CRSP, and why) | Meets, after one fix | Before this review the README said no OpenAI run had been made end to end. The decision log's 2026-12-09 entry records one, so the README now says so |
| Ordering question 4, "Each member can explain it" | project.html | — | Could not verify | Presentation answers |
| Part 4, manual: question and client | project.html | `manual.md:3-5` | Meets | — |
| Part 4, manual: how the desk works, one diagram, which join and where | project.html | `manual.md:11-33`; `docs/desk-diagram.png` (hand-drawn, people-only) | Meets | — |
| Part 4, manual: live-record table | project.html | `manual.md:37-44` | Meets | — |
| Part 4, manual: audits, both counts for both reports | project.html | `manual.md:48-55` | Meets | — |
| Part 4, manual: client results, hit-rate table, the base rate under it, what happened afterward, what four weeks can and cannot show | project.html, week-05 | `manual.md:57-81` | Meets | The base rate reads Compustat for all eight releases, because the member's CRSP file held no day of 2026. The manual says so. The course names CRSP |
| Part 4, manual: the three-column join table (parts alone, joined report, filing; eleven claims, the view, the deciding number) | week-05 | `manual.md:92-112` | Meets | — |
| Part 4, manual: decision log | project.html | `manual.md:83-90`; `docs/decision-log.md` | Meets | — |
| Part 4, manual: roles, one paragraph per member | project.html | `manual.md:114-118`, three paragraphs | Meets | One typo in a member's paragraph (people-only, see section 4) |
| Part 5, presentation (11 minutes, then one question per member) | project.html | — | Could not verify | — |
| Upload: one Markdown file to Brightspace "Project", with permalinks to parts 1 to 4 and the session number | project.html | Not in the repository (it goes to Brightspace) | Missing until uploaded | Due Fri 2026-12-11, 11:59 PM ET |
| Peer evaluation: 100 points split among teammates, not self, comment on each, largest and smallest differ by at least 10 | grading.html | Not in the repository (Brightspace, alone) | People-only | Due **today**, Thu 2026-12-10, 11:59 PM ET |
| Footer: the last lines of anything public are the course's three lines, naming the tools used | grading.html ("AI use") | Present on `README.md`, `manual.md`, `audits.md`, `AGENTS.md`, `docs/*.md`, the live error reports and final reports | Partial | Missing on people-only files (section 4) and on some saved run files that must not be edited (`report.md`, `verified_report.md`, worksheets and `inputs/` copies in the WDAY and CRM folders; `audit.md` templates in CSCO and NVDA) |
| Checkpoints 1 to 4 | grading.html | `docs/checkpoint-3.md`; Checkpoint 4 commits `881c10c`, `cb98b5d` | Could not verify | Their scores sit in Brightspace |
| AGENTS: the eleven core claims computed in code on the checklist's definitions | audit-checklist.html, AGENTS.md | `equity_research_desk.py:1270-1300` (step 5); tests on made-up data in `tests/test_group_formulas.py` | Meets, after one fix | Claim 8 fell back to productive-asset tags that can hold intangibles. Fixed; see section 6 |
| AGENTS: omitted claims say why | AGENTS.md | Notes saved beside a metric print through `desk_role_contracts.py:293`; debt to equity and operating margin print their reasons in step 5 | Meets | — |
| AGENTS: live-record error reports, human report and AI prompt, "Confirmed errors" / "Unconfirmed errors" | AGENTS.md | All four folders have both files with both groups. Cisco's first report (`Error Documentation Cisco Systems, 1.md`) predates the groups and has no prompt; its revision 2 has both | Meets | — |
| AGENTS: nothing in the code names a company | AGENTS.md | Search of the tracked `.py` files outside the tests: company names and tickers appear only in comments that date a finding | Meets | — |
| AGENTS: check_all passes | AGENTS.md | `python check_all.py` in `.venv-desk`, 2026-12-10, before the fix: 1506 tests in 4 folders, 5 skipped, every check passed. After the fix: see the README's Tests section | Meets | — |

## 2. Projected tier per section

| Section | Projection | The site's boundary |
|---|---|---|
| Fail rule | Passes | Fail is "no live report at all ... or ... no product manual" |
| Ready check (Standard versus Submitted) | Passes: the 2026-12-10 line says no help was needed | Submitted is a desk that "did not run from its README alone" |
| Gate for Top | Passes, 4 of 4 weeks | "A report inside its 24-hour window in at least three of Weeks 4 to 7" |
| Ordering question 1, Audits hold | Likely meets | "One wrong mark is a slip. Two or more wrong marks in one table fail this question." |
| Ordering question 2, The desk is general | Unknown | Decided in the presentation run |
| Ordering question 3, Honest reading | Likely meets | The manual says what the record supports, "including nothing, and no more" |
| Ordering question 4, Each member can explain it | Unknown | Decided in the presentation |
| Project tier | At least Standard (85). Top (95) is possible: the gate passes and the evidence for two of the four questions is strong. It cannot be projected further | Top is "the top third of projects that pass the fail rule, rounded up", and ties at the cutoff go in |

## 3. Ranked fix list (points at risk ÷ effort)

1. **Peer evaluation, today by 11:59 PM ET** (10% of the course; an even or close-to-even split costs the giver
   50 of their own peer points). Each member, a few minutes. People-only.
2. **Project upload, Fri 2026-12-11 by 11:59 PM ET.** Without it the project is not submitted. One Markdown file
   with permalinks to the final commit and the session number. People-only to upload; the AI can write the file
   once the final commit is known.
3. **Merge this review's branch** (one yes): the claim 8 rule, the README's OpenAI and test-count lines, and this
   file.
4. **audits.md footer.** It names Claude Code only; its rehearsal line says Codex helped troubleshoot that run.
   Only the team knows which tools touched the audits. One line.
5. **Footers on the people-only files** (section 4). Low risk; a few minutes for the member who owns them.

## 4. People-only

| Item | File | What the rubric expects |
|---|---|---|
| Peer evaluation | Brightspace → Peer evaluation | 100 points among teammates, not self, a comment on each, largest and smallest at least 10 apart. Due today |
| Project upload | Brightspace → Project | One Markdown file: permalinks to the desk (README), the live record, `audits.md`, `manual.md`, and the session number from the posted order |
| Footer on the role personas | `roles/*.md` (4), `pipeline_roles/*.md` (5) | The course's three lines at the end of anything public. Only a member may edit these files (AGENTS rule 5). Note that the run folders copy them into `inputs/`, so a footer would also reach a model's prompt |
| Footer on the worksheet's persona and method | `persona-why-cheap.md`, `spinoff-rules.md` | The same three lines, with the same caution |
| Tools named in the audits footer | `audits.md`, last three lines | "AI assistance: [the tools you used]" |
| A typo in a roles paragraph | `manual.md:117` ("worksheet,and  the") | One paragraph per member, in the member's own words |
| Presentation answers | — | Each member "explains how the desk would handle a specific case or scenario, and why" |

## 5. Could not verify

- **Checkpoint scores and the presentation.** They are recorded in Brightspace and in the room, not here.
- **EDGAR Accepted times.** Not fetched again today. The record relies on each run's saved `filing_time.json`
  and on the 2026-12-03 `live_record.py` check. The commit times were checked in git.
- **The ready-check run itself.** Its folder is on the member's laptop. The line in `audits.md` is the evidence.
- **The OpenAI runs (Walmart, PG).** Their folders are local to the member who ran them. The decision log's
  2026-12-09 entry is the evidence.
- **The base-rate median in the manual.** By AGENTS rule 2, no WRDS value was read or checked in this session.
  The decision log says a member computed it and checked one row by hand.
- **The UI.** `page.py` was not started. Its tests ran inside check_all.
- **The NVIDIA audit's lines.** Only the Cisco table was checked line by line against the saved filings.
- **The project's rank** against the other teams.

## 6. What this review changed

- `equity_research_desk.py` step 5: free cash flow is computed only from
  `PaymentsToAcquirePropertyPlantAndEquipment`. Under a productive-asset tag the claim is left out, with a saved
  note. The test came first (`tests/test_group_formulas.py`). See `docs/decision-log.md`, 2026-12-10.
- `README.md`: the OpenAI line now cites the 2026-12-09 decision-log entry, and the Tests section gives the count
  of today's run.
- No live record, audit, role file, persona, diagram or roles paragraph was edited. No live run was rerun.

Also outside the repository's history: the main checkout's local `main` branch is behind `origin/main`, and
its untracked `base_rate.py` and `tests/test_base_rate.py` are an older draft of the files that
`origin/main` already holds. They are not needed for grading and should stay out of the submission.

This is a learning exercise, not financial advice.

AI assistance: Claude Code. I verified the sources myself; the judgments are mine.

Any remaining errors are my own.
