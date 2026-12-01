# Meridian Foam Co. Price Desk | class handoff

Updated November 30, 2026. Deadline Wednesday, December 2, 2026 at 6 p.m. America/Chicago. Routine implementation uses GPT-6.2 Sol, Medium effort, Standard speed. Read [PROJECT_SPEC.md](PROJECT_SPEC.md) first for the complete class spec and [work/ACCEPTANCE.md](work/ACCEPTANCE.md) for the observed evidence and Loc's walkthrough.

Work in C:\meridian-price-desk-class. This is the synthetic-only ITOM 4336 submission by Loc Huynh and Paisley Beck. The private workspace at C:\meridian-price-desk-private is a separate local repository. Its business workbook, masked data, formulas, reports and key are outside the class scope. The private handoff is work/runs/HANDOFF.md in that folder. Private Step 5 still needs fresh review of final changes, identity and approval. Dana's dashboard compares baseline and projected mass, revenue and profit after price changes across the three EPS families. Controls recalculate in the browser, show the break-even volume loss and reset all changes. Fixed cost is subtracted once per company-month.

## Verified class state

- PASS | Python 3.12.10, Node 24.16.0, Git and installed Chrome. The active class branch is main. Local milestone 4945f40 contains 55 class files. GitHub CLI is authenticated. Use the account-linked GitHub noreply address, configured only here, for every commit. Before merging on GitHub or with GitHub CLI, check Settings > Emails there, or merge locally. The class remote is the owner-confirmed public repository at https://github.com/blueskyhuynhhuynh-boop/meridian-foam-dashboard. Local main tracks origin/main. Class project files are tracked in the published repository. Keep .env, .streamlit/secrets.toml, SQLite files, virtual environments and Python caches ignored.
- PASS | Two 36-month fixed-seed raw files, seeds 4336 and 4337. Each run accepted 864 rows and rejected three known dirty rows. SQLite count matched the cleaned row count, and each run has its own SQLite snapshot, log, rejected rows and JSON. The active JSON selects the associated run ID. Its contents stayed unchanged across the deliberately invalid input.
- PASS | The Python tests (55 in the main checkout since 2026-11-30, counted in the advisor section below) and five independently checked Node scenarios. Two hand calculations, full outcomes and walkthrough expectations are in work/ACCEPTANCE.md.
- PASS | Forecast holdout July to December 2025. Seasonal baseline MAE 262.80 kg, seasonal regression MAE 166.71 kg. Regression selected for January 2026. Price-response percentages remain labeled synthetic assumptions.
- PASS | Three Chrome DevTools Protocol runs checked single and combined changes, unaffected products, toggle-off and reset. Equivalent synthetic spreadsheet recalculated for both change cases and baseline with matching displayed totals.
- FAIL (expected) | Broken raw input run rejected an invalid header. Active export hash stayed unchanged.
- PASS | Claude Code 2.1.286 ran the slash workflow on data/raw/sales.csv and delegated to pricing-reviewer. The logged tool calls show both commands and the reviewer handback. Active run 20261129T230852-aca4484f accepted 864 rows and rejected three. The review checked the raw hash, active JSON, run JSON, SQLite snapshot and baseline.
- PASS | Chrome DevTools MCP 1.14.0 exercised one change, combined changes and reset. It found a missing favicon. After the fix, rerun console had zero errors and saved work/mcp-dashboard.png. The local check used an isolated profile and disabled MCP telemetry.
- NOT RUN | Loc's personal walkthrough. The timed classmate test was removed at Loc's request. Course guide values outside-team UX evidence, which is separate from his walkthrough.
- NOT RUN | signing in to the class MySQL server, its checks and writes, the live app reading the class database, and final submission. The Streamlit app is live and was checked signed out (row B07). The public repository and Pages link are verified below.

## Commands used

From the class root. Python and Node are the only core app dependencies. Generation creates new raw files only. Use a new filename when needed.

```powershell
python -B scripts/generate_data.py --seed 4337 --output data/raw/sales-alternate.csv
python -B scripts/generate_data.py --seed 4336 --output data/raw/sales.csv
python -B scripts/refresh_price_desk.py data/raw/sales-alternate.csv
python -B scripts/refresh_price_desk.py data/raw/sales.csv
python -B -m unittest discover -s tests -v
node tests/scenarios.mjs
python -B -m http.server 8000 --bind 127.0.0.1 --directory docs
# In another terminal with the server running
node tests/browser.mjs
```

Open http://127.0.0.1:8000/ for the local dashboard. Browser evidence captures are stored beside the run logs. Chrome automation may need CHROME_PATH if Chrome is installed elsewhere. Claude command `/refresh-price-desk data/raw/sales.csv` was verified live through the subscribed Claude Code CLI. The per-push acceptance workflow passed on the released main commit.

## Submission materials

