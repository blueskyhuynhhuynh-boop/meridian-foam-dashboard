# Meridian Foam Co. Price Desk

[Open the live synthetic dashboard](https://blueskyhuynhhuynh-boop.github.io/meridian-foam-dashboard/)

Synthetic ITOM 4336 class project. See [PROJECT_SPEC.md](PROJECT_SPEC.md) and [HANDOFF.md](HANDOFF.md). Run from the class repository with Python 3.12 and Node 24.

```powershell
python -B scripts/generate_data.py --seed 4336 --output data/raw/sales.csv
python -B scripts/refresh_price_desk.py data/raw/sales.csv
python -B -m unittest discover -s tests -v
node tests/scenarios.mjs
python -B -m http.server 8000 --bind 127.0.0.1 --directory docs
```

The generator creates raw files exclusively. If an input already exists, use a new filename or rerun the refresh against it. In Claude Code, use `/refresh-price-desk data/raw/sales.csv`. The command coordinates the refresh and pricing reviewer. Each refresh creates a run log, rejection file, SQLite snapshot and export under `work/runs/`. The active export identifies its matching database by run ID. Invalid headers, conflicting duplicates, excess rejects and incomplete histories stop the refresh.

Open [the local dashboard](http://127.0.0.1:8000/). Toggle EPS blocks and increase the displayed baseline price by CAD 0.25/kg. Then enable EPS sheets and increase its price by CAD 0.30/kg. Compare sales, revenue and operating profit to the corresponding rows in `node tests/scenarios.mjs`. Select Reset prices and verify all three differences show zero.

Forecast comparisons average absolute error over the same product-month observations. The regression uses a seasonal lag plus a fitted constant annual difference. The training period ends before the six-month evaluation. Demand-response rates are separate illustrative assumptions. Price and unit cost are based on the latest month's volume-weighted historical records and expressed to cents. The dashboard does not estimate real demand.
