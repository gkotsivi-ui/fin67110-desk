# Audits
Ready check (Rerun after edits) — 2026-12-11. Elliot Lee ran .venv-desk\Scripts\python desk.py PG from a fresh clone of dcfe65aa8829fad59a9b6a5fe18e159ffb96e4a6 on his laptop. The run stopped at the worksheet and was resumed twice using the README’s .venv-desk\Scripts\python desk.py --resume runs\practice\PG_2026-12-11_01-08-15.042378 command. The second resume completed the run and produced runs/practice/PG_2026-12-11_01-08-15.042378/final_report.md. Help received: No

Ready check — 2026-12-10. Elliot Lee ran `.venv-desk\Scripts\python desk.py PG` from a fresh clone of `bb21a3373a5cdcad45dd9636faa270cdcdb1f3ae` on his laptop and opened `runs/practice/PG_2026-12-10_08-52-01.790425/final_report.md`. Help needed: no

Ready check (Rehearsal) — 2026-12-07. Elliot Lee ran `.\.venv-desk\Scripts\python.exe desk.py PG` from a fresh clone of [`6416de5`](https://github.com/gkotsivi-ui/fin67110-desk/commit/6416de5485f51fad083e88f9abfa8a2be2c24e00) on his laptop and opened `runs/practice/PG_2026-12-07_21-02-19.175530/final_report.md`. Help received: Codex helped troubleshoot an earlier rehearsal. I entered the commands, identified a uv setup command, and verified this report as part of the rehearsal.

This file holds our two live-report audits. Each report is audited against the filings it names on its first line, as the course's
[report audit](https://cinderzhang.github.io/FIN67110-Fall2026/reference/audit-checklist.html) says. Marks:
Correct, Wrong, Unsupported, Missing, Not in filings. Errors are wrong plus unsupported.

The [initial tables](https://github.com/gkotsivi-ui/fin67110-desk/blob/0be1594ef266c46618692ddddb48b2f89e7aadb7/audits.md) identify the AI-assisted draft. The [Cisco revision](https://github.com/gkotsivi-ui/fin67110-desk/commit/9c1802a3e3cdf8ba42d54af15b495351b3b06dac) records the price-source check, and the [NVIDIA revision](https://github.com/gkotsivi-ui/fin67110-desk/commit/8d2b9aaeeaabdf05c6325558a114f1a26424dbc0) records the unsupported claims. The completed tables are below. The audit files inside the run folders are templates.

## 1. Week 4 live report: Cisco Systems (CSCO)

Errors: 0. Missing: 0.

Report: [`runs/live/CSCO_20261113_093231/report.md`](runs/live/CSCO_20261113_093231/report.md), committed
in `88015f7`. Filings: 10-K 0000858877-26-000132 (fiscal year ended 2026-07-25) and the 8-K
0000858877-26-000170, Exhibit 99.1 (quarter ended 2026-10-24). "10-K L" and "release L" are line numbers of
the saved text `10K_2026-09-02_csco-20260725.txt` and `8K_2026-11-12_exhibit991pressrelease-q1f.txt` in the
run folder. Amounts in $ millions, except per share.

| # | Claim | Report said | Filing says | Mark | Where |
|---|---|---|---|---|---|
| 1 | Total revenue, FY2026 | $63,325.0M | $63,325 | Correct | 10-K Consolidated Statements of Operations, "Total revenue", L1076 |
| 2 | Revenue growth | 11.77% | 63,325 / 56,654 − 1 = 11.77% | Correct | Computed, 10-K L1076 |
| 3 | Operating income and operating margin | $15,368.0M; 24.27% | $15,368; 15,368 / 63,325 = 24.27% | Correct | 10-K Statements of Operations, "OPERATING INCOME", L1089 |
| 4 | Net income attributable to Cisco | $13,267.0M | $13,267 | Correct | 10-K Statements of Operations, "NET INCOME", L1096; no noncontrolling interest |
| 5 | Diluted EPS, GAAP | $3.33 | $3.33 | Correct | 10-K Statements of Operations, "Net income per share:", "Diluted", L1099 |
| 6 | Return on average equity | 27.32% | 13,267 / ((50,285 + 46,843) / 2) = 27.32% | Correct | 10-K Consolidated Balance Sheets, "Total equity", L1064 |
| 7 | Debt to equity | 0.455 | (19,372 + 3,500) / 50,285 = 0.455 | Correct | 10-K Balance Sheets, "Long-term debt", L1052; Note 11 Borrowings, "Current portion of long-term debt", L1826 |
| 8 | Free cash flow | $12,767.0M | 14,177 − 1,410 = 12,767 | Correct | 10-K Consolidated Statements of Cash Flows, L1147 and "Acquisition of property and equipment", L1155 |
| 9 | Quarter revenue | 18,517 | 18,517 | Correct | Release, Consolidated Statements of Operations, "Total revenue", L94 |
| 10 | Quarter growth | 24.42% | 18,517 / 14,883 − 1 = 24.42% | Correct | Computed, release L94 |
| 11 | Quarter diluted EPS, GAAP | $1.14 | $1.14 | Correct | Release, "Net income per share:", "Diluted", L117 |
| - | Total revenue, FY2025 (report L55) | $56,654.0M | $56,654 | Correct | 10-K L1076 |
| - | Operating income, FY2025 (L58) | $11,760.0M | $11,760 | Correct | 10-K L1089 |
| - | Operating income growth (L60) | 30.68% | 15,368 / 11,760 − 1 = 30.68% | Correct | Computed, 10-K L1089 |
| - | Net income, FY2025 (L61) | $10,180.0M | $10,180 | Correct | 10-K L1096 |
| - | Net income growth (L63) | 30.32% | 13,267 / 10,180 − 1 = 30.32% | Correct | Computed, 10-K L1096 |
| - | Diluted EPS, FY2025 (L64) | $2.55 | $2.55 | Correct | 10-K L1099 |
| - | Diluted EPS growth (L66) | 30.59% | 3.33 / 2.55 − 1 = 30.59% | Correct | Computed, 10-K L1099 |
| - | Operating margin, FY2025 (L70) | 20.76% | 11,760 / 56,654 = 20.76% | Correct | Computed |
| - | Net margin, FY2026 and FY2025 (L71) | 20.95%; 17.97% | 20.95%; 17.97% | Correct | Computed, 10-K L1076 and L1096 |
| - | Stockholders' equity, both year-ends (L75) | \$50,285.0M; \$46,843.0M | \$50,285; \$46,843 | Correct | 10-K Balance Sheets, L1064 |
| - | Return on year-end equity (L78) | 26.38% | 13,267 / 50,285 = 26.38% | Correct | Computed; labelled the alternative measure |
| - | Long-term debt and its current portion, both years (L83 to L85) | \$19,372.0M, \$3,500.0M; \$22,861.0M, \$1,750.0M | the same | Correct | 10-K Note 11 Borrowings, L1826 and L1827 |
| - | Debt to equity, FY2025 (L86) | 0.525 | (22,861 + 1,750) / 46,843 = 0.525 | Correct | Computed |
| - | Cash from operations, both years (L90) | \$14,177.0M; \$14,193.0M | \$14,177; \$14,193 | Correct | 10-K Statements of Cash Flows, L1147 |
| - | Cash from operations growth (L92) | −0.11% | −0.11% | Correct | Computed |
| - | Additions to property and equipment, both years (L93) | \$1,410.0M; \$905.0M | (1,410); (905) | Correct | 10-K Statements of Cash Flows, L1155 |
| - | Growth of those additions (L95) | 55.80% | 1,410 / 905 − 1 = 55.80% | Correct | Computed |
| - | Free cash flow, FY2025 (L96) | $13,288.0M | 14,193 − 905 = 13,288 | Correct | Computed |
| - | Free cash flow growth (L97) | −3.92% | 12,767 / 13,288 − 1 = −3.92% | Correct | Computed |
| - | Free cash flow margin (L98) | 20.16% | 12,767 / 63,325 = 20.16% | Correct | Computed |
| - | Free cash flow / net income (L99) | 0.96 | 12,767 / 13,267 = 0.96 | Correct | Computed |
| - | Quarter revenue, same quarter last year (L108) | 14,883 | 14,883 | Correct | Release L94 |
| - | The release's rounded growth (L110) | 24% | "Increase of 24% year over year" | Correct | Release L16 |
| - | Quarter diluted EPS, same quarter last year (L113) | $0.72 | $0.72 | Correct | Release L117 |
| - | Quarter diluted EPS growth (L114) | 58.33% | 1.14 / 0.72 − 1 = 58.33% | Correct | Computed |
| - | The release's EPS growth (L115) | 58% | "Diluted Earnings per Share (EPS) \| \$1.14 \| \$0.72 \| 58%" | Correct | Release L35 |
| - | Quarter operating margin, GAAP and non-GAAP (L118) | 30.2%; 37.8% | "GAAP: 30.2%; Non-GAAP: 37.8%" | Correct | Release L17 |
| - | Non-GAAP EPS, labelled (L119) | $1.40 | $1.40 | Correct | Release L18 |
| - | P/E (L133) | 30.6 | 102.01 / 3.33 = 30.6; EPS from the 10-K, Price not a filing number | Correct | 10-K L1099. The live report names financialdatasets.ai as its price source. |
| - | Price (L136) | $102.01, the close of 2026-11-12 | Market close | Correct | Live report L2 names financialdatasets.ai. The [December 1 audit entry](https://github.com/gkotsivi-ui/fin67110-desk/blob/9c1802a3e3cdf8ba42d54af15b495351b3b06dac/audits.md?plain=1#L72) names Yahoo Finance as the cross-check. No separate quote is archived with that entry. |
| Template | the five parts present | Overview (L9); Market Positioning and Growth Outlook (L40); Valuation Insights (L131); Future Developments and Strategic Recommendations (L158); Investment Recommendation (L180) | - | Correct | - |
| Recommendation | Hold, on free cash flow growth of −3.92% (L182 to L184) | The thesis (L186) uses numbers marked correct above, the release's Networking 43% (L48) and $9B (L13), the 10-K's inventory 80% and commitments 126% (L824), and the release's product gross margin 61.8% from 64.5% (L49) | - | Correct | - |

## 2. Week 5 live report: NVIDIA (NVDA)

Errors: 9 (0 wrong, 9 unsupported). Missing: 0.
Ten of the eleven core claims match. Claim 8 uses a broader spending figure than the course specifies.
The same issue affects both annual spending amounts, their growth, four other free-cash-flow figures,
and the recommendation. Each distinct claim and the recommendation row count once. Repeated mentions
of the same figure count once.

Report: [`runs/live/NVDA_20261118_084439/report.md`](runs/live/NVDA_20261118_084439/report.md), committed
in `f55b170`. Check the annual figures in the [FY2026 10-K](https://www.sec.gov/Archives/edgar/data/1045810/000104581026000021/nvda-20260125.htm)
and the quarter ended October 25, 2026 in [8-K Exhibit 99.1](https://www.sec.gov/Archives/edgar/data/1045810/000104581026000088/q3fy27pr.htm).
Line numbers refer to the [saved 10-K](runs/live/NVDA_20261118_084439/10K_2026-02-25_nvda-20260125.txt)
and [saved release](runs/live/NVDA_20261118_084439/8K_2026-11-17_q3fy27pr.txt). Amounts are in $ millions, except per share.

| # | Claim | Report said | Filing says | Mark | Where |
|---|---|---|---|---|---|
| 1 | Total revenue, fiscal 2026 | $215,938.0M | $215,938 | Correct | 10-K Consolidated Statements of Income, "Revenue", L880 |
| 2 | Revenue growth | 65.47% | 215,938 / 130,497 − 1 = 65.47% | Correct | Computed, 10-K L880 |
| 3 | Operating income and operating margin | $130,387.0M; 60.38% | $130,387; 130,387 / 215,938 = 60.38% | Correct | 10-K Statements of Income, "Operating income", L887 |
| 4 | Net income attributable to NVIDIA | $120,067.0M | $120,067 | Correct | 10-K Statements of Income, "Net income", L894 |
| 5 | Diluted EPS, GAAP | $4.90 | $4.90 | Correct | 10-K Statements of Income, "Net income per share:", "Diluted", L897 |
| 6 | Return on average equity | 101.49% | 120,067 / ((157,293 + 79,327) / 2) = 101.49% | Correct | 10-K Consolidated Balance Sheets, "Total shareholders' equity", L957 |
| 7 | Debt to equity | 0.054 | (7,469 + 999) / 157,293 = 0.054 | Correct | 10-K balance sheets L944, L946 and L957. Note 11 confirms that the 999 is the current portion of the 8,468 carrying amount, L1430–1431. |
| 8 | Free cash flow | $96,676.0M | Operating cash flow was 102,718. The 6,042 subtracted includes intangible assets. The cash flow statement gives no PP&E-only amount. | Unsupported | Compare the [report's formula](runs/live/NVDA_20261118_084439/report.md?plain=1#L34) with [cash from operations](runs/live/NVDA_20261118_084439/10K_2026-02-25_nvda-20260125.txt#L1016) and the [purchases line](runs/live/NVDA_20261118_084439/10K_2026-02-25_nvda-20260125.txt#L1024). |
| 9 | Quarter revenue | 115,844 | $115,844 | Correct | Release, Condensed Consolidated Statements of Income, "Revenue", L95 |
| 10 | Quarter growth | 103.21% | 115,844 / 57,006 − 1 = 103.21% | Correct | Computed, release L95 |
| 11 | Quarter diluted EPS, GAAP | $2.70 | $2.70 | Correct | Release, "Net income per share:", "Diluted", L109 |
| - | Total revenue, fiscal 2025 (report L63) | $130,497.0M | $130,497 | Correct | 10-K L880 |
| - | Operating income, fiscal 2025, and its growth (L64) | $81,453.0M; 60.08% | $81,453; 130,387 / 81,453 − 1 = 60.08% | Correct | 10-K L887 |
| - | Net income, fiscal 2025, and its growth (L65) | $72,880.0M; 64.75% | $72,880; 64.75% | Correct | 10-K L894 |
| - | Diluted EPS, fiscal 2025, and its growth (L66) | $2.94; 66.67% | $2.94; 4.90 / 2.94 − 1 = 66.67% | Correct | 10-K L897 |
| - | Cash from operations, both years, and its growth (L67) | \$102,718.0M; \$64,089.0M; 60.27% | \$102,718; \$64,089; 60.27% | Correct | 10-K Statements of Cash Flows, L1016 |
| - | Additions to PP&E, FY2026 (report L68) | $6,042.0M | (6,042) for PP&E and intangibles combined | Unsupported | 10-K L1024 |
| - | Additions to PP&E, FY2025 (L68) | $3,236.0M | (3,236) for PP&E and intangibles combined | Unsupported | 10-K L1024 |
| - | Growth in additions to PP&E (L68) | 86.71% | 6,042 / 3,236 − 1 = 86.71% for combined purchases. PP&E-only growth cannot be derived. | Unsupported | 10-K L1024 |
| - | Operating margin, fiscal 2025 (L77) | 62.42% | 81,453 / 130,497 = 62.42% | Correct | Computed; the 10-K states 60.4 and 62.4 (L640) |
| - | Net margin, both years (L78) | 55.60%; 55.85% | 55.60%; 55.85% | Correct | Computed, 10-K L880 and L894 |
| - | Return on year-end equity (L87) | 76.33% | 120,067 / 157,293 = 76.33% | Correct | Computed; labelled beside the average-equity figure |
| - | Stockholders' equity, both year-ends (L91) | \$157,293.0M; \$79,327.0M | \$157,293; \$79,327 | Correct | 10-K Balance Sheets, L957 |
| - | Total debt, and its two lines (L96 to L99) | $8,468.0M = 7,469.0 + 999.0 | $8,468 = 7,469 + 999 | Correct | 10-K L944, L946; Note 11, L1430 |
| - | Debt to equity, fiscal 2025 (L101) | 0.107 | (8,463 + 0) / 79,327 = 0.107 | Correct | 10-K L946; short-term debt "—" at 2025-01-26, L944 |
| - | Free cash flow, fiscal 2025 (L109) | $60,853.0M | 64,089 − 3,236 = 60,853 using combined purchases | Unsupported | 10-K L1016 and L1024, same definition issue as claim 8 |
| - | Free cash flow growth (L110) | 58.87% | 96,676 / 60,853 − 1 = 58.87% using combined purchases in both years | Unsupported | 10-K L1016 and L1024 |
| - | Free cash flow margin (L111) | 44.77% | 96,676 / 215,938 = 44.77% using claim 8 | Unsupported | 10-K L880, L1016 and L1024 |
| - | Free cash flow / net income (L112) | 0.81 | 96,676 / 120,067 = 0.81 using claim 8 | Unsupported | 10-K L894, L1016 and L1024 |
| - | Quarter revenue, same quarter last year (L129) | $57,006M | $57,006 | Correct | Release L95 |
| - | The release's rounded growth (L131) | 103% | "up 103% from a year ago" | Correct | Release L6 |
| - | Rounded quarter revenue and growth over the previous quarter (L131) | $115.8B, up 20% | $115.8B, up 20% from the previous quarter | Correct | Release L6 and L13 |
| - | Quarter diluted EPS, same quarter last year, and growth (L135, L136) | $1.30; 107.69% | $1.30; 2.70 / 1.30 − 1 = 107.69% | Correct | Release L109 |
| - | Non-GAAP diluted EPS, labelled (L137) | $2.68 | "\$2.70 and \$2.68, respectively" | Correct | Release L6 |
| - | Quarter gross margins, GAAP and non-GAAP (L140) | 74.8%; 74.9% | "74.8% and 74.9%, respectively" | Correct | Release L6 |
| - | Nine-month diluted EPS, both years (L141) | \$7.55; \$3.14 | \$7.55; \$3.14 | Correct | Release L109 |
| - | Nine-month revenue, both years (L142) | \$293,681M; \$147,811M | \$293,681; \$147,811 | Correct | Release L95 |
| - | Price (L162) | $155.46, the close of 2026-11-17, from financialdatasets.ai | Market price. The team's LSEG check records the same USD close for the Nasdaq listing, NVDA.O. | Correct | [LSEG cross-check in the decision log](https://github.com/gkotsivi-ui/fin67110-desk/blob/ccab00183b526448ebc8b1ec4c3e947c9606e5b9/docs/decision-log.md?plain=1#L1210) |
| - | P/E on fiscal 2026 earnings (L161) | 31.7 | 155.46 / 4.90 = 31.7 | Correct | Closing price above and FY2026 diluted EPS, 10-K L897 |
| - | Earnings yield on fiscal 2026 earnings (L167) | 3.15% | 4.90 / 155.46 = 3.15% | Correct | Same EPS and closing price |
| - | Company-reported quarterly free cash flow in the recommendation (L221), current and prior-year quarters | \$43,777M and \$22,089M | NVIDIA's reconciliation gives 43,777 and 22,089 in the respective quarter columns. | Correct | [Release reconciliation](runs/live/NVDA_20261118_084439/8K_2026-11-17_q3fy27pr.txt#L233). NVIDIA defines this quarterly measure separately from annual claim 8. |
| Template | the five parts present | Overview (L9); Market Positioning and Growth Outlook (L40); Valuation Insights (L156); Future Developments and Strategic Recommendations (L190); Investment Recommendation (L211) | - | Correct | - |
| Recommendation | Buy, on a P/E of 31.7 (L213–215) | The report names its deciding number, but its funding argument also uses the unsupported annual free cash flow of $96,676.0M (L217). | The 10-K combines PP&E and intangible purchases at L1024. | Unsupported | The checklist requires the thesis to use figures marked correct. Customer shares of 22% and 14% are supported by 10-K L670 and the $130.0B ±3% outlook by release L31. |

This is a learning exercise, not financial advice.

AI assistance: Claude Code. I verified the sources myself; the judgments are mine.

Any remaining errors are my own.
