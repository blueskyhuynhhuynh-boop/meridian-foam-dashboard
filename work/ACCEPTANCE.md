# Local acceptance evidence

Active run 20261129T230852-aca4484f. These are synthetic projections.

| Scenario | Projected kg | Revenue CAD | Operating profit CAD |
|---|---:|---:|---:|
| Blocks +0.25/kg | 15,481.75 | 74,466.92 | 11,103.87 |
| Sheets +0.30/kg | 15,639.67 | 74,109.66 | 10,738.58 |
| Both increases | 15,047.65 | 73,685.98 | 11,646.95 |
| Packaging -0.20/kg | 16,175.83 | 74,753.11 | 9,653.85 |
| Reset | 16,073.77 | 74,890.60 | 10,195.50 |

Node compared each result with a separate expression for demand, revenue and expense. CAD tolerance was 0.01. Reset returned the same values as baseline. Browser smoke checks exercised single change, combined change and reset on both run exports. Browser screenshots show the combined changes.

## Two hand checks

The separate teaching fixture has 100 kg of A at CAD 5/kg with cost CAD 3/kg and response -1, and 200 kg of B at CAD 4/kg with cost CAD 2/kg and response -0.5. Company fixed costs are CAD 100.

1. A rises to CAD 6/kg. A retains 80 kg and B stays at 200 kg. Revenue is 80 x 6 + 200 x 4 = CAD 1,280. Profit is 1,280 - (80 x 3 + 200 x 2) - 100 = CAD 540. A needs 200 / 3 kg to retain its original CAD 200 contribution, so it can lose 33.33 kg.
2. Keep A at CAD 6/kg and raise B to CAD 4.80/kg. B retains 180 kg. Combined mass is 260 kg. Revenue is 80 x 6 + 180 x 4.80 = CAD 1,344. Profit is 1,344 - (80 x 3 + 180 x 2) - 100 = CAD 644.

## Spreadsheet comparison

The equivalent [spreadsheet](design-comparison.xlsx) was recalculated with baseline, blocks only, and blocks plus sheets. All three totals matched the dashboard at displayed precision. In the spreadsheet, the operator enters 1 in the change column and a new price in the neighboring input for each product, then reads totals below the grid. In Chrome, the same two actions per product were a labeled checkbox and price field. The dashboard keeps company totals and differences above the controls, displays the loss limit, and restores all fields with one Reset action. This was a task comparison, with no human timing study.

## Forecast and robustness

Training ended June 2025. Evaluation covered July through December 2025, with 18 matched product-month errors. Seasonal baseline MAE was 262.80 kg. Seasonal regression MAE was 166.71 kg and was selected. Price response remains an explicit synthetic assumption.

The first two successful logs are the [alternate run](runs/20261129T225908-a40ec87f/run.json) and the [first run of sales.csv](runs/20261129T225909-1d57cae2/run.json). The first run of sales.csv was active until Claude Code ran the same file again as 20261129T230852-aca4484f. Each has its matching screenshot, rejected rows, JSON export and ignored SQLite file. [Broken example](runs/20261129T230224-0162556f/run.json) stopped on the invalid header. The active JSON SHA-256 was identical before and after. An initial Windows test exposed an open SQLite handle during cleanup. Explicit connection closure fixed it. The first browser capture exposed bad punctuation encoding and unlabeled currency. Both were fixed and both browser cases were recaptured.

## Loc's walkthrough

On the active dashboard enable EPS blocks and enter 3.82 CAD/kg. Profit should show CAD 11,103.87. Enable EPS sheets and enter 5.13 CAD/kg. Profit should show CAD 11,646.95. Select Reset prices. Volume should return to 16,073.77 kg, revenue to CAD 74,890.60 and profit to CAD 10,195.50, with zero deltas.

## Additional audit checks

Browser test verified inactive prices and volumes, restoration for an individual product after toggling off, and reset of all input fields on three run exports. Seed regeneration compares all three generated raw files byte for byte. A 36-month fixture with a zero-error seasonal baseline and a higher-error regression verified that the forecast selector falls back to the seasonal baseline.

## Executive decision views

After the two increases, read operating margin (15.81%) and compare blocks' contribution gain (CAD 908.36) with sheets' gain (CAD 543.08). Open the bridge values and switch the sensitivity selector between products. Each current price reproduces company profit of CAD 11,646.95. The volume cushion shows how many more kg the product can lose before its contribution falls below baseline. Reset returns margin to 13.61%.

Automated Chrome checks compared all four KPIs, every bridge step, product kg and each displayed sensitivity point with independent arithmetic. Baseline, single, combined, toggling one product off, reset, CAD 0.01/kg and all demand reaching zero passed. Separate fixtures exercised negative and zero starting profit, a zero-volume product and rising revenue with falling profit. Layout checks passed at 1360, 375 and 320 CSS pixels. Chrome DevTools MCP found zero console errors after the release changes. The personal walkthrough remains pending.
