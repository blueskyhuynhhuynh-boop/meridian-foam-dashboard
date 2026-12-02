# Presentation and rehearsal guide

The times below follow the brief: five minutes to present, then one for questions. They are strict. The speaker names are only suggestions. Fill in every "(write here)" together, in your own words. This file is public on GitHub and goes in the ZIP, so leave out anything private.

Use this guide to prepare. While presenting, use a short cue card in your own words.

## Six-minute plan

| Time | Speaker | What to cover | Have open |
|---|---|---|---|
| 0:00-0:30 | Loc | The pitch: who Dana is, the problem, and what the tool is worth. | The public dashboard |
| 0:30-1:30 | Paisley | How it is built: one diagram of the command, the agents and what each one does, the MCP server, the database and the dashboard. | `work/diagram.png`. Claude drafted it, and you must check it |
| 1:30-2:30 | Paisley | One run, first half: the raw file, what each step and agent did, and what was rejected. | Files 1 to 5 below |
| 2:30-3:30 | Loc | One run, second half: what went into the database, what came out, and how the dashboard figures trace back to the data. | Files 6 to 8 below |
| 3:30-5:00 | Each of you presents one decision | Two or three decisions about the business, the data and the agents. Include one time you overruled an agent or caught its mistake. | Your decisions below |
| 5:00-6:00 | Whoever is asked | Questions. Point to the file or the log entry. "Claude decided that" scores low. | The same files |

## The pitch

Unless you time the tool, do not claim that it saves time. Its profit gains use made-up customer reactions, so do not claim proven profit.

- The user: (write here)
- The problem: (write here)
- What the tool is worth to them: (write here)

## The diagram

Use one diagram of the whole project. It needs these parts, and how they connect:

| Part | Where it is |
|---|---|
| Command | `.claude/commands/refresh-price-desk.md` |
| Agents | The main Claude Code session, and the reviewer in `.claude/agents/pricing-reviewer.md` |
| MCP server | Chrome DevTools MCP, set up in `.mcp.json`. `scripts/check_dashboard_mcp.py` used it to test the dashboard, separately from the refresh run. The results are in `work/mcp-evidence.json` and `work/mcp-dashboard.png` |
| Database | `price-desk.sqlite` in each successful run's folder |
| Dashboard | `docs/`, published with GitHub Pages. It reads `docs/data.json`, not the database. The refresh script writes both |

Decide whether to add the advisor, the Streamlit app and the class database. A question may be about any of them if they stay in the project.

## The run to show

Use run `20261129T230852-aca4484f`. Claude Code ran it on November 29, and its data is on the dashboard now. The brief lets you walk through a saved run, so you do not need to run it live. **Do not start a new run.** It would change the dashboard data, the ZIP could not be rebuilt until the new run had a screenshot, and the saved advisor run would fail its check. If you pushed the new data, the live Streamlit app would also go back to its local file until that data was loaded into MySQL.

You have about ten seconds for most files. Open them all as tabs first, and type the commands without pressing Enter. In file 5, say only the two counts. In step 8, show only the first price change and Reset prices. Keep the rest for questions.

Files 4 to 7 are in `work/runs/20261129T230852-aca4484f`. Use this order:

