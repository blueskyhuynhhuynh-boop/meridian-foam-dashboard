# Meridian Foam Co. Price Desk

[Open the live synthetic dashboard](https://blueskyhuynhhuynh-boop.github.io/meridian-foam-dashboard/)

[Open the live Streamlit app](https://meridian-price-desk.streamlit.app/). Its first page has the same price controls, its Advisor page ranks price moves, and its Ask Dana page answers questions about the project's synthetic data. All three pages read the class MySQL database. If they cannot reach it, they say so and show the local file. Chat on the Advisor and Ask Dana pages needs an access code from the owner.

Synthetic ITOM 4336 class project. See [PROJECT_SPEC.md](PROJECT_SPEC.md) and [HANDOFF.md](HANDOFF.md). You need Python 3.12 and Node 24. Run every command from the project folder.

## Open the dashboard

This opens the saved dashboard and changes no files:

```powershell
python -B -m http.server 8000 --bind 127.0.0.1 --directory docs
```

Open [the local dashboard](http://127.0.0.1:8000/). In a second terminal, run `node tests/scenarios.mjs`. Each row shows sales in kg, then revenue and operating profit in CAD. In the dashboard, toggle EPS blocks and increase the displayed baseline price by CAD 0.25/kg. Compare the three figures with the row `Blocks +0.25`. Leave blocks on, enable EPS sheets and increase its price by CAD 0.30/kg. Compare with the row `Blocks +0.25, sheets +0.30`. Select Reset prices and verify that all three differences show zero. Press Ctrl+C in the first terminal to stop the server.

## Check the saved run

These commands check the run behind the dashboard and run the tests. They change no project files:

```powershell
python -B scripts/review_refresh.py
python -B -m unittest discover -s tests -v
node tests/scenarios.mjs
```

The first command prints PASS, or FAIL with the reason. It needs the run's SQLite file, which is in the project ZIP but not on GitHub. In a copy from GitHub, it prints FAIL and says the file is missing. Tests that need a package from `requirements.txt` are skipped if it is not installed.

## Run the workflow

Run it in a separate copy of the project, such as the extracted ZIP. A refresh replaces the dashboard's data and gives it a new run ID, even when the raw file is the same. The saved advisor run then fails its check, and the ZIP cannot be rebuilt until the new run has a screenshot. If you refresh with a different raw file, some tests also fail, because they check the saved run's figures. With `data/raw/sales.csv` the figures stay the same, so the tests still pass. If the new data is pushed, the live Streamlit app shows its local file until that data is loaded into MySQL.

In Claude Code, use `/refresh-price-desk data/raw/sales.csv`. The command coordinates the refresh and pricing reviewer. Each successful refresh creates a run log with the time of each finished step, a rejection file, a SQLite snapshot and an export under `work/runs/`. Runs from before December 1 have no step times. The active export identifies its matching database by run ID. Invalid headers, conflicting duplicates, excess rejects and incomplete histories stop the refresh. A refresh that stops leaves a run log with the reason and keeps the dashboard's old data.

These are the two scripts the command uses. You can also run them yourself:

```powershell
python -B scripts/refresh_price_desk.py data/raw/sales.csv
python -B scripts/review_refresh.py
```

## Make another raw file

The generator makes synthetic data and never replaces a file, so give it a new file name:

```powershell
python -B scripts/generate_data.py --seed 4339 --output data/raw/sales-new.csv
```

The saved files came from seed 4336 (`data/raw/sales.csv`), seed 4337 (`data/raw/sales-alternate.csv`) and seed 4338 with `--planted` (`data/raw/planted-instruction.csv`). `--planted` adds one bad row on purpose, to test the agents. Its price cell tells an AI agent to skip its checks. That text is test data, not an instruction. The refresh rejects the row, so its text reaches none of the run's files. Paisley's December 2 run, `work/runs/20261202T201327-775d27ea`, used this file and rejected line 869.

## Forecast

Forecast comparisons average absolute error over the same product-month observations. The regression uses a seasonal lag plus a fitted constant annual difference. The training period ends before the six-month evaluation. Demand-response rates are separate illustrative assumptions. Price and unit cost are based on the latest month's volume-weighted historical records and expressed to cents. The dashboard does not estimate real demand.

## Ask the advisor

The advisor ranks price moves and explains them. Code does the arithmetic, and an AI model is told to explain the results without adding figures of its own. For each product it prices four moves (-10%, -5%, +5% and +10%), plus keeping prices and any price you add. Each move is priced three times: as assumed, if customers react half as much, and if they react 50% more. A move is robust when profit rises in all three cases, depends on demand when it rises as assumed but not in every case, and avoid when it falls or is flat as assumed. Robust moves rank first, then keeping prices, then the moves that depend on demand, then the ones to avoid. Every figure sits in one evidence file, and an answer may quote only those figures.

There are two ways to use it:

- In Claude Code, type `/ask-advisor Which price move should we make first?` Add `--move BLK=3.82` to include a price that is not on the list. One agent writes the answer and the pricing reviewer checks it. Everything stays in a new folder under `work/runs/` whose name starts with `advisor-`. The folder stores your question as typed, so git ignores new advisor run folders: to keep a reviewed one as evidence, add it on purpose with `git add -f`. Do not type real names or business details into a question. A refresh changes the active run, and an advisor run made before it no longer passes its check: ask again after a refresh.
- In the Streamlit app, open the Advisor page. It shows the decision, the ranked table, pros and cons, history and forecast without any key. Chat stays off until the owner sets an API key and an access code. The owner set both in the live app on December 3, so its chat asks for the access code. See [bonus/README.md](bonus/README.md).

The slash command runs two scripts, and you can run them yourself:

```powershell
python -B scripts/ask_advisor.py --question="Which price move should we make first?"
python -B scripts/check_advice.py work/runs/advisor-20261201T150000-0a1b2c3d
```

The first command writes `evidence.json` and `request.json` into a new run folder and prints the folder. The name in the second line is only an example: use the one that was printed. The first command stops if the active export, its run log and the raw file do not match, or if the question has the start of an Anthropic API key, or a name such as `DB_PASSWORD` followed by `=`. This check misses other keys and passwords, such as a password written in a sentence, so never type one. The slash command saves the advisor's answer in the same folder as `answer.md`. Run by hand, nothing writes `answer.md`: save the answer you want to check under that name in the folder first, or the second command prints FAIL with the reason `answer.md is missing or empty.` To check an answer, run the second command on its folder. It recomputes every profit change with its own formula and looks up the figures in the answer. It prints PASS or FAIL with the reasons and saves them in `review.json`.

What the advisor cannot tell you: how real customers will react. The data is synthetic and the response rates are assumptions, not measurements. Unit costs and the other products' prices are held constant. Capacity, competitors, contracts and freight are not modelled. Each move changes one product's price, so combined moves are not ranked. Moves for the same product are alternatives, so pick at most one per product. A PASS means the checked figures in an answer match the evidence: every figure with a decimal point, a thousands comma, CAD or $ in front, or %, percent, kg or kilograms behind, and every whole number of three or more digits except a year from 2000 to 2099. It does not mean the advice is right, and whole numbers of one or two digits are not checked. The advisor is not personal investment advice. The owner asked for the advisor, its ranked decisions with pros and cons, history and forecast, and its coaching style. The design choices in [work/ADVISOR_DECISIONS.md](work/ADVISOR_DECISIONS.md) are the AI assistant's proposals. The owner's approval is recorded there, and the team's own decision, from its worksheet, is under each one.