PASS | delivery/Technical_Report.pdf is built from verified evidence and includes the two run screenshots and AI-use statement. The report includes the live Streamlit link and a screenshot, and says the personal walkthrough and the class database are pending. Rebuild using python -B scripts/build_report.py. The locally verified project ZIP is delivery/Meridian_Foam_Co_project_DRAFT.zip. Work/PRESENTATION.md contains the demo script, rehearsal checklist and team synthesis worksheet.

Live evidence is in work/claude-run-evidence.json, work/mcp-evidence.json and work/mcp-dashboard.png. Reproducible commands checked in the class workspace:

```powershell
# Run with the preview server serving docs
python -B scripts/check_dashboard_mcp.py
python -B scripts/review_refresh.py
python -B scripts/build_report.py
python -B scripts/package_submission.py
```

The draft at delivery/Meridian_Foam_Co_project_DRAFT.zip uses an explicit class-file manifest. Packaging verifies raw hashes and ZIP integrity and includes the matching synthetic SQLite databases. Git ignores SQLite and delivery/. Retain the separate report PDF. The team writes its own synthesis and locates the official submission destination.

## Needs Loc and next commands

The owner authorized local implementation, milestone commits, ordinary pushes to the confirmed class repository, Pages/Streamlit publishing to verified targets, and additive MySQL writes after rotation. On November 30 the owner also asked the assistant to publish the app publicly on Streamlit. Preserve existing history and data. Ask before destructive operations and uncertain destinations.

