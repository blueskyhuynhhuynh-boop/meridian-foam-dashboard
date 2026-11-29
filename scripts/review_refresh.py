"""Independently check the active synthetic SQLite snapshot and base case."""
import hashlib
import json
import sqlite3
from contextlib import closing
from decimal import Decimal
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]
dashboard = ROOT / "docs/data.json"
active = json.loads(dashboard.read_text(encoding="utf-8"), parse_float=Decimal)
run_id = active["runId"]
if not re.fullmatch(r"\d{8}T\d{6}-[a-f\d]{8}", run_id):
    raise ValueError("Invalid run ID")
folder = ROOT / "work/runs" / run_id
log = json.loads((folder / "run.json").read_text(encoding="utf-8"))
raw = ROOT / "data/raw" / Path(log["input"]).name
snapshot = folder / "price-desk.sqlite"
with closing(sqlite3.connect(snapshot.as_uri() + "?mode=ro", uri=True)) as db:
    rows = db.execute("SELECT COUNT(*) FROM sales").fetchone()[0]
    stored = json.loads(db.execute("SELECT payload FROM dashboard").fetchone()[0], parse_float=Decimal)
assert stored == active
assert log["status"] == "PASS" and log["accepted"] == rows and log["rejected"] == 3
assert hashlib.sha256(raw.read_bytes()).hexdigest() == log["sha256"]
assert (folder / "dashboard.json").read_bytes() == dashboard.read_bytes()
revenue = sum(p["volume"] * p["price"] for p in active["products"])
variable = sum(p["volume"] * p["cost"] for p in active["products"])
profit = revenue - variable - active["fixedCost"]
print(f"PASS {run_id} SQLite rows {rows}; rejected {log['rejected']}")
print(f"Baseline revenue CAD {revenue:.2f}; profit CAD {profit:.2f}")
