# Optional Streamlit and MySQL bonus

The Streamlit app reads the SHA-256-addressed snapshot matching `docs/data.json` from MySQL and verifies the generated sales count. The snapshot ID is taken from the file with Unix line endings, so a Windows checkout that loads the database and the Linux deployment that reads it agree. The static dashboard and Streamlit use the same pricing contract, checked by comparing Python against the browser scenarios.

## Verified local commands

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -B -m unittest discover -s tests -v
```

The app test patches the database read. The loader tests use mocked connections. Live connection, DDL, seed, and grader access are separate checks.

## Assigned database, after password rotation

Set all five variables in the ignored `.env` or trusted process environment. Never enter any password into the command line. At deployment, set the same variables through Streamlit Secrets. Both tracked example files contain placeholders only. Preserve TLS identity verification. If certificate verification fails, obtain the instructor's certificate chain and verify the configured hostname before retrying.

```powershell
.\.venv\Scripts\python.exe -B -m bonus.load_mysql
.\.venv\Scripts\python.exe -B -m bonus.load_mysql --apply
.\.venv\Scripts\python.exe -m streamlit run bonus/app.py
```

Inspect first. This reads database identity and existing table definitions for the two project-owned tables. The additive SQL is in `schema.sql`. The write command takes a server advisory lock, validates any matching table definitions, creates missing project tables, inserts one immutable snapshot with its generated sales, compares every staged sales row with the local SQLite source, and commits. Identical retries verify and keep existing rows. Conflicts fail rather than overwrite. The loader uses one connection. The Streamlit process serializes cold reads and caches results for 60 seconds, then closes the connection after each fetch. Coordinate the combined ten-connection limit with the teammate.

On the verified destination app in Streamlit Community Cloud, use the confirmed repository and branch with main file `bonus/app.py` and the root requirements file. With rotated values in Secrets, verify the deployed app says it read 864 synthetic MySQL sales rows, then compare baseline, combined scenario, and reset with `work/ACCEPTANCE.md`. Check grader access in the required sharing mode. Record the app URL only after it is observed.

## Pages and submission

The proposed Pages source is `/docs` on the verified class branch. After confirming the course destination, use ordinary `git push -u origin <verified-branch>`. Watch the resulting check with `gh run watch <actual-run-id> --exit-status --repo <verified-repo>`. In repository Settings > Pages, select the verified branch and `/docs` if course policies permit it. Verify the actual live URL in a clean browser. The main deliverable deadline and receipt status are in HANDOFF.md.