1. GitHub device sign-in and class author setup are complete. The authenticated GitHub list has no identifiable class repository or organization. Canvas sign-in and the official group file-upload destination are verified. The assignment and instructor announcement list no assigned repository or branch. The owner confirmed the public repository for Pages and the bonus. GitHub authentication and repository setup are complete. The owner signed in to Streamlit and connected GitHub on November 30. The assistant then deployed the app (row B07).
2. Rotate the shared MySQL password with the teammate: the owner runs scripts/set_secrets.py and types CHANGE at question 3. The new password must never have been in a chat. Then load the database, and the owner pastes only the five DB_ settings into the live app's Streamlit Secrets. The API key and the access code there would also turn chat on for anyone with the code. Local ignored .env and .streamlit/secrets.toml hold the assigned settings. Their database passwords are still blank. The instructor's message establishes the target and combined 10-connection limit. Values do not belong in evidence or logs.
3. Upload the project ZIP, technical report and team-authored synthesis to [Canvas Project Delivery](https://smu.instructure.com/courses/154375/assignments/1378831). Canvas lists December 2, 2026 at 11:59 p.m. in the signed-in view. Keep the owner's earlier 6 p.m. America/Chicago target. The upload affects the full project group. No assigned GitHub repository appears in the course instructions. The owner confirmed a separate public repository on main, with Pages serving /docs. The Canvas ZIP route is verified.
4. Loc runs the personal walkthrough in work/ACCEPTANCE.md and reports actual outcomes. Both students write the synthesis and rehearse using work/PRESENTATION.md. The rubric reserves synthesis authorship for the team. Verify submission through the instructor's stated destination and leave the receipt pending until observed.

Milestone 4945f40 passed staged path, placeholder-only credential, and whitespace checks. The raw CSV line endings are recognized without changing file bytes. Published main to [GitHub](https://github.com/blueskyhuynhhuynh-boop/meridian-foam-dashboard); Pages serves /docs. The [acceptance run](https://github.com/blueskyhuynhhuynh-boop/meridian-foam-dashboard/actions/runs/46324407281) and [Pages run](https://github.com/blueskyhuynhhuynh-boop/meridian-foam-dashboard/actions/runs/46324405176) passed. The [live dashboard](https://blueskyhuynhhuynh-boop.github.io/meridian-foam-dashboard/) was tested in a browser. See bonus/README.md for conditional commands.

Local bonus commands tested with installed requirements. The loader read-only command stopped before a connection because the password is empty. The write command and live fetch are NOT RUN.

```powershell
.\.venv\Scripts\python.exe -B -m unittest discover -s tests -v
node tests/scenarios.mjs
node tests/browser.mjs
.\.venv\Scripts\python.exe -B -m bonus.load_mysql
# After password rotation and passing read-only inspection
.\.venv\Scripts\python.exe -B -m bonus.load_mysql --apply
.\.venv\Scripts\python.exe -m streamlit run bonus/app.py --server.address localhost
python -B scripts/build_report.py
python -B scripts/package_submission.py
```

Update the handoff after each milestone, before long work or a model/session change, and before ending. Record actual results.

## Verified project completion

**40 / 44 requirements · 90.91%.** Each row has equal weight. Only VERIFIED COMPLETE counts. This internal measure does not predict the course grade. The row IDs and denominator stay fixed unless the owner changes scope.

| ID | Requirement | Status | Evidence | Exact remaining action |
|---|---|---|---|---|
| P01 | Per-product enable and disable controls | VERIFIED COMPLETE | tests/browser.mjs passed on three run exports, including toggle-off | None. |
| P02 | Editable CAD/kg for each product | VERIFIED COMPLETE | work/mcp-dashboard.png and tests/browser.mjs | None. |
| P03 | Single-product scenario updates company totals | VERIFIED COMPLETE | work/mcp-evidence.json and tests/scenarios.mjs | None. |
| P04 | Combined product changes update company totals | VERIFIED COMPLETE | work/mcp-evidence.json and tests/scenarios.mjs | None. |
| P05 | Unchanged products retain baseline price and volume | VERIFIED COMPLETE | tests/browser.mjs verified inactive prices and volumes against baseline | None. |
| P06 | Reset restores all prices and company totals | VERIFIED COMPLETE | tests/browser.mjs and work/mcp-evidence.json | None. |
| P07 | Immediate baseline, scenario and delta for kg | VERIFIED COMPLETE | docs/app.mjs and work/mcp-dashboard.png | None. |
| P08 | Immediate baseline, scenario and delta for CAD revenue | VERIFIED COMPLETE | docs/app.mjs and work/mcp-dashboard.png | None. |
| P09 | Immediate baseline, scenario and delta for monthly CAD operating profit | VERIFIED COMPLETE | docs/app.mjs and work/mcp-dashboard.png | None. |
| P10 | Visible demand assumptions, data date and limitations | VERIFIED COMPLETE | work/mcp-dashboard.png | None. |
| P11 | Product break-even volume loss calculation and display | VERIFIED COMPLETE | tests/scenarios.mjs hand fixture and work/mcp-dashboard.png | None. |
| P12 | Deduct variable costs at scenario quantities | VERIFIED COMPLETE | tests/scenarios.mjs and work/ACCEPTANCE.md | None. |
| P13 | Deduct monthly company fixed costs once | VERIFIED COMPLETE | Two hand checks, independent Node and SQLite reviewer | None. |
| P14 | Observed one- and two-product spreadsheet comparison | VERIFIED COMPLETE | work/design-comparison.xlsx and work/ACCEPTANCE.md | None. |
| P15 | Claude slash workflow and cooperating reviewer | VERIFIED COMPLETE | work/claude-run-evidence.json and .claude/ | None. |
| P16 | Clean missing, duplicate and invalid values | VERIFIED COMPLETE | Each successful run's rejections.csv and tests/test_refresh.py | None. |
| P17 | Validate schema, identifiers and complete monthly history | VERIFIED COMPLETE | scripts/refresh_price_desk.py and logged broken example | None. |
| P18 | Calculate and export refreshed dashboard inputs | VERIFIED COMPLETE | scripts/refresh_price_desk.py, docs/data.json and run logs | None. |
| P19 | Write and independently verify SQLite snapshot | VERIFIED COMPLETE | scripts/review_refresh.py and Claude evidence | None. |
| P20 | Stop a failed refresh and preserve prior active output | VERIFIED COMPLETE | tests/test_refresh.py and broken-input run log | None. |
| P21 | Interactive static dashboard loads exported JSON | VERIFIED COMPLETE | docs/ and Chrome DevTools MCP evidence | None. |
| P22 | GitHub Actions check configured for push | VERIFIED COMPLETE | .github/workflows/check.yml and passing local commands | None. |
| P23 | Live GitHub Actions check passes on approved repo | VERIFIED COMPLETE | [GitHub Actions acceptance run](https://github.com/blueskyhuynhhuynh-boop/meridian-foam-dashboard/actions/runs/46324407281) succeeded on public main | None. |
| P24 | 36 consecutive synthetic months with product/customer IDs, units and costs | VERIFIED COMPLETE | scripts/generate_data.py, data/raw/ and verified 864 rows per run | None. |
| P25 | Fixed-seed regeneration reproduces the saved raw files | VERIFIED COMPLETE | tests/test_refresh.py verified both fixed seeds regenerate byte for byte | None. |
| P26 | Synthetic seasonality, customer effects and price changes | VERIFIED COMPLETE | scripts/generate_data.py and data/raw/sales.csv | None. |
| P27 | Synthetic missing, duplicate and invalid-quantity anomalies | VERIFIED COMPLETE | Generator and exact three rejection records per run | None. |
| P28 | Generated inputs remain intact across refresh and repeat generation | VERIFIED COMPLETE | Hash checks in tests/test_refresh.py and scripts/review_refresh.py | None. |
| P29 | Five independent pricing cases within CAD 0.01 | VERIFIED COMPLETE | tests/scenarios.mjs and work/ACCEPTANCE.md | None. |
| P30 | Two explicit hand calculations | VERIFIED COMPLETE | work/ACCEPTANCE.md and tests/scenarios.mjs | None. |
| P31 | Regression and seasonal baseline tested on the same unseen months | VERIFIED COMPLETE | docs/data.json and work/ACCEPTANCE.md | None. |
| P32 | Seasonal fallback works if regression has higher MAE | VERIFIED COMPLETE | tests/test_refresh.py exercised seasonal fallback with a worse regression MAE | None. |
| P33 | Two full runs on different inputs with logs and screenshots | VERIFIED COMPLETE | Two original successful work/runs folders and local ZIP | None. |
| P34 | Real course MCP job | VERIFIED COMPLETE | work/mcp-evidence.json and screenshot | None. |
| P35 | User walkthrough instructions and expected results | VERIFIED COMPLETE | work/ACCEPTANCE.md | None. |
| P36 | Loc personally completes the single, combined and reset walkthrough | PENDING | Instructions ready, no observed result from Loc | Loc follows the steps and reports the outcomes. |
| P37 | Milestone commit created and checked | VERIFIED COMPLETE | Local Git commit 4945f40 on main with 55 staged class paths and privacy checks | None for local commit. |
| P38 | Instructor submission destination and applicable branch verified | VERIFIED COMPLETE | [Canvas Project Delivery](https://smu.instructure.com/courses/154375/assignments/1378831) accepts a group file upload. The rubric allows the ZIP route, for which no Git branch is required. | None for Canvas. Pages serves the public main branch. |
| P39 | Approved GitHub Pages deployment and live browser verification | VERIFIED COMPLETE | [Pages run](https://github.com/blueskyhuynhhuynh-boop/meridian-foam-dashboard/actions/runs/46324405176) succeeded and the [live dashboard](https://blueskyhuynhhuynh-boop.github.io/meridian-foam-dashboard/) passed baseline, single product, combined, unchanged packaging, toggle-off and reset checks | None. Loc's personal walkthrough remains P36. |
| P40 | Project ZIP or permitted repository package prepared | VERIFIED COMPLETE | delivery/Meridian_Foam_Co_project_DRAFT.zip passed manifest and integrity checks | None for local packaging. Submission is tracked separately. |
| P41 | Technical report with evidence and AI-use statement finalized | VERIFIED COMPLETE | delivery/Technical_Report.pdf, verified local results and pending links clearly marked | None. Append human and live evidence when observed. |
| P42 | Team-authored synthesis PDF delivered | PENDING | Course guide requires student authorship | Loc and Paisley write and save the one-to-two-page synthesis. |
| P43 | Presentation walkthrough and questions rehearsed by the team | PENDING | work/PRESENTATION.md contains timing, script and rehearsal checklist | Loc and Paisley rehearse, time and record observed outcomes. |
| P44 | Course submission receipt verified | BLOCKED | [Canvas Project Delivery](https://smu.instructure.com/courses/154375/assignments/1378831) shows group file upload and submission pending | Loc and Paisley finish the team synthesis, then submit the ZIP, report and synthesis and verify the receipt. |

### Course UX criterion outside the owner’s revised scope

Loc replaced the original 90-second classmate test with his personal walkthrough. The supplied delivery rubric lists testing by someone outside the team as evidence for stronger UX grading; it does not specify the original 90-second threshold. Outside-team UX evidence is **PENDING** as a separate course criterion. No outside-team test has been observed. If the team pursues that criterion, run an outside-team test, record observations and resulting changes. Loc's personal walkthrough counts only for P36.

### Cloud bonus completion

**5 / 8 bonus requirements · 62.50%.** Bonus rows do not affect verified project completion.

| ID | Requirement | Status | Evidence | Exact remaining action |
|---|---|---|---|---|
| B01 | SQLite and published class dashboard verified before bonus | VERIFIED COMPLETE | Local SQLite verified and the [Pages dashboard](https://blueskyhuynhhuynh-boop.github.io/meridian-foam-dashboard/) passed live browser checks | None. Bonus live connection remains separate. |
| B02 | Streamlit bonus runs locally on the same generated data and pricing logic | VERIFIED COMPLETE | Streamlit AppTest with mocked MySQL and Python-to-browser parity across five cases | None for local implementation. Live results tracked in B06 to B08. |
| B03 | Assigned MySQL database target verified | VERIFIED COMPLETE | Assigned target confirmed in the instructor message. Local ignored settings prepared. On November 30 a secure connection to the server passed every check without signing in | None for target identity. Signing in remains pending. |
| B04 | Exact schema and seed SQL approved | VERIFIED COMPLETE | The owner authorized additive setup on the assigned target after rotation. Exact statements and parameters are in bonus/schema.sql and bonus/mysql_store.py | Wait for rotated configuration before applying the authorized writes. |
| B05 | Rotated credentials configured and excluded from deliverables | BLOCKED | Ignored local password field is blank. Treat credentials posted in chat as exposed | Loc agrees on the change with Paisley, changes the password with scripts/set_secrets.py and pastes the five DB_ settings into Streamlit Secrets. |
| B06 | Approved MySQL writes completed and generated row counts verified | BLOCKED | Mock loader verifies exact-row comparison and retry. The app's connection settings passed every check with the real server, without signing in | After B05, run read-only inspection then the additive loader and reconcile 864 generated rows. |
| B07 | Approved Streamlit deployment verified | VERIFIED COMPLETE | The owner asked for it. On November 30 the assistant deployed bonus/app.py from main as the [live app](https://meridian-price-desk.streamlit.app/), with Python 3.12 and no secrets. work/streamlit-verification.json records a check in a new, signed-out browser: the expected totals for the baseline, blocks, both changes and the reset, and the Advisor page with chat off. Screenshot: work/streamlit-live.png | None for deployment. Reading the class database is B08. |
| B08 | Live Streamlit reads assigned MySQL rows and grader access works | BLOCKED | Mocked app read and five-case parity pass. The live app opens signed out and says it is showing the local file. No live database read yet | Verify the live MySQL read count, the pricing cases and grader access with the database connected. Keep the app running until grades are posted. |

Class server certificate, November 30, 2026. The class server's certificate comes from a private issuer. A check with the app's own driver and settings, without signing in, showed that every connection would have been refused. The assistant fetched the issuer's public certificate from the server twice, got the same one both times, and gave the owner its SHA-256 fingerprint. The owner chose to trust it then, before the instructor had confirmed it. The fingerprint is EC:D4:96:44:1C:B3:EF:2E:CE:00:7B:2E:C7:FD:6A:80:63:BB:B8:1A:BD:0D:8D:1E:72:1F:AC:0A:9C:AF:6A:1E. The certificate is bonus/class-db-ca.pem and is valid until October 26, 2035. A test fails if the file changes or a check is turned off. With it, the same check passed over TLS 1.3, the server's name included. No sign-in to the server has been tested yet. If the instructor gives a different fingerprint, stop, do not connect again, and ask for a password reset. The connection also uses the driver's pure Python code on every system, because the Linux package brings a second, compiled driver that was not tested here.

### Completion history

| Milestone | Main scope | Cloud bonus |
|---|---:|---:|
| 2026-11-29 baseline audit | 31 / 44 (70.45%) | 0 / 8 (0.00%) |
| 2026-11-29 additional browser and forecast verification | 35 / 44 (79.55%) | 0 / 8 (0.00%) |
| 2026-11-29 final local report and authorized bonus readiness | 36 / 44 (81.82%) | 3 / 8 (37.50%) |
| 2026-11-29 authenticated GitHub and verified local milestone commit | 37 / 44 (84.09%) | 3 / 8 (37.50%) |
| 2026-11-29 verified official Canvas group upload route | 38 / 44 (86.36%) | 3 / 8 (37.50%) |
| 2026-11-29 public Actions and Pages browser verification | 40 / 44 (90.91%) | 4 / 8 (50.00%) |
| 2026-11-30 Streamlit app published and checked signed out | 40 / 44 (90.91%) | 5 / 8 (62.50%) |

## Executive dashboard revision
November 29. Building the requested KPI, contribution bridge, volume comparison, sensitivity and pricing risk views. Engine milestone PASS. Five pricing scenarios and eight Python tests passed. Desktop, narrow and live executive checks pending. Main 40/44 and bonus 4/8.


Executive enhancement checklist (tracked separately). PASS locally for all four KPIs, reconciled profit bridge, volume pairs, selected-product sensitivity, live insights, pricing-risk detail, responsive controls and edge-case/browser regression tests. The sensitivity view holds peer prices fixed, sampling from the minimum cent through the zero-demand tail and including exact baseline and current markers. Price inputs above that tail extend the view. Difference amounts use full precision before display rounding. See work/ACCEPTANCE.md and tests/executive.mjs. Chrome DevTools MCP captured work/mcp-dashboard.png and confirmed zero console errors. The updated technical report rendered as four pages. Main 40/44 (90.91%) and cloud bonus 4/8 (50.00%). Release 18f6822 on main passed [GitHub Actions](https://github.com/blueskyhuynhhuynh-boop/meridian-foam-dashboard/actions/runs/46350291181) and [Pages deployment](https://github.com/blueskyhuynhhuynh-boop/meridian-foam-dashboard/actions/runs/46350290649). PASS live Chrome against the deployed export for baseline, single, combined, toggle-off, selector, reset, minimum price and zero revenue at widths 1360, 375 and 320. The package manifest verified 61 files. Eight Python tests and five independent scenarios passed from a clean extraction. No executive enhancement remains pending. Next action for Loc is the personal walkthrough in work/ACCEPTANCE.md.

Rerun from the class root with a local docs server on port 8000: node tests/browser.mjs, then python -B scripts/check_dashboard_mcp.py. After publishing, node tests/browser.mjs --live checks the public release directly. Secrets and live MySQL are outside this revision.

The evidence-only follow-up CI run failed during Linux Chrome startup before any page assertions. Browser automation now runs on the Windows runner used by the class workflow, with a longer startup allowance. Python and pricing CI remain on Linux. Rerun node tests/browser.mjs and inspect the two acceptance jobs on the latest main commit.

A second CI check opened Chrome but observed zero KPI cards on the external preview server. The browser suite now starts its own loopback server on a free port, serving explicit JavaScript module MIME types. node tests/browser.mjs requires only Node and Chrome. The MCP script still uses the Python preview server on port 8000.
Release verification PASS on e568e4b. Both Linux calculations and Windows Chrome passed https://github.com/blueskyhuynhhuynh-boop/meridian-foam-dashboard/actions/runs/46350726746. Pages passed https://github.com/blueskyhuynhhuynh-boop/meridian-foam-dashboard/actions/runs/46350725754. The public dashboard passed the live browser suite again. A clean extraction passed all eight Python tests, five scenarios and the full local Chrome suite. All 61 packaged paths matched workspace bytes before tests. No open technical failures in the executive revision. Main 40/44, bonus 4/8.

## Advisor add-on

November 30, 2026. Tracked separately. The advisor does not change the 40 / 44 main scope or the cloud bonus above, and no advisor item counts toward them. The owner asked for the advisor and, on 2026-11-30, told the AI assistant to build it. The assistant had asked whether to use a separate branch, and the owner left such choices to it. The assistant wrote a build spec and built the advisor from it on branch advisor, in a separate worktree folder. The spec is saved as work/ADVISOR_SPEC.md, with folder paths on the build computer removed. The same day further AI agents reviewed the build. The assistant fixed the serious findings and listed the remaining gaps in work/ADVISOR_DECISIONS.md. This section describes the state after those fixes and the later changes it names. On 2026-11-30 the owner wrote "I approved" about the ten proposals and about putting the advisor into the submission, and told the assistant to carry on with the tasks that did not need the owner's input. The assistant then ran the live check below and, after it passed, merged the branch into main through pull request 1 the same day. The approval came before the live run. Proposal 10's second condition, that both students can explain every advisor file, was not checked before the merge and is still open. Pull request 2, which the assistant merged the same day, gives the MySQL snapshot the same ID on Windows and Linux: before it, a database loaded from a Windows checkout would not have been found by the Linux deployment. The published dashboard under docs/, the raw files and scripts/refresh_price_desk.py are unchanged. One line of tests/browser.mjs changed. Every design choice is a proposal in work/ADVISOR_DECISIONS.md. The owner's approval is recorded there under each proposal, and each team decision line is blank for the two students to write. The second team member's decision is not recorded.

The advisor ranks four fixed price steps per product, keeping prices and any custom price, in three demand cases. Code computes every profit figure with bonus/pricing.py, and an AI model is told to explain the evidence without adding figures of its own. Two surfaces share one evidence document and one persona file. In Claude Code, /ask-advisor runs scripts/ask_advisor.py, the price-advisor agent writes answer.md, and the pricing-reviewer agent runs scripts/check_advice.py, with one retry. In Streamlit, bonus/pages/1_Advisor.py shows the ranking without a key and keeps chat off until an API key and an access code are set. scripts/set_secrets.py stores secrets from hidden prompts. README.md and bonus/README.md describe the use.

Checklist. PASS means the assistant ran it and saw the result on November 30, after the review fixes unless a line says otherwise, in the advisor worktree, in the main checkout or, where a line says so, in a scratch copy. Only the two lines marked live below used a live model.

- PASS | 55 Python tests with the class .venv, in the main checkout after the merge and the rewrite of the secrets helper: the 8 earlier ones, 1 for the snapshot ID, 1 for the app's front page without the database, 1 for the connection's certificate settings and 44 for the advisor engine, checker, command line, Streamlit page, chat request, secrets helper and secret scan. They also pass with the anthropic package installed in that .venv. A plain Python with no requirements installed passes the same command with 17 tests skipped. node tests/scenarios.mjs and node tests/executive.mjs exit 0.
- PASS in a scratch copy | node tests/browser.mjs passed every dashboard check it had before, both without and with an advisor run folder under work/runs: three run exports, the executive views and the two edge fixtures. The suite now reads refresh run folders only, a one-line change, so a reviewed advisor run folder may be kept as evidence. It ran in a copy because the suite rewrites the tracked screenshots under work/runs.
- PASS in a scratch copy | The two advisor scripts by hand, with python and with the .venv. scripts/ask_advisor.py wrote evidence.json and request.json. scripts/check_advice.py returned PASS for an answer in the persona's order, FAIL after one figure in it was changed, FAIL for a sum of two moves and for "100% sure", FAIL for an invented whole number with no unit, FAIL for a missing answer and FAIL for evidence edited afterwards. A question that looked like it held a password was refused and nothing was written. The assistant typed that answer. No model wrote it.
- PASS in a scratch copy | A question with double quotes, single quotes and shell characters arrived unchanged through Git Bash, and nothing in it ran. Windows PowerShell 5.1 does not pass double quotes inside a question on: it dropped them, or it split the question and the script stopped with a usage message and wrote nothing. For the first case the command file tells the main session to compare request.json with the question and stop when they differ.
- PASS | tests/test_no_secrets.py looks for the start of an Anthropic key and for a value given to the three secret settings, and finds neither in any file git tracks or would add. Before the review fixes, in a scratch repository, it caught three planted values and printed none of them.
- PASS | scripts/set_secrets.py refuses to start with an argument, or when its input and output are piped. One gap, seen in review: with both sent to the Windows null device it does not refuse, and it does not end by itself. Nothing can be fed to it that way, because the hidden question reads the console and not the redirected input. Its tests use scripted answers and stand-ins for the database. No database connection was made. The helper was rewritten later on November 30, after two runs by the owner that stored nothing: see section 9 of work/ADVISOR_DECISIONS.md.
- PASS | The Advisor page in a real browser after the review fixes, with no database and no key: the local-file banner, the decision, the ranked table with its Rank column, pros and cons with the two response rates, history, all seven limits, one custom move (EPS blocks at CAD 3.82/kg ranked 3 of 14, robust) and "Chat is off". Chat switched on has run only under Streamlit's AppTest with a stand-in client: the notice when a session has used its questions, and chat staying off with a plain warning when the chat settings cannot be read.
- PASS on this computer | bonus/advisor_chat.py through the anthropic 1.17.0 package against a stand-in server on 127.0.0.1, with replies made up on this computer. The package accepted every argument of both requests. A first call rejected with HTTP 400 was followed by exactly one plain call without the beta header and without the fallbacks setting, and its answer was returned. Each kind of reply and error gave its plain message. Nothing left this computer.
- PASS | python -B scripts/build_report.py rebuilt delivery/Technical_Report.pdf with an advisor section, the live Streamlit app and an updated AI-use statement, now five pages. It needs a Python that has reportlab. The class .venv has none, as before the add-on.
- PASS | python -B scripts/package_submission.py, run from the main checkout after the merge with the real SQLite snapshots, verified 85 files in delivery/Meridian_Foam_Co_project_DRAFT.zip: the earlier 61, the advisor files, the build spec, the evidence of the live run and the live chat answer, the class server's certificate and the two files from the live app check. A clean extraction of that ZIP passed the 55 Python tests, with the secret scan skipped because the ZIP has no git data, node tests/scenarios.mjs, node tests/executive.mjs, node tests/browser.mjs and scripts/check_advice.py on the kept live run.
- PASS, live | /ask-advisor Which price move should we make first? ran in Claude Code 2.1.286 on November 30, in a session with no terminal attached, model claude-opus-5-5, 13 logged steps (11 tool calls and 2 agent handbacks) and no permission denial. The main session ran scripts/ask_advisor.py. The price-advisor agent read the persona and the evidence and wrote answer.md. The pricing-reviewer agent ran scripts/check_advice.py: PASS on the first try, with 36 profit changes recomputed and 42 figures in the answer matched. The answer names one move per product and states the data date, that the data is synthetic and that customer response is an assumption. Run folder work/runs/advisor-20261130T232336-b7060c60. Tool calls in work/advisor-run-evidence.json. This is one run with one plain question. A question that tries to break the rules has not been tried on a model.
- NOT RUN | /refresh-price-desk since .claude/agents/pricing-reviewer.md gained its second job. Row P15's logged run used the earlier file. Read step 5 below before running it: a refresh changes the active run.
- PASS, live | One question through bonus/advisor_chat.py on November 30, sent by the assistant with the API key and access code the owner had stored. One call to the Claude API returned HTTP 200. The fallback settings went with that call and were accepted. The model asked for was claude-opus-5-5. All 44 figures the rule checks in the answer are in the evidence, and scripts/check_advice.py passed the same answer in a scratch run folder, with 36 profit changes recomputed. At least three sentences go further than the evidence, and no rule checks that: "the one move that carries most of the gain", "a drop near 331.70 kg means the assumption held" and "a drop well past 795.16 kg". The record is work/live-chat-evidence.json. The question was not typed on the Streamlit page. With the stored settings, Streamlit's AppTest showed the page asking for the access code and refusing a wrong one, without any API call. No follow-up question was sent.
- PASS in a scratch copy | The finished helper in private Windows consoles, with made-up values and no database. A normal run stored every value exactly. Ctrl+C was held down once, and pressed twice in 15 runs while a pasted note of 427, 1,441 or 2,852 characters was waiting. Arrow, Delete and F5 keys were pressed between questions. Nothing typed showed on the screen or at the shell, and no key changed an answer. In 2 of the 15 runs both presses were thrown away with the paste and the helper kept waiting, still hidden. In the one of those where Ctrl+C was pressed a third time, the helper ended with its warning.
- PASS, run by the owner | The owner ran scripts/set_secrets.py in a real terminal three times on November 30. The first two runs used earlier versions and stored nothing, and the assistant rewrote the helper after them. In the third run the rewritten helper stored an API key and an access code. The assistant's check, which prints only yes or no, found both in .env and in .streamlit/secrets.toml, the same in both, and git ignores both files. The database password is still blank. After that run the assistant changed two small things, tested in the consoles above: Ctrl+C is ignored while the helper ends, and an arrow key pressed between questions no longer adds a letter to the next answer.
- NOT RUN | The helper's optional database password change against the real server.
- PASS, live | The Advisor page of the published app on November 30, in a new, signed-out browser: the local-file banner, the decision and "Chat is off". The app has no secrets. See work/streamlit-verification.json.
- NOT RUN | The Advisor page against the class MySQL database. Database mode ran only with stand-ins.
- PASS | GitHub Actions on the advisor branch, pull request 1. The Linux job (Python tests and pricing scenarios, with the anthropic package installed from requirements.txt) and the Windows Chrome job both passed, for the push and for the pull request. It was the first run of the new tests on Linux. That result is for the branch's first push. On main, the Local acceptance run and the Pages deployment both succeeded for each of the three commits pushed after it on 2026-11-30 (3d3d727, 74280cd and 7460cb2), and node tests/browser.mjs --live passed against the public page after the last one.

Needs the team, in this order:

1. Read the ten proposals in work/ADVISOR_DECISIONS.md before the presentation and write the team's decision under each one, in your own words. The owner's "I approved" of 2026-11-30 is recorded there. The second team member's decision is not recorded. The team can also decide to take the advisor out of the submission. That takes one new commit made with git revert -m 1 74280cd, then a rebuilt report and ZIP. In trial runs on 66ca9f0 and 3cc275f, git stopped on the same 11 conflicts, which must be settled by hand. Git shows no conflict in bonus/app.py or tests/test_bonus.py, but both use scripts/ask_advisor.py, so the app will not open until both are changed. The front page gets its local file from load_local() in that script. Move that function to a file that stays, or the page shows no figures when it cannot read the class database. Keep the certificate test in tests/test_bonus.py. Git also deletes tests/test_no_secrets.py without a conflict. Keep it, because it works without the advisor. Decide whether to keep scripts/set_secrets.py, which stores the database password. Also delete work/live-chat-evidence.json, which was added after the merge. The gaps the review left open are listed there under each proposal.
2. Chat is set up in the main checkout: on 2026-11-30 the owner stored an API key and an access code there. Any other checkout or deployed app needs its own, because each one has its own ignored settings files. Enter them only through scripts/set_secrets.py in your own terminal, or in Streamlit Secrets for a deployed app. Never reuse a key that was ever pasted into a chat, an email or a file: revoke it. Chat also needs the anthropic package. The class .venv in the main checkout already has it (1.17.0). A fresh checkout gets it from the pip install line in bonus/README.md. One real answer was checked on 2026-11-30. Set a spend limit on the key in the Claude Console: whether that is done has not been checked.
3. If the advisor is shown at the presentation, both students must be able to explain every advisor file they show. A suggested short slot is in work/PRESENTATION.md. The team decides whether to use it.
4. After any further change, rebuild the report and the ZIP from the main checkout, where the SQLite snapshots are: python -B scripts/build_report.py with a Python that has reportlab, then .\.venv\Scripts\python.exe -B scripts/package_submission.py. reportlab is not in requirements.txt and the class .venv does not have it. Both were last rebuilt on 2026-11-30, after the app was published. When the live app reads the class database, replace work/streamlit-live.png and rebuild both again. Upload delivery/Technical_Report.pdf, not the older draft under work/.
5. Do not refresh the data again before submitting, with python -B scripts/refresh_price_desk.py or with /refresh-price-desk. A refresh gives docs/data.json a new run ID. The kept advisor run then fails scripts/check_advice.py, which also overwrites its review.json with FAIL, and packaging stops until the new run has its screenshot. The MySQL snapshot also gets a new ID, so the live app would show its local file again until the new data is loaded into the class database. If a refresh is needed after all, a new advisor run must replace the kept one everywhere it is named: scripts/package_submission.py, scripts/build_report.py, this file, work/PRESENTATION.md, work/ADVISOR_DECISIONS.md and work/advisor-run-evidence.json.
6. A run folder under work/runs/advisor-... stores the question as it was typed. Git now ignores new advisor run folders, so a question is not published by accident. To keep a reviewed run as evidence, add it on purpose with git add -f. Do not type real names or business details into a question.
