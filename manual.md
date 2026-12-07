# Product manual: LLK Analytics's research desk

## The question and the client

Can the desk read a U.S. company's filings accurately enough to help an absolute-return investor decide whether to buy, hold or sell? The analyst team gives a recommendation and names the number that carries the most weight. The client's worksheet asks a second question: does the quoted price leave room below a conservative estimate of value per share? It uses three years of owner cash flow. Without the inputs for a low valuation or a usable price, it returns “not computed.” Salesforce shows why both answers belong in the manual: the analysts had grounds for a Hold, but the worksheet could not establish a price at which the investor should buy.

## Run the desk

Follow the [README quick start](https://github.com/gkotsivi-ui/fin67110-desk/blob/ccab00183b526448ebc8b1ec4c3e947c9606e5b9/README.md#run-the-desk-the-quick-start) to set up Python 3.13, the group environment and the SEC and model settings. With that environment active, run `python check_pipeline.py --online` before a live run. Use `python desk.py CRM` for a practice report or `python desk.py CRM --live` for a live record. To use the page, open `start_page.bat` on Windows or `start_page.command` on a Mac, enter a ticker and select **Run**. Open **Download report** after completion. The README records about 6–14 minutes for 15 completed Claude runs. Each run folder keeps its filings, the checks and the final report.

## How the desk works

[![The team's hand-drawn diagram of the command, agent team, skills, verifier, hook and files passed between parts](https://github.com/gkotsivi-ui/fin67110-desk/blob/ccab00183b526448ebc8b1ec4c3e947c9606e5b9/docs/desk-diagram.png?raw=true)](https://github.com/gkotsivi-ui/fin67110-desk/blob/ccab00183b526448ebc8b1ec4c3e947c9606e5b9/docs/desk-diagram.png)

| Part | Reads | Saves in the run folder |
|---|---|---|
| The one command, `desk.py` | the ticker | `desk_run.json`, `artifacts.json` |
| Inputs | the hand-written persona, rules, factor list and role prompts | `inputs/` |
| The seeker, only when asked | SEC EDGAR's indexes and filings | `registry.json`, `screen.json`, `screen.md` |
| The pick | the ticker, or the screen | `pick.json`, `spinoff_status.json` |
| The agent team: seven data steps | SEC EDGAR, the closes reader | the filings' text, `facts.json`, `calculated_facts.json`, `market_price.json` |
| The agent team: Research Analyst, Financial Analyst, Investment Advisor | those files, through a file tool | `nodes/<role>_N/`: each role's claims and draft |
| The agent team: Strategy Manager | the roles' saved drafts | `team_report.json`, `report.md` |
| The Verifier | the report and the cited filing lines | `nodes/Verifier_N/`, `verified_report.md` |
| The worksheet (the client's skill) | the team's saved facts, the price, the rules and the persona | the worksheet, `view.json` |
| The final report | the verified report and the worksheet | `final_report.md` |
| The hook, after every part | that part's saved files | `hook/` |

The parts communicate through files. For a ticker such as CRM, the pick records whether the company appears in the seeker's registry. The analysts use a read-only file tool to quote filing evidence and calculations. The Manager assembles their work, the Verifier checks the cited claims, and the worksheet reads the saved inputs for the client's valuation. Code appends the worksheet to the verified report. The hook checks each part before the next one starts. A stored run can be replayed without another SEC request. [Pipeline and file contracts](https://github.com/gkotsivi-ui/fin67110-desk/blob/ccab00183b526448ebc8b1ec4c3e947c9606e5b9/docs/group-pipeline.md)

The analyst roles also have distinct questions. Research scores demand durability, competitive position and growth execution. Finance evaluates cash generation, profitability, funding and valuation. The Advisor weighs the two assessments, names one deciding number and states what would change the rating. Each analyst supplies an `Insight:` tied to evidence. For example, Salesforce's release says premium license mix grew nearly 30% from the prior quarter but still represented only about 6% of Sales and Service Cloud licenses. That supports an upgrade opportunity while showing how little of the installed base had moved to those tiers. [Role instructions](https://github.com/gkotsivi-ui/fin67110-desk/blob/ccab00183b526448ebc8b1ec4c3e947c9606e5b9/pipeline_roles/research_analyst.md) · [Salesforce release, line 39](https://github.com/gkotsivi-ui/fin67110-desk/blob/ccab00183b526448ebc8b1ec4c3e947c9606e5b9/runs/live/CRM_2026-12-03_08-07-23.550263/earnings_release_Ex99-1.txt#L39)

## The live record

| Week | Ticker | Release the report read | Accepted (ET) | Window closes (ET) | Commit | Commit time (ET) | After the release | Inside the window |
|---|---|---|---|---|---|---|---|---|
| Week 4 | CSCO | 8-K 0000858877-26-000170, Exhibit 99.1 [exhibit991pressrelease-q1f.htm](https://www.sec.gov/Archives/edgar/data/858877/000085887726000170/exhibit991pressrelease-q1f.htm) | 2026-11-12 16:06:24 | 2026-11-13 16:06:24 | [88015f7](https://github.com/gkotsivi-ui/fin67110-desk/commit/88015f7) | 2026-11-13 13:17:26 | 21.2 hours | yes |
| Week 5 | NVDA | 8-K 0001045810-26-000088, Exhibit 99.1 [q3fy27pr.htm](https://www.sec.gov/Archives/edgar/data/1045810/000104581026000088/q3fy27pr.htm) | 2026-11-17 16:20:51 | 2026-11-18 16:20:51 | [f55b170](https://github.com/gkotsivi-ui/fin67110-desk/commit/f55b170) | 2026-11-18 08:52:43 | 16.5 hours | yes |
| Week 6 | WDAY | 8-K 0001327811-26-000057, Exhibit 99.1 [wday-10312026x991.htm](https://www.sec.gov/Archives/edgar/data/1327811/000132781126000057/wday-10312026x991.htm) | 2026-11-24 16:01:55 | 2026-11-25 16:01:55 | [ec23d8c](https://github.com/gkotsivi-ui/fin67110-desk/commit/ec23d8c) | 2026-11-25 08:11:10 | 16.2 hours | yes |
| Week 7 | CRM | 8-K 0001108524-26-000258, Exhibit 99.1 [crm-q3fy27xexhibit991.htm](https://www.sec.gov/Archives/edgar/data/1108524/000110852426000258/crm-q3fy27xexhibit991.htm) | 2026-12-02 16:06:37 | 2026-12-03 16:06:37 | [d0f9171](https://github.com/gkotsivi-ui/fin67110-desk/commit/d0f9171) | 2026-12-03 08:19:43 | 16.2 hours | yes |

All four reports reached the repository within 24 hours. The December 3 offline table uses the acceptance times saved on the reports' first lines and the commits that first added the reports. The release links above let a reader check the source for each row. [Live-record method](https://github.com/gkotsivi-ui/fin67110-desk/blob/ccab00183b526448ebc8b1ec4c3e947c9606e5b9/docs/live-record.md)

## The audits

| Live report | Recorded errors (wrong + unsupported) | Missing | Audited by |
|---|---:|---:|---|
| [Week 4, Cisco](audits.md#1-week-4-live-report-cisco-systems-csco) | 0 | 0 | Elliot Lee |
| [Week 5, NVIDIA](audits.md#2-week-5-live-report-nvidia-nvda) | 9 (0 wrong, 9 unsupported) | 0 | Elliot Lee |

Cisco and NVIDIA were the two live reports on file when we chose the audits on November 19. They also show why the filing label matters. Cisco's cash flow statement gives a separate amount for property and equipment. NVIDIA combines those purchases with intangible assets. The subtraction in the NVIDIA report reproduces, but the combined line cannot establish free cash flow under the course's PP&E-only definition. [Cisco cash flow statement](https://github.com/gkotsivi-ui/fin67110-desk/blob/ccab00183b526448ebc8b1ec4c3e947c9606e5b9/runs/live/CSCO_20261113_093231/10K_2026-09-02_csco-20260725.txt#L1155) · [NVIDIA cash flow statement](https://github.com/gkotsivi-ui/fin67110-desk/blob/ccab00183b526448ebc8b1ec4c3e947c9606e5b9/runs/live/NVDA_20261118_084439/10K_2026-02-25_nvda-20260125.txt#L1024)

NVIDIA’s nine unsupported entries trace to one definition: three claims about PP&E purchases, five annual free-cash-flow measures and the funding argument in the Buy recommendation. Revenue, earnings and the P/E use other inputs. The table counts each distinct claim once. [NVIDIA audit](audits.md#2-week-5-live-report-nvidia-nvda)

## What the desk told the client

| Week | Report | Analyst recommendation and deciding evidence | Worksheet view |
|---|---|---|---|
| 4 | [Cisco](https://github.com/gkotsivi-ui/fin67110-desk/blob/ccab00183b526448ebc8b1ec4c3e947c9606e5b9/runs/live/CSCO_20261113_093231/report.md) | **Hold.** Annual free cash flow fell 3.92% while net income rose 30.32%. | The base desk had no worksheet. |
| 5 | [NVIDIA](https://github.com/gkotsivi-ui/fin67110-desk/blob/ccab00183b526448ebc8b1ec4c3e947c9606e5b9/runs/live/NVDA_20261118_084439/report.md) | **Buy.** P/E was 31.7 on fiscal 2026 GAAP diluted EPS. The audit qualifies the annual free cash flow used in the funding argument. | The base desk had no worksheet. |
| 6 | [Workday](https://github.com/gkotsivi-ui/fin67110-desk/blob/ccab00183b526448ebc8b1ec4c3e947c9606e5b9/runs/live/WDAY_2026-11-25_07-43-45.358652/final_report.md) | **Hold.** A P/E of 69.201 on annual GAAP diluted EPS left little room for slower growth. Near-term subscription backlog grew 12.3%, while total backlog grew 6.1%. | Not computed. The saved run lacked an eligible share count for per-share value. |
| 7 | [Salesforce](https://github.com/gkotsivi-ui/fin67110-desk/blob/ccab00183b526448ebc8b1ec4c3e947c9606e5b9/runs/live/CRM_2026-12-03_08-07-23.550263/final_report.md) | **Hold.** Quarterly operating cash flow fell 29% year over year. The Advisor would reconsider a Buy if the next quarter showed year-over-year operating cash flow growth. | Not computed. The worksheet could not establish three years of owner cash flow or a low value per share. |

Salesforce reported 1.6 billion dollars in operating cash flow for the quarter, down 29% from a year earlier. For fiscal 2026, the desk calculated 14.402 billion dollars in free cash flow. The annual figure supported holding the stock. The quarterly decline was the Advisor's reason for holding off on further purchases. [Quarterly release](https://github.com/gkotsivi-ui/fin67110-desk/blob/ccab00183b526448ebc8b1ec4c3e947c9606e5b9/runs/live/CRM_2026-12-03_08-07-23.550263/earnings_release_Ex99-1.txt#L28) · [Annual calculation and recommendation](https://github.com/gkotsivi-ui/fin67110-desk/blob/ccab00183b526448ebc8b1ec4c3e947c9606e5b9/runs/live/CRM_2026-12-03_08-07-23.550263/final_report.md#L373)

### How the views scored

| Run | Ticker | Filing time | View time | Direction | Reaction | Agreement | Timing |
|---|---|---|---|---|---|---|---|
| CRM_2026-12-03_08-07-23.550263 | CRM | 2026-12-02T16:06:37-05:00 | 2026-12-03T08:18:24.566751-05:00 | not computed | not available | — |  |
| CSCO_20261113_093231 | CSCO | 2026-11-12T16:06:24-05:00 | not computed | not computed | not available | — |  |
| NVDA_20261118_084439 | NVDA | 2026-11-17T16:20:51-05:00 | not computed | not computed | not available | — |  |
| WDAY_2026-11-25_07-43-45.358652 | WDAY | 2026-11-24T16:01:55-05:00 | 2026-11-25T07:54:14.403457-05:00 | not computed | not available | — |  |

**Agreements: 0 of 0 eligible comparisons.** A dash means the run could not be scored. Timing shows “after” only when the saved view came after the first market close following filing acceptance. Cisco and NVIDIA had no worksheet timestamp. Workday and Salesforce had timestamps before that close, but neither worksheet produced a direction. All four Timing cells are therefore blank. The December 3 offline run of `python hit_rate.py runs/live --offline` found no saved reactions. With zero eligible comparisons, the hit-rate percentage is undefined.

**WRDS base rate.** The assigned benchmark is the median absolute price reaction across the eight Costco releases preceding the reference release, measured from the last close before acceptance to the first close after it. This first draft reports the benchmark method only. A team member must calculate the median in the licensed WRDS environment and check one release by hand before reporting it. Even with that benchmark, these four runs supply no directional observations to score against it. [Course benchmark method](https://cinderzhang.github.io/FIN67110-Fall2026/week-05/index.html)

**What happened afterward.** The saved table has no market reaction for any of the four rows. It cannot establish whether the calls made money or whether the desk beat a benchmark. What the four weeks do establish is operational: the team delivered four reports on time, produced two worksheet records, and obtained a usable price-versus-value decision from neither.

## The decision log

The team owns the error-review application. It writes a human report and an AI prompt from the same findings and keeps both with the original run. Two cases changed how we read its results:

- **Workday.** The hook refused the first worksheet. The run kept the refusal, then resumed and completed. The error review initially treated valid role-attempt lists as malformed files. Comparing the files with their expected format exposed the reviewer's mistake. [Workday review, revision 2](https://github.com/gkotsivi-ui/fin67110-desk/blob/ccab00183b526448ebc8b1ec4c3e947c9606e5b9/runs/live/WDAY_2026-11-25_07-43-45.358652/Error%20Documentation%20Workday%2C%20Inc.%2C%203%20-%20revision%202.md)
- **Salesforce.** Four roles had drafts rejected during validation. The accepted Financial Analyst output records four omitted claim IDs. The review also raises five unconfirmed issues. One is the claim that the P/E reflects the later buyback: the denominator is EPS for the year ended January 31, 2026, while the accelerated repurchase began in March. Another is the worksheet's statement about needing a future filing when the saved 10-K already contains the relevant annual cash flow rows. The effect on the Hold rating is unknown. [Salesforce error documentation](https://github.com/gkotsivi-ui/fin67110-desk/blob/ccab00183b526448ebc8b1ec4c3e947c9606e5b9/runs/live/CRM_2026-12-03_08-07-23.550263/Error%20Documentation%20Salesforce%2C%20Inc.%2C%204.md)

**What we would keep in human hands.** We would ask a reader to check the definition, period and unit of the number carrying the recommendation, and then read the sentence that uses it. That would have caught NVIDIA's combined spending line and raised the timing question about Salesforce's P/E. Code can reproduce the division exactly while the explanation still assigns it to the wrong event. [Full decision log](https://github.com/gkotsivi-ui/fin67110-desk/blob/ccab00183b526448ebc8b1ec4c3e947c9606e5b9/docs/decision-log.md)

### What the join changed for Salesforce

The first column uses the verified analyst report and worksheet saved separately in the Salesforce run. The second uses the final report after assembly. These artifacts show what changed at that join. An independently rerun Week 4 workflow on a partner-picked ticker is a different comparison and is unverified here. Annual dollar amounts below are in millions, except EPS. The quarter ended October 31, 2026. [Verified report](https://github.com/gkotsivi-ui/fin67110-desk/blob/ccab00183b526448ebc8b1ec4c3e947c9606e5b9/runs/live/CRM_2026-12-03_08-07-23.550263/verified_report.md#L255) · [Worksheet](https://github.com/gkotsivi-ui/fin67110-desk/blob/ccab00183b526448ebc8b1ec4c3e947c9606e5b9/runs/live/CRM_2026-12-03_08-07-23.550263/Spinoff%20worksheet%2C%20CRM%2C%202026-12-03%2C%2008-07-23.550263.md) · [Final report](https://github.com/gkotsivi-ui/fin67110-desk/blob/ccab00183b526448ebc8b1ec4c3e947c9606e5b9/runs/live/CRM_2026-12-03_08-07-23.550263/final_report.md#L255)

| Parts before assembly | Joined final report | Filing or evidence check |
|---|---|---|
| 1. FY2026 revenue: $41,525M | $41,525M | [10-K 2187–2189](https://github.com/gkotsivi-ui/fin67110-desk/blob/ccab00183b526448ebc8b1ec4c3e947c9606e5b9/runs/live/CRM_2026-12-03_08-07-23.550263/10-K.txt#L2187) |
| 2. Revenue growth: 9.58% | 9.58% | 41,525 / 37,895 − 1. [10-K 2187–2189](https://github.com/gkotsivi-ui/fin67110-desk/blob/ccab00183b526448ebc8b1ec4c3e947c9606e5b9/runs/live/CRM_2026-12-03_08-07-23.550263/10-K.txt#L2187) |
| 3. Operating income and margin: $8,331M and 20.06% | $8,331M and 20.06% | 8,331 / 41,525. [10-K 2230](https://github.com/gkotsivi-ui/fin67110-desk/blob/ccab00183b526448ebc8b1ec4c3e947c9606e5b9/runs/live/CRM_2026-12-03_08-07-23.550263/10-K.txt#L2230) and [10-K 2188](https://github.com/gkotsivi-ui/fin67110-desk/blob/ccab00183b526448ebc8b1ec4c3e947c9606e5b9/runs/live/CRM_2026-12-03_08-07-23.550263/10-K.txt#L2188) |
| 4. Net income: $7,457M | $7,457M | [10-K 2259–2261](https://github.com/gkotsivi-ui/fin67110-desk/blob/ccab00183b526448ebc8b1ec4c3e947c9606e5b9/runs/live/CRM_2026-12-03_08-07-23.550263/10-K.txt#L2259) |
| 5. GAAP diluted EPS: $7.80 | $7.80 | [10-K 2273–2275](https://github.com/gkotsivi-ui/fin67110-desk/blob/ccab00183b526448ebc8b1ec4c3e947c9606e5b9/runs/live/CRM_2026-12-03_08-07-23.550263/10-K.txt#L2273) |
| 6. Return on average equity: 12.40% | 12.40% | 7,457 / average of 59,142 and 61,173. [10-K 2156–2158](https://github.com/gkotsivi-ui/fin67110-desk/blob/ccab00183b526448ebc8b1ec4c3e947c9606e5b9/runs/live/CRM_2026-12-03_08-07-23.550263/10-K.txt#L2156) and [10-K 2261](https://github.com/gkotsivi-ui/fin67110-desk/blob/ccab00183b526448ebc8b1ec4c3e947c9606e5b9/runs/live/CRM_2026-12-03_08-07-23.550263/10-K.txt#L2261) |
| 7. Debt to equity: 0.244 | 0.244 | (10,439 + 4,000) / 59,142. [10-K 2094–2101](https://github.com/gkotsivi-ui/fin67110-desk/blob/ccab00183b526448ebc8b1ec4c3e947c9606e5b9/runs/live/CRM_2026-12-03_08-07-23.550263/10-K.txt#L2094) and [10-K 2157](https://github.com/gkotsivi-ui/fin67110-desk/blob/ccab00183b526448ebc8b1ec4c3e947c9606e5b9/runs/live/CRM_2026-12-03_08-07-23.550263/10-K.txt#L2157) |
| 8. Free cash flow: $14,402M | $14,402M | 14,996 − 594. [10-K 2756](https://github.com/gkotsivi-ui/fin67110-desk/blob/ccab00183b526448ebc8b1ec4c3e947c9606e5b9/runs/live/CRM_2026-12-03_08-07-23.550263/10-K.txt#L2756) and [10-K 2802–2805](https://github.com/gkotsivi-ui/fin67110-desk/blob/ccab00183b526448ebc8b1ec4c3e947c9606e5b9/runs/live/CRM_2026-12-03_08-07-23.550263/10-K.txt#L2802) |
| 9. Quarterly revenue: $11,630M | $11,630M | [Release 311–313](https://github.com/gkotsivi-ui/fin67110-desk/blob/ccab00183b526448ebc8b1ec4c3e947c9606e5b9/runs/live/CRM_2026-12-03_08-07-23.550263/earnings_release_Ex99-1.txt#L311) |
| 10. Quarterly revenue growth: 13.36% | 13.36% | 11,630 / 10,259 − 1. [Release 311–313](https://github.com/gkotsivi-ui/fin67110-desk/blob/ccab00183b526448ebc8b1ec4c3e947c9606e5b9/runs/live/CRM_2026-12-03_08-07-23.550263/earnings_release_Ex99-1.txt#L311) |
| 11. Quarterly GAAP diluted EPS: $2.47 | $2.47 | [Release 411–413](https://github.com/gkotsivi-ui/fin67110-desk/blob/ccab00183b526448ebc8b1ec4c3e947c9606e5b9/runs/live/CRM_2026-12-03_08-07-23.550263/earnings_release_Ex99-1.txt#L411) |
| Worksheet view: Not computed | Not computed | The worksheet recorded missing filing selectors for earnings, depreciation and amortization, and capex. [Saved worksheet result](https://github.com/gkotsivi-ui/fin67110-desk/blob/ccab00183b526448ebc8b1ec4c3e947c9606e5b9/runs/live/CRM_2026-12-03_08-07-23.550263/final_report.md#L431) |
| Number deciding the worksheet view: Not computed | Not computed | Without a low value per share there was no price-to-value comparison. [View and deciding number](https://github.com/gkotsivi-ui/fin67110-desk/blob/ccab00183b526448ebc8b1ec4c3e947c9606e5b9/runs/live/CRM_2026-12-03_08-07-23.550263/final_report.md#L423) |

All eleven core claims carried through assembly with the same values. The final report puts the worksheet's abstention beside the team's Hold. The 29% decline decides the analyst rating only.

## The roles

- gkotsivi-ui: I prepared first draft of the desk using Claude Code and ran the four live records within the 24-hour deadline, and built the hand-drawn diagram submitted in Checkpoint 3. I supported the refinement process by debugging and finalizing the desk specifically for Windows. 
- jcleeper65: Focused on debugging the first drafts of the desk and ensured that the desk would run on Mac. Further, I spent time revising by running the desk from the Readme during several trial runs to identify bugs and communicate the gaps that needed to be filled with my teammates.  
- lee4276: Test how our desk worked with OpenAI. I ran Walmart and the desk produced a verified report, but the worksheet stopped because OpenAI rejected the setting we used to limit the response length. I tested the worksheet again on the same Walmart filings after that setting changed. It produced a judgment and passed our checks. Hand audited Cisco and Nvidia reports.

This is a learning exercise, not financial advice.

AI assistance: Claude Code and OpenAI Codex.

I verified the sources myself; the judgments are mine. Any remaining errors are my own.
