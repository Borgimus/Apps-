# Research release | December 16, 2026

Use agent/trader-release-2026-12 as the integration branch. It joins main
fe69bcf with the research line ac6afad and keeps the swing and workspace
projects separate. No default branch change or automatic deployment.

| PRs | Disposition |
| --- | --- |
| 18, 32 | Historical paper sizing and operational recovery are ancestors. Keep options suspended. |
| 28, 29, 31, 33 | Operational fixes carried by 32. Do not replay old patches onto the new branch. |
| 30 | Deliberately separate. Different risk and scoring semantics need a new options cohort. |
| 34 through 44 | Included in order through ac6afad. Use this release for integrated review. |

The [December review](https://github.com/Borgimus/Apps-/blob/252ebf1bac01d6d79eda4d92ae817a0e9a438bcf/sessions/2026-12-16/7a7f37b7f5e18bbb/equity_research/review.md)
failed both O1 screens. Continue its unchanged 38-symbol benchmark. Retire
O1 from promotion. The VPS reported 81f4e69. Its next operations patch
protects preflight against premature closeout. A separate research or
paper installation does not replace the existing observer.

S1, S2 and S3 attempt 02 files are summary imports from the owner’s SIP
run and PR 37, not regenerated raw history. Preserve attempt 01.
The queue runs A6, A4, S3 and S1 one at a time using only existing cache.
Each S sensitivity matches the original selection statistics, market day
count and arm gap counts before assigning observed extremes at each horizon.
Hypothetical returns cannot cure a data failure. A successful hypothetical
screen warrants a data investigation only. No registry promotion is automatic.

Alpaca [lists](https://docs.alpaca.markets/us/docs/about-market-data-api)
Basic IEX and indicative options, and Algo Trader Plus at $99/month for
consolidated coverage. [Historical options](https://docs.alpaca.markets/us/docs/historical-option-data)
start in February 2024. Do not infer executable historical quotes or Greeks
from bars. V1 collects prospective quotes using existing OPRA and SIP access
only. It uses the last regular SIP minute close as an expiry proxy. Missing
prices stay unresolved. No subscription is purchased. A positive gross
volatility spread alone says nothing about realizable option returns.
