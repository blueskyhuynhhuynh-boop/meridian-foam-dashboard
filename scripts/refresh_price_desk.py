"""Validate a generated ledger, write a SQLite snapshot and activate dashboard JSON."""
from contextlib import closing
import argparse
import csv
import hashlib
import json
import re
import sqlite3
import sys
from collections import defaultdict
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path
from statistics import mean
from uuid import uuid4

from generate_data import COLUMNS, PRODUCTS, ROOT

# The team's limit for a price typed far too high: a price per kg never has more than six figures in Vietnamese dong (999,999).
# Vietcombank's transfer rate on 2026-12-02 (18,011.66 dong per CAD) makes that CAD 55.52. Through the US dollar (Bank of Canada
# on 2026-12-01: 1.4265 CAD; Vietcombank: 25,920 dong) it is CAD 55.03. Rounded down to CAD 55, it stays below 999,999 dong.
MAX_PRICE_CAD_KG = Decimal("55")


def clean(path):
    rows, rejects, seen = [], [], {}
    with path.open(encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        if tuple(reader.fieldnames or ()) != COLUMNS:
            raise ValueError("Unrecognized sales columns")
        for row in reader:
            line = reader.line_num
            if set(row) != set(COLUMNS) or not all(row.values()):
                rejects.append((line, "Missing or extra field"))
                continue
            key, month, product, customer, *values = (row[c] for c in COLUMNS)
            if (product not in PRODUCTS or not re.fullmatch(r"C\d{3}", customer)
                    or not re.fullmatch(r"20\d{2}-(0[1-9]|1[0-2])", month)
                    or not re.fullmatch(r"[A-Za-z0-9-]{1,80}", key)):
                raise ValueError(f"Unexpected identifier at line {line}")
            if key in seen:
                if row != seen[key]:
                    raise ValueError(f"Conflicting duplicate at line {line}")
                rejects.append((line, "Exact duplicate"))
                continue
            try:
                kg, price, cost, fixed = map(Decimal, values)
                valid = all(x.is_finite() and 0 < x < 10**9 for x in (kg, price, cost, fixed))
            except InvalidOperation:
                valid = False
            if not valid:
                rejects.append((line, "Invalid quantity, price or cost"))
                continue
            if price > MAX_PRICE_CAD_KG:
                rejects.append((line, f"Price above CAD {MAX_PRICE_CAD_KG} per kg"))
                continue
            seen[key] = row
            rows.append((key, month, product, customer, kg, price, cost, fixed))
        # A quote that is not closed joins lines together, and good rows would disappear inside one cell.
        f.seek(0)
        if len(rows) + len(rejects) != sum(bool(line.strip("\r\n")) for line in f) - 1:
            raise ValueError("A cell has a line break, or a quote is not closed")
    if not rows or len(rejects) * 20 > len(rows):
        raise ValueError(f"{len(rows)} usable rows and {len(rejects)} rejected rows. At least one usable row is needed, and "
                         "rejected rows can be at most five percent of usable rows")
    return rows, rejects


def forecast(series):
    # Seasonal lag plus an OLS intercept, fitted only to the training years.
    train = series[:30]
    drift = mean(train[i] - train[i-12] for i in range(12, len(train)))
    observed = series[30:]
    seasonal = [series[i-12] for i in range(30, 36)]
    baseline_error = [abs(y-x) for y,x in zip(observed, seasonal)]
    regression_error = [abs(y-max(0,x+drift)) for y,x in zip(observed, seasonal)]
    return drift, baseline_error, regression_error


def summarize(rows):
    groups = defaultdict(list)
    fixed = defaultdict(set)
    for _, month, product, _, kg, price, cost, overhead in rows:
        groups[month, product].append((kg, price, cost))
        fixed[month].add(overhead)
    months = sorted(fixed)
    periods = [int(m[:4])*12+int(m[5:]) for m in months]
    if len(months)!=36 or periods != list(range(periods[0],periods[0]+36)):
        raise ValueError("Require exactly 36 consecutive months")
    if any(len(x)!=1 for x in fixed.values()) or len(groups)!=36*len(PRODUCTS):
        raise ValueError("Require a single company fixed cost and sales for every product each month")
    configs, errors = [], [[], []]
    for code, (name, _, _, response, _) in PRODUCTS.items():
        series = [float(sum(g[0] for g in groups[m,code])) for m in months]
        drift, baseline, regression = forecast(series)
        errors[0].extend(baseline)
        errors[1].extend(regression)
        last = groups[months[-1],code]
        mass = sum(x[0] for x in last)
        price = sum(q*p for q,p,c in last)/mass
        cost = sum(q*c for q,p,c in last)/mass
        configs.append((code,name,series[-12],drift,price,cost,response))
    scores = list(map(mean, errors))
    selected = "Seasonal regression" if scores[1]<=scores[0] else "Seasonal baseline"
    year,month = map(int,months[-1].split("-"))
    next_month = f"{year+(month==12)}-{month%12+1:02}"
    return {
        "asOf": months[-1], "forecastMonth": next_month,
        "fixedCost": float(next(iter(fixed[months[-1]]))),
        "forecast": {"selected":selected,"start":months[30],"end":months[-1],
                     "baselineMae":scores[0],"regressionMae":scores[1]},
        "products":[dict(code=k,name=n,volume=round(max(0,q+(d if selected=="Seasonal regression" else 0)),2),
                         price=float(p.quantize(Decimal(".01"))),cost=float(c.quantize(Decimal(".01"))),
                         response=e) for k,n,q,d,p,c,e in configs],
    }


def refresh(source, root=ROOT):
    run = root/"work/runs"/(datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S")+"-"+uuid4().hex[:8])
    run.mkdir(parents=True)
    log = run/"run.json"
    evidence = {"input":source.name,"status":"FAIL"}
    steps = []

    def done(step, result):
        # One finished step for run.json: when it finished, what it was and what it gave.
        steps.append({"finishedUtc":datetime.now(timezone.utc).isoformat(timespec="milliseconds"),"step":step,"result":result})

    temporary = None
    try:
        raw_hash = hashlib.sha256(source.read_bytes()).hexdigest()
        evidence["sha256"] = raw_hash
        done("Read the raw file", "Saved its SHA-256")
        rows, rejects = clean(source)
        evidence.update(accepted=len(rows), rejected=len(rejects))
        done("Clean the rows", f"{len(rows)} accepted, {len(rejects)} rejected")
        with (run/"rejections.csv").open("w",newline="",encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(("line","reason"))
            writer.writerows(rejects)
        done("Save the rejected rows", f"{len(rejects)} rows in rejections.csv")
        payload = summarize(rows)
        payload["runId"] = run.name
        scores = payload["forecast"]
        done("Compare the forecasts", f"{scores['selected']} selected. Average errors: baseline {scores['baselineMae']:.2f} kg, "
             f"regression {scores['regressionMae']:.2f} kg")
        db = run/"price-desk.sqlite"
        with closing(sqlite3.connect(db)) as connection, connection:
            connection.execute("CREATE TABLE sales (id TEXT PRIMARY KEY, month TEXT, product TEXT, customer TEXT, kg TEXT, price TEXT, cost TEXT, fixed TEXT)")
            connection.executemany("INSERT INTO sales VALUES (?,?,?,?,?,?,?,?)",
                [(*r[:4],*(str(x) for x in r[4:])) for r in rows])
            connection.execute("CREATE TABLE dashboard (payload TEXT NOT NULL)")
            connection.execute("INSERT INTO dashboard VALUES (?)",(json.dumps(payload),))
            if connection.execute("SELECT COUNT(*) FROM sales").fetchone()[0] != len(rows):
                raise ValueError("SQLite row count mismatch")
        done("Save the rows in SQLite", f"{len(rows)} rows in price-desk.sqlite")
        if hashlib.sha256(source.read_bytes()).hexdigest()!=raw_hash:
            raise ValueError("Raw input changed during refresh")
        done("Check the raw file again", "Its SHA-256 has not changed")
        encoded = json.dumps(payload,indent=2,allow_nan=False)+"\n"
        (run/"dashboard.json").write_text(encoded,encoding="utf-8")
        done("Save the dashboard data", "dashboard.json in this run's folder")
        active = root/"docs/data.json"
        active.parent.mkdir(parents=True,exist_ok=True)
        temporary = active.with_name(run.name+".tmp")
        temporary.write_text(encoded,encoding="utf-8")
        temporary.replace(active)
        done("Update the dashboard", "docs/data.json now has this run's data. The reviewer has not checked it yet")
        evidence.update(status="PASS",forecast=payload["forecast"])
        return run
    except (ValueError, OSError, ArithmeticError, csv.Error, sqlite3.Error) as exc:
        evidence["error"] = str(exc)
        raise
    finally:
        if temporary is not None and temporary.exists():
            temporary.unlink()
        evidence["steps"] = steps
        log.write_text(json.dumps(evidence,indent=2)+"\n",encoding="utf-8")


if __name__ == "__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("sales_file",type=Path)
    args=cli.parse_args()
    try:
        if args.sales_file.resolve().parent != ROOT/"data/raw":
            raise ValueError("The sales file must be directly in data/raw")
        print(refresh(args.sales_file).relative_to(ROOT))
    except (ValueError, OSError, ArithmeticError, csv.Error, sqlite3.Error) as exc:
        print(f"Refresh stopped: {exc}",file=sys.stderr)
        sys.exit(1)