1. `data/raw/sales.csv` has 867 rows. The last three, on lines 866 to 868, are bad on purpose.
2. `.claude/commands/refresh-price-desk.md` is the command. It was run on that raw file.
3. `work/claude-run-evidence.json` is the agent log. It lists five steps: the refresh script, the handover to the reviewer, the reviewer's check, the reviewer handing back (its own report is not in the file), and a look at the run's files. Check it before you show it (see the checklist). One line is very long, so turn on word wrap in VS Code (Alt+Z).
4. `rejections.csv` lists the three rejected rows: an exact duplicate, a missing or extra field, and an invalid quantity, price or cost.
5. `run.json` is the run log. It shows 864 accepted rows and 3 rejected ones. It also has both forecast test errors, unrounded: 262.80 kg for the seasonal baseline and 166.71 kg for the regression, which was chosen. It has no `steps` list, because the refresh script has only recorded its steps since December 1.
6. `price-desk.sqlite` is the database. Its `sales` table has 864 rows. VS Code cannot show it without an extension, so use these two commands. Each took less than a second in a test and changed no files.

   This one prints the eight rows behind the blocks price in step 7:

   ```powershell
   python -B -c "import sqlite3; [print(r) for r in sqlite3.connect('file:work/runs/20261129T230852-aca4484f/price-desk.sqlite?mode=ro', uri=True).execute('SELECT id, kg, price FROM sales WHERE id LIKE ?', ['2025-12-BLK%'])]"
   ```

   This one is the reviewer's check. It should print `PASS`, 864 rows, a profit of CAD 10195.50, and a line that says what it checked:

   ```powershell
   python -B scripts/review_refresh.py
   ```

   It checks that the raw file is the one named in `run.json` and that every raw row was stored or rejected. It also checks that the database has exactly the usable rows: no missing or extra cells, all four numbers above zero and below a billion, and a price of at most CAD 55 per kg. From those rows, it works out the dates, fixed cost, forecast errors and choice, and each product's kg, price and unit cost again. It compares them with `docs/data.json`. It also checks that `docs/data.json` matches `dashboard.json` and the copy in the database. If a check fails, it prints `FAIL` and the reason. It does not check the product names, the response rates or the reasons in `rejections.csv`. A price typed 10 times too high, or a very large kg or cost, can still pass.
