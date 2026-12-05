"""Build and verify the local synthetic coursework ZIP from explicit paths."""
import hashlib
import json
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

ROOT = Path(__file__).resolve().parents[1]
RUN_IDS = ("20261129T225908-a40ec87f", "20261129T225909-1d57cae2", "20261129T230224-0162556f",
           "20261202T195717-42328562", "20261202T201327-775d27ea")
PROJECT_FILES = (
    ".gitattributes", ".gitignore", ".mcp.json", ".env.example",
    ".streamlit/secrets.toml.example", "requirements.txt", "bonus/README.md",
    "bonus/app.py", "bonus/pricing.py", "bonus/mysql_store.py", "bonus/load_mysql.py", "bonus/schema.sql", "bonus/class-db-ca.pem", ".claude/agents/pricing-reviewer.md",
    ".claude/commands/refresh-price-desk.md", ".github/workflows/check.yml",
    "HANDOFF.md", "PROJECT_SPEC.md", "README.md",
    "docs/index.html", "docs/app.mjs", "docs/pricing.mjs", "docs/style.css", "docs/charts.mjs", "tests/executive.mjs", "docs/data.json",
    "scripts/generate_data.py", "scripts/refresh_price_desk.py", "scripts/review_refresh.py",
    "scripts/check_dashboard_mcp.py", "scripts/build_report.py", "scripts/package_submission.py",
    "tests/test_refresh.py", "tests/test_review.py", "tests/test_bonus.py", "tests/scenarios.mjs", "tests/browser.mjs",
    # A raw file with a planted instruction, for testing the agents.
    "data/raw/planted-instruction.csv",
    "work/ACCEPTANCE.md", "work/PRESENTATION.md", "work/design-comparison.xlsx", "work/mcp-evidence.json",
    "work/mcp-dashboard.png", "work/pages-verification.json", "work/streamlit-verification.json", "work/streamlit-live.png", "work/diagram.png",
    "work/leadership-view-practice.png",
    # Pricing advisor add-on.
    ".claude/agents/price-advisor.md", ".claude/commands/ask-advisor.md",
    "bonus/advisor.py", "bonus/advisor_persona.md", "bonus/advisor_chat.py", "bonus/pages/1_Advisor.py",
    "bonus/dana.py", "bonus/dana_persona.md", "bonus/pages/2_Ask_Dana.py",
    "scripts/ask_advisor.py", "scripts/check_advice.py", "scripts/set_secrets.py",
    "tests/test_advisor.py", "tests/test_advisor_app.py", "tests/test_dana.py", "tests/test_no_secrets.py",
    "tests/test_set_secrets.py",
    "work/ADVISOR_DECISIONS.md", "work/ADVISOR_SPEC.md", "work/advisor-run-evidence.json", "work/live-chat-evidence.json",
    # The first live /ask-advisor run, kept as evidence.
    *(f"work/runs/advisor-20261130T232336-b7060c60/{name}" for name in ("evidence.json", "request.json", "answer.md", "review.json")),
)


def files_for_submission():
    files = [ROOT / path for path in PROJECT_FILES]
    if (ROOT/"work/claude-run-evidence.json").is_file():
        files.append(ROOT/"work/claude-run-evidence.json")
    for run_id in RUN_IDS:
        folder = ROOT/"work/runs"/run_id
        log = json.loads((folder/"run.json").read_text(encoding="utf-8"))
        raw = ROOT/"data/raw"/Path(log["input"]).name
        assert hashlib.sha256(raw.read_bytes()).hexdigest() == log["sha256"]
        files.extend((raw,folder/"run.json"))
        if log["status"] == "PASS":
            files.extend(folder/name for name in (
                "dashboard.json", "dashboard.png", "price-desk.sqlite", "rejections.csv",
            ))
    active_id = json.loads((ROOT/"docs/data.json").read_text(encoding="utf-8"))["runId"]
    if active_id not in RUN_IDS:
        import re
        if not re.fullmatch(r"\d{8}T\d{6}-[a-f\d]{8}",active_id):
            raise ValueError("Invalid active run ID")
        folder = ROOT/"work/runs"/active_id
        assert (folder/"dashboard.json").read_bytes() == (ROOT/"docs/data.json").read_bytes()
        files.extend(folder/name for name in ("run.json","dashboard.json","dashboard.png","price-desk.sqlite","rejections.csv"))
    return sorted(set(files))


def main():
    files = files_for_submission()
    target = ROOT/"delivery/Meridian_Foam_Co_project.zip"
    target.parent.mkdir(exist_ok=True)
    scratch = target.with_suffix(".tmp")
    archive_names = [p.relative_to(ROOT).as_posix() for p in files]
    try:
        with ZipFile(scratch,"w",ZIP_DEFLATED) as archive:
            for file,name in zip(files,archive_names):
                if file.resolve() != file or not file.is_file():
                    raise ValueError(f"Unexpected archive source {name}")
                archive.write(file,name)
        with ZipFile(scratch) as archive:
            assert archive.testzip() is None
            assert archive.namelist() == archive_names
        scratch.replace(target)
    finally:
        scratch.unlink(missing_ok=True)
    print(f"Verified {len(files)} files in {target.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
