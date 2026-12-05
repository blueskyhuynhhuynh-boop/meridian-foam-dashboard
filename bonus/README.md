# Optional Streamlit and MySQL bonus

The Streamlit app reads the SHA-256-addressed snapshot matching `docs/data.json` from MySQL and verifies the generated sales count. The snapshot ID is taken from the file with Unix line endings, so a Windows checkout that loads the database and the Linux deployment that reads it agree. If the database cannot be read, the app says "Showing the local file. The class database is not connected." and uses the verified file that comes with the project. The static dashboard and Streamlit use the same pricing contract, checked by comparing Python against the browser scenarios.

## Verified local commands

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -B -m unittest discover -s tests -v
```

The app test patches the database read. The loader tests use mocked connections. Live connection, DDL, seed, and grader access are separate checks.

## Assigned database, after password rotation

The shared password was changed and the data was loaded on November 30, 2026. Do not change the password again just to run these commands: the live app could not read the database until its Streamlit Secrets had the new one. If it must change, use `scripts/set_secrets.py` and type CHANGE at question 3. The steps are at the end of the Advisor page section. Then replace the five old `DB_` lines in the live app's Streamlit Secrets, so that each line is there only once. To run the commands below, all five settings must be in the ignored `.env` or a trusted process environment. Never enter any password into the command line. At deployment, set the same five variables through Streamlit Secrets: copy only the five `DB_` lines from `.streamlit/secrets.toml`. Both tracked example files contain placeholders only.

Every connection uses TLS, requires a valid certificate and checks the server's name. The class server's certificate comes from a private issuer that computers do not trust by themselves, so `bonus/class-db-ca.pem` adds that issuer. It is a public certificate, not a secret. The app, the loader and the password helper all use it through `bonus/mysql_store.py`. Without the file no connection is made. The assistant fetched it from the class server on November 30, 2026, and the owner chose to trust it then. On December 2, 2026, the instructor confirmed by email that the class server's certificate comes from this issuer, with this SHA-256 fingerprint:

```text
EC:D4:96:44:1C:B3:EF:2E:CE:00:7B:2E:C7:FD:6A:80:63:BB:B8:1A:BD:0D:8D:1E:72:1F:AC:0A:9C:AF:6A:1E
```

The fingerprint the instructor sent matches this one exactly. If the file ever changes and its fingerprint no longer matches, delete the five `DB_` lines from the live app's Streamlit Secrets at once, because the app connects whenever someone opens it. Check that the app says it is showing the local file. Do not connect from any computer, and ask for a password reset. Never turn a check off to get connected. The app always uses the driver's pure Python code (`use_pure`), so a Windows computer and the Linux deployment run the same code.

```powershell
.\.venv\Scripts\python.exe -B -m bonus.load_mysql
.\.venv\Scripts\python.exe -B -m bonus.load_mysql --apply
.\.venv\Scripts\python.exe -m streamlit run bonus/app.py --server.address localhost
```

Keep `--server.address localhost` when you run the app yourself. Without it, other computers on the same network may be able to open the page. If chat is set up on that computer, they could also try to guess its access code. Five wrong codes lock the code box, but only for one browser session, so use a long access code.

Inspect first. This reads database identity and existing table definitions for the two project-owned tables. The additive SQL is in `schema.sql`. The write command takes a server advisory lock, validates any matching table definitions, creates missing project tables, inserts one immutable snapshot with its generated sales, compares every staged sales row with the local SQLite source, and commits. Identical retries verify and keep existing rows. Conflicts fail rather than overwrite. The loader uses one connection. The Streamlit process serializes cold reads and caches results for 60 seconds, then closes the connection after each fetch. Coordinate the combined ten-connection limit with the teammate.

The [live app](https://meridian-price-desk.streamlit.app/) was deployed on November 30, 2026 from `main`, with main file `bonus/app.py`, the root requirements file and Python 3.12. A push to `main` updates it. The class database was loaded that day, after the password change. The owner then saved the database settings in the app's Settings > Secrets, where only the five `DB_` lines of `.streamlit/secrets.toml` belong. On December 1, 2026, in a new, signed-out browser, the first page said "MySQL synthetic rows: 864" and gave the expected totals. The Advisor page said "Showing the class database (MySQL): 864 synthetic sales rows." and that chat was off. `work/streamlit-verification.json` records that check. To check the app again, look for "MySQL synthetic rows: 864" under the first page's title, and compare the baseline, the combined scenario and the reset with `work/ACCEPTANCE.md`. If the app says it is showing the local file, it could not read the class database. Wait a minute and reload, because results are kept for 60 seconds. Open the link in a private window to check that it needs no sign-in. Keep the app running until grades are posted. An app nobody has opened for a while goes to sleep, and the next visitor has to wake it, so open the link before it is graded.

## Advisor page

`bonus/pages/1_Advisor.py` is a second page of the same Streamlit app. Start the app with the command above and choose Advisor in the sidebar. Without the database both pages say "Showing the local file. The class database is not connected." That is expected. You can also open http://localhost:8501/Advisor directly. Code computes, and the model is told to explain the results without adding figures of its own: `bonus/advisor.py` ranks a fixed set of price moves with the project's own pricing function and writes one evidence document, and everything on the page comes from that document.

The page works with no database, no API key and no network. It shows, in this order: a banner that names the data source, the decision in one sentence, the ranked price moves, pros and cons of the top three, what happened and what is expected, the limits, and the chat. One custom price for one product can be added to the ranking. With the five database settings it reads the payload as `bonus/app.py` does and the sales rows with `mysql_store.load_sales`, a read-only function that uses one connection at a time. The result is cached for 60 seconds. Without the settings, or when the database cannot be reached, the banner says "Showing the local file. The class database is not connected." and the page uses the local export after the same checks as `scripts/ask_advisor.py`. If those checks fail it shows no advice.

Chat is off by default. It turns on only when an API key and an access code are both set and the visitor has typed the code. Chat also needs the `anthropic` package, which was added to `requirements.txt` with the advisor: run the pip install line above again in the checkout the app runs from. The three settings are read like the database settings: Streamlit Secrets first, then the process environment, then the ignored `.env`.

| Setting | Meaning |
| --- | --- |
| `ANTHROPIC_API_KEY` | A paid Claude API key. Each question uses it for one answer. |
| `ADVISOR_ACCESS_CODE` | The code a visitor types before chat opens. Use at least 8 characters and share it privately. |
| `ADVISOR_MODEL` | Optional and not a secret. Empty means `claude-opus-5-5`, the model the request is written for. |

Limits: one browser session may send 12 questions, and five wrong access codes lock the code box for that session. The whole app sends at most 50 questions a day (`DAILY_CAP` in `bonus/advisor_chat.py`). That count is kept in memory and starts again when the app restarts, so the key's own spending limit is the hard stop. A question about something outside the project's data gets this reply: "That is outside the project data I have, so I need to check with manager Loc before I can answer it."

To turn chat on in the deployed app, the owner creates a new API key with a monthly spending limit and makes up a long access code (20 or more random characters). Then the owner adds `ANTHROPIC_API_KEY` and `ADVISOR_ACCESS_CODE` to the app's Streamlit Secrets. Never paste either value into a chat, an issue or a project file. To turn chat off again, delete those two lines. Until the owner adds them, the Advisor page says that chat is off. The live app has had both since December 3 and asks for the access code.

`bonus/pages/2_Ask_Dana.py` adds a third page, Ask Dana. Dana is an AI assistant that speaks as the sales manager in this synthetic project. `bonus/dana.py` builds her evidence from the project's own data only: the cleaned sales rows by year, month and customer code (with yearly changes, best and worst months, and each customer's total, rank and share), the products' prices and costs, the forecast and its test errors, the dashboard's five tested scenarios and the raw rows the active run rejected. `bonus/dana_persona.md` holds her rules: quote only the evidence, never calculate a new figure, and answer a question outside the project's data with the same reply as the advisor. The page shares the Advisor page's settings, access code, wrong-code count, question count and daily limit, and uses the same number check.

Each question makes one Claude API call in `bonus/advisor_chat.py`. The system prompt is the page's persona file (`bonus/advisor_persona.md`, or `bonus/dana_persona.md` on Ask Dana) followed by that page's evidence, then the conversation so far. The model gets no tools. If the service rejects the call with HTTP 400, for example because the account does not have the fallback beta, the code sends it exactly once more as a plain call without the `betas` and `fallbacks` settings. A rejected call gives no answer. One attempt may take up to three minutes, and the SDK repeats a call at most once, only when the service is busy, fails, cannot be reached or does not answer in time. After each reply the page runs the number check from `bonus/advisor.py`, the one `scripts/check_advice.py` uses, and shows a warning that lists every checked figure not found in the evidence. A figure is checked when it has a decimal point, a thousands comma, CAD or $ in front, or %, percent, kg or kilograms behind, or is a whole number of three or more digits other than a year from 2000 to 2099. Whole numbers of one or two digits are not checked. The evidence itself is in an expander above the chat. A question is at most 500 characters, and one that has the start of an Anthropic API key, or a name such as `DB_PASSWORD` followed by `=`, is refused before any call. This check misses other keys and passwords, so never type one. A browser session can send 12 questions, and a question that fails still counts. Wait for each answer: a question sent while another is still being answered starts a second call, both count, and the earlier answer appears when the page is next drawn. A reload starts a new session, so the access code and a spend limit set in the Claude Console are the real cost controls.

`scripts/set_secrets.py` stores the secrets. Run it yourself in a terminal, with no arguments:

```powershell
.\.venv\Scripts\python.exe -B scripts/set_secrets.py
```

It asks four numbered questions with hidden input: the API key, an access code you make up, whether to change the database password on the server, and the database password to store on this computer. Wait for each question, then paste or type one value. Press Enter to skip a numbered question. Before the last YES, Ctrl+C leaves without saving anything. You do not see what you type or paste, so after each answer a line says it was received or left empty, or why it was not used. It never shows the answer. A wrong answer, such as an API key typed as a password, is thrown away and the question is asked again. Keys still waiting from an earlier paste are thrown away before each question and at the end. If you type CHANGE at question 3, it asks for the current database password once and the new one twice, and question 4 is skipped. After YES it changes the password on the server and tests the new one before it writes any file. It writes the values to the ignored `.env` and `.streamlit/secrets.toml` only after YES. Other settings in those files are kept. It first confirms with `git check-ignore` that both files are ignored and stops if they are not. It never prints a value. Set `ADVISOR_MODEL` by hand if you need it. For the deployed app, paste only the five `DB_` settings into its Streamlit Secrets yourself. The API key and the access code there would also turn chat on for anyone with the code, so add them only if the team wants that and the key has a spend limit. The owner added both to the live app on December 3. Never put a key, a code or a password in a command line, a chat message or a tracked file.

The tests in `tests/test_advisor_app.py` replace MySQL and the anthropic package with fakes, so they need no key, no database and no network. They do not make a live Claude call. One live answer, sent on November 30, and its checks are kept in `work/live-chat-evidence.json`.

## Pages and submission

Pages already serves `/docs` from `main`. A push to `main` updates the [live dashboard](https://blueskyhuynhhuynh-boop.github.io/meridian-foam-dashboard/). After a push, check both GitHub Actions runs, then run `node tests/browser.mjs --live`. The push updates the Streamlit app too, so also check that its first page still says "MySQL synthetic rows: 864". The submission receipt status is in HANDOFF.md (row P44).
