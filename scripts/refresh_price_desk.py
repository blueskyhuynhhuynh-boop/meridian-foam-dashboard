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
            seen[key] = row
            rows.append((key, month, product, customer, kg, price, cost, fixed))
    if not rows or len(rejects) * 20 > len(rows):
        raise ValueError("No usable data or reject count exceeds five percent")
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
    temporary = None
    try:
        raw_hash = hashlib.sha256(source.read_bytes()).hexdigest()
        evidence["sha256"] = raw_hash
        rows, rejects = clean(source)
        evidence.update(accepted=len(rows), rejected=len(rejects))
        with (run/"rejections.csv").open("w",newline="",encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(("line","reason"))
            writer.writerows(rejects)
        payload = summarize(rows)
        payload["runId"] = run.name
        db = run/"price-desk.sqlite"
        with closing(sqlite3.connect(db)) as connection, connection:
            connection.execute("CREATE TABLE sales (id TEXT PRIMARY KEY, month TEXT, product TEXT, customer TEXT, kg TEXT, price TEXT, cost TEXT, fixed TEXT)")
            connection.executemany("INSERT INTO sales VALUES (?,?,?,?,?,?,?,?)",
                [(*r[:4],*(str(x) for x in r[4:])) for r in rows])
            connection.execute("CREATE TABLE dashboard (payload TEXT NOT NULL)")
            connection.execute("INSERT INTO dashboard VALUES (?)",(json.dumps(payload),))
            if connection.execute("SELECT COUNT(*) FROM sales").fetchone()[0] != len(rows):
                raise ValueError("SQLite row count mismatch")
        if hashlib.sha256(source.read_bytes()).hexdigest()!=raw_hash:
            raise ValueError("Raw input changed during refresh")
        encoded = json.dumps(payload,indent=2,allow_nan=False)+"\n"
        (run/"dashboard.json").write_text(encoded,encoding="utf-8")
        active = root/"docs/data.json"
        active.parent.mkdir(parents=True,exist_ok=True)
        temporary = active.with_name(run.name+".tmp")
        temporary.write_text(encoded,encoding="utf-8")
        temporary.replace(active)
        evidence.update(status="PASS",forecast=payload["forecast"])
        return run
    except (ValueError, OSError, sqlite3.Error) as exc:
        evidence["error"] = str(exc)
        raise
    finally:
        if temporary is not None and temporary.exists():
            temporary.unlink()
        log.write_text(json.dumps(evidence,indent=2)+"\n",encoding="utf-8")


if __name__ == "__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("sales_file",type=Path)
    args=cli.parse_args()
    try:
        print(refresh(args.sales_file).relative_to(ROOT))
    except (ValueError, OSError, sqlite3.Error) as exc:
        print(f"Refresh stopped: {exc}",file=sys.stderr)
        sys.exit(1)