7. `dashboard.json` is the data that went to the dashboard. `docs/data.json` is the same, and its `runId` is this run. To trace one figure back to the raw data, use the blocks price, CAD 3.57. It is the average price on lines 842 to 849 of `data/raw/sales.csv`, weighted by kg and rounded to the cent. `summarize` in `scripts/refresh_price_desk.py` works it out.
8. The [public dashboard](https://blueskyhuynhhuynh-boop.github.io/meridian-foam-dashboard/) starts with the same blocks price and the same operating profit, CAD 10,195.50. The price boxes stay locked until you tick Change price. Tick it for EPS blocks and change 3.57 to 3.82: CAD 11,103.87. Tick it for EPS sheets and change 4.83 to 5.13: CAD 11,646.95. Untick it for EPS blocks: CAD 10,738.58. Select Reset prices: CAD 10,195.50.

Three things you may be asked about:

- The project has no `CLAUDE.md`. Its rules for the agents are in `.claude/commands`, `.claude/agents` and, for the advisor, `bonus/advisor_persona.md`.
- Some files changed after this run. `.claude/agents/pricing-reviewer.md` got its second job, checking advisor answers, on November 30. On December 1 that file and the command file got new rules, `scripts/review_refresh.py` was rewritten, and `scripts/refresh_price_desk.py` began listing its finished steps in `run.json`. The run used the earlier versions.
- Report section 5 describes the run above. The picture in report section 2 is from the earlier run `20261129T225909-1d57cae2`, which used the same raw file. The agent log covers only the run above.

## Your decisions

Choose two or three, about the business, the data and the agents. Each of you presents one. If Claude or Codex suggested or built something first, say so. Then explain why you kept it or changed it.

### Decision 1, presented by (write here)

- About the business, the data or the agents: (write here)
- The options: (write here)
- Our choice: (write here)
- Why: (write here)
- The file or log that shows it: (write here)

### Decision 2, presented by (write here)

- About the business, the data or the agents: (write here)
- The options: (write here)
- Our choice: (write here)
- Why: (write here)
- The file or log that shows it: (write here)

### Decision 3, presented by (write here), only if it fits in the time

- About the business, the data or the agents: (write here)
- The options: (write here)
- Our choice: (write here)
- Why: (write here)
- The file or log that shows it: (write here)

### A time we overruled an agent or caught its mistake

Make this part of one of the decisions above, because there are only 90 seconds. The brief's timetable allows either one. The top level of its grading table says "overruled the agent".

- Who tells it, and which decision it is part of: (write here)
- What happened: (write here)
- Who or what noticed it: (write here)
- What we checked and what changed: (write here)
- The file or log that shows it: (write here)

### Where to look for evidence

These are places to look, not suggestions for what to choose.

| About | Files |
|---|---|
| The business | `work/design-comparison.xlsx`, and the scenario table and spreadsheet comparison in `work/ACCEPTANCE.md` |
| The data | `scripts/refresh_price_desk.py`, "Forecast and robustness" in `work/ACCEPTANCE.md`, and the deliberately broken file's log, `work/runs/20261129T230224-0162556f/run.json` |
| The agents | The files in `.claude`, `work/claude-run-evidence.json`, `work/mcp-evidence.json` and `work/ADVISOR_DECISIONS.md` |

The advisor has no time of its own. If one of your decisions is about it, open `evidence.json`, `answer.md` and `review.json` (PASS) in `work/runs/advisor-20261130T232336-b7060c60` during that decision. Be ready to explain in your own words that code calculates the evidence, a model is told to use only its figures, and a second agent runs a script. That script works out the 36 profit changes again and checks that the evidence was not edited. It also looks up the answer's amounts, prices, kg figures and percentages in the evidence. It does not check small whole numbers or the reasoning.

## Before you present

Make every change in the main project folder, not in an extracted copy. The next rebuild would leave out anything typed in the copy.

- [ ] Fill in every "(write here)" above. Delete decision 3 if you don't use it.
- [ ] If you keep the advisor, write your own decision under each proposal in `work/ADVISOR_DECISIONS.md`. All ten "Team decision" lines are blank.
- [ ] The brief says each member runs their own agent sessions. Check that both of you have, and never claim one that did not happen. A new session must not refresh the project's data.
- [ ] Check every part of `work/diagram.png` against the project, and have it ready to open. Claude drafted it, and report section 3 shows it too. Keep any slides in a separate folder, because the ZIP takes only the files listed in `scripts/package_submission.py`.
- [ ] Decide whether to use slides. The brief allows up to four, for the context and your design choices.
- [ ] Read `work/claude-run-evidence.json` sentence by sentence and compare it with the run's own files before you show it.
- [ ] Both of you can explain any file or rule in the project: what it does, why it is there, and what would break without it. If you keep the advisor, that includes its files.
- [ ] Rehearse at least twice with a timer: five minutes to present and one for questions. Who rehearsed, how long it took, what went wrong and what you changed: (write here)
- [ ] Loc's walkthrough of the dashboard is separate. Record its result in `work/ACCEPTANCE.md`.
- [ ] When all your notes are in, rebuild the ZIP (HANDOFF.md, "Needs the team", step 4). Extract it to a new folder and open that folder in VS Code. If you add notes later, do this again. Never show Loc's main project folder, because it holds real secrets. The ZIP has no commit history, so open any commits on GitHub, signed out.
- [ ] In the extracted folder, run both commands in step 6 and check their results.
- [ ] Open the public dashboard from the link above. As a backup without the internet, open a second terminal in the extracted folder and run `python -B -m http.server 8000 --bind 127.0.0.1 --directory docs`. Then open http://127.0.0.1:8000/. It is the same dashboard, and no file changes.
- [ ] If you show the live Streamlit app, open it beforehand, because it may be asleep. Under the first page's title it should say "MySQL synthetic rows: 864". If it says it is showing the local file, it could not read the class database, so wait a minute and reload the page.
- [ ] Close other windows and browser tabs and turn off notifications, so nothing private shows on the screen.
- [ ] Check that the podium's HDMI or USB-C adapter works with your laptop.
- [ ] Know the time of your slot. If you miss it without arranging another, you score 0 on the first two lines of the grading table, which are worth 20 of the 50 points.
- [ ] On the day, set up while the team before you answers its question.

## Synthesis worksheet

Write the synthesis yourselves. The brief allows no AI writing or rewriting. It is one to two pages at most, single-spaced, in 12-point type, saved as a PDF. Going over two pages costs 3 points. Don't write or save it in this project folder, where an AI tool could read or change it. The brief asks five questions. This is only a short version, so use the brief's exact wording:

1. What you built, who it is for, what it is worth to them, and how you know it helps.
2. The two or three decisions that mattered most: the options, your choice and why.
3. Where the agents helped, where they went wrong, and how you caught it.
4. What you learned about working with AI agents, and what you would do differently.
5. What it would take before a real business relied on it.

Keep the evidence short: point to a report section or a run log in a few words.
