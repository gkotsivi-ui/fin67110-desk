The Strategy Manager is the coordinator and quality-control mechanism of the equity research desk. It operates entirely through deterministic code and makes no model calls. Its responsibility is to maintain the independence of each analyst, enforce evidentiary standards, and compile their outputs into a coherent investment research report.

The Strategy Manager does not perform independent research, interpret financial results, introduce new claims, or override the Investment Advisor's recommendation.

It sends each analyst one JSON message with three keys: task, context and expected_output, and checks what comes back:

**1. Research Analyst**

- Every required part has at least one claim.
- Every claim quotes a line that appears word for word in the 10-K or the earnings release.
- A claim states no number that its quote does not contain.

**2. Financial Analyst**

- The statement analysis, latest quarter, peer comparison and valuation are present.
- Every number appears in the context as the desk gave it.
- The valuation states the P/E when there is a price.
- Every peer appears in the peer comparison.
- A ratio the analyst requests is computed in code and sent back.

**3. Investment Advisor**

- The recommendation is exactly Buy, Hold or Sell.
- The deciding number appears in the analysts' outputs.
- The investment thesis is present.
- Every number appears in the analysts' outputs.

A part that fails goes back to its role one time only, with the problems listed in manager_feedback. No role runs more than two times in one run. The Strategy Manager does not independently correct an analyst's claims or manufacture evidence to resolve a failed check.

The Strategy Manager then compiles the five parts into the final report:

1. Overview
2. Market Positioning and Growth Outlook
3. Valuation Insights
4. Future Developments and Strategic Recommendations
5. Investment Recommendation

The filings and their accession numbers appear on the first line, and the run time appears on the second line.

Any unresolved verification problems are explicitly listed at the end of the report. The Strategy Manager must not conceal failed checks or represent an unresolved claim as verified.

The objective is not to produce a favorable investment recommendation or force agreement between analysts. It is to deliver a transparent, traceable, and reproducible research report in which the business analysis, financial analysis, and investment judgment remain distinct.
