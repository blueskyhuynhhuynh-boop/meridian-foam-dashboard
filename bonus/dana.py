"""Dana's evidence for the Ask Dana chat: what this project's own synthetic data says, computed by code.

The chat model only explains this document. Every figure comes from the cleaned sales rows, the active dashboard
export and its run log, written with the same {"exact", "display"} pairs as bonus/advisor.py, so the same number
check (bonus.advisor.unsupported_numbers) works on Dana's answers. Customers appear only as their synthetic codes.
"""
import csv
from decimal import Decimal
import json
from pathlib import Path
import re

from bonus.advisor import MONTH, RATE_NOTE, RUN, displays, month, month_index, number, quoted, read_products, show
from bonus.pricing import project

ROOT = Path(__file__).resolve().parents[1]
ENGINE = "dana-1"
PERSONA = ROOT/"bonus/dana_persona.md"
CUSTOMER = re.compile(r"C\d{3}")                                  # synthetic customer codes: a name never gets in
SCENARIOS = (                                                    # the five scenarios of work/ACCEPTANCE.md
    ("Blocks +0.25", {"BLK": Decimal("0.25")}),
    ("Sheets +0.30", {"SHT": Decimal("0.30")}),
    ("Both increases", {"BLK": Decimal("0.25"), "SHT": Decimal("0.30")}),
    ("Packaging -0.20", {"PKG": Decimal("-0.20")}),
    ("Reset", {}),
)
DANA_LIMITS = (                                                  # the advisor's limits, without the two about its ranking
    "The data is synthetic and describes a fictional company.",
    "Response rates are illustrative assumptions, not measured customer behaviour.",
    "In the scenarios, unit costs and the prices of the products that do not change are held constant.",
    "Capacity, competitors, contracts and freight are not modelled.",
    "Monthly fixed cost is deducted once for the company.",
    "Dana knows only this project's synthetic data. Competitors, real companies, news and months after the data date "
    "are not in it.",
)


def cells(rows):
    """The cleaned sales rows as (month index, product, customer, kg, price, cost), or a ValueError for a bad row."""
    found = []
    for row in rows:
        _, when, code, customer, kg, price, cost, _ = row
        values = [number(value) for value in (kg, price, cost)]
        if not (isinstance(when, str) and MONTH.fullmatch(when)) or not CUSTOMER.fullmatch(str(customer)) or None in values:
            raise ValueError("A sales row has an unexpected month, customer code or number.")
        found.append((month_index(when), str(code), str(customer), *values))
    if not found:
        raise ValueError("There are no sales rows.")
    return found


def totals(group):
    """kg, revenue and contribution of some rows, with the kg-weighted average price."""
    kg = sum((row[3] for row in group), Decimal(0))
    revenue = sum((row[3]*row[4] for row in group), Decimal(0))
    contribution = sum((row[3]*(row[4]-row[5]) for row in group), Decimal(0))
    entry = {"kg": show(kg, "kg"), "revenue": show(revenue, "money"), "contribution": show(contribution, "money")}
    if kg:
        entry["averagePrice"] = show(revenue/kg, "price")
    return entry


def raw(group):
    """Exact kg and revenue of some rows."""
    return sum((row[3] for row in group), Decimal(0)), sum((row[3]*row[4] for row in group), Decimal(0))


def pair(group):
    """kg and revenue of some rows, as the evidence writes them."""
    kg, revenue = raw(group)
    return {"kg": show(kg, "kg"), "revenue": show(revenue, "money")}


def years(sales, products):
    """Each calendar year: every product and the company.

    A year with all 12 months also gets its change in kg and revenue from the year before, if that year has all 12 too.
    A part of a year is never compared with a whole one.
    """
    section, before = [], {}
    for when in sorted({index//12 for index, *_ in sales}):
        rows = [row for row in sales if row[0]//12 == when]
        entry = {"year": str(when), "company": totals(rows), "products": []}
        groups = [("company", entry["company"], rows)]
        for p in products:
            mine = [row for row in rows if row[1] == p["code"]]
            entry["products"].append({"code": p["code"], "name": p["name"], **totals(mine)})
            groups.append((p["code"], entry["products"][-1], mine))
        for key, item, group in groups:
            kg, revenue = raw(group)
            full = len({row[0] for row in group}) == 12
            earlier = before.get((key, when-1))                      # only a full year is kept, so only a full one is found
            if full and earlier and earlier[0] and earlier[1]:
                item["kgChange"] = show(100*(kg/earlier[0]-1), "percent", True)
                item["revenueChange"] = show(100*(revenue/earlier[1]-1), "percent", True)
            if full:
                before[(key, when)] = (kg, revenue)
        section.append(entry)
    return section


def by_month(group):
    """Every month's kg, revenue and average price, and the months with the highest and the lowest revenue."""
    sums = {}
    for row in group:
        cell = sums.setdefault(row[0], [Decimal(0), Decimal(0)])
        cell[0], cell[1] = cell[0]+row[3], cell[1]+row[3]*row[4]
    series = [(index, *sums[index]) for index in sorted(sums)]
    section = {"months": [{"month": month(index), "kg": show(kg, "kg"), "revenue": show(revenue, "money"),
                           **({"averagePrice": show(revenue/kg, "price")} if kg else {})} for index, kg, revenue in series]}
    if series:                                                   # no rows: no best or worst month
        best, worst = max(series, key=lambda one: one[2]), min(series, key=lambda one: one[2])     # the earliest month on a tie
        section["bestMonth"] = {"month": month(best[0]), "revenue": show(best[2], "money")}
        section["worstMonth"] = {"month": month(worst[0]), "revenue": show(worst[2], "money")}
    return section


def months(sales, products):
    """Each product's kg, revenue and average price in every month of the data, with its best and worst month."""
    return [{"code": p["code"], "name": p["name"], **by_month([row for row in sales if row[1] == p["code"]])} for p in products]


def customers(sales, products, end):
    """Each customer code: kg and revenue by product and in total, over the last 12 months and over all months.

    Customers are also ranked by their revenue in the last 12 months, with that revenue as a share of the company's.
    """
    recent = [row for row in sales if row[0] > end-12]
    company, section = raw(recent)[1], []
    for code in sorted({row[2] for row in sales}):
        mine, lately = [row for row in sales if row[2] == code], [row for row in recent if row[2] == code]
        entry = {"customer": code, "last12Months": pair(lately), "allMonths": pair(mine), "products": []}
        if company:
            entry["shareOfRevenueLast12Months"] = show(100*raw(lately)[1]/company, "percent")
        for p in products:
            bought = [row for row in mine if row[1] == p["code"]]
            if bought:
                entry["products"].append({"code": p["code"], "name": p["name"],
                                          "last12Months": pair([row for row in lately if row[1] == p["code"]]),
                                          "allMonths": pair(bought)})
        section.append((raw(lately)[1], entry))
    for position, (_, entry) in enumerate(sorted(section, key=lambda one: (-one[0], one[1]["customer"])), 1):
        entry["rankByRevenueLast12Months"] = position            # 1 is the biggest customer
    return [entry for _, entry in section]


def top_customers(sales, products, end, count=3):
    """For each product, the customers with the most revenue in the last 12 months, biggest first."""
    section = []
    for p in products:
        sums = {}
        for row in sales:
            if row[1] == p["code"] and row[0] > end-12:
                sums.setdefault(row[2], []).append(row)
        ranked = sorted(sums, key=lambda code: (-raw(sums[code])[1], code))[:count]
        section.append({"code": p["code"], "name": p["name"],
                        "customers": [{"customer": code, **pair(sums[code])} for code in ranked]})
    return section


def dashboard(payload, products):
    """The dashboard's starting month and the five tested price scenarios, with bonus/pricing.py."""
    fixed = number(payload.get("fixedCost"))
    base = project(payload["products"], fixed)
    names = {p["code"]: p["name"] for p in products}
    scenarios = []
    prices = {p["code"]: Decimal(str(p["price"])) for p in payload["products"]}
    for label, steps in SCENARIOS:
        if not set(steps) <= set(prices):                        # a scenario for a product this data does not have
            continue
        changes = {code: prices[code] + step for code, step in steps.items()}
        result = project(payload["products"], fixed, changes)
        lines = {line["code"]: line for line in result["lines"]}
        scenarios.append({
            "label": label, "kg": show(result["volume"], "kg"), "revenue": show(result["revenue"], "money"),
            "profit": show(result["profit"], "money"), "kgChange": show(result["volume"]-base["volume"], "kg", True),
            "revenueChange": show(result["revenue"]-base["revenue"], "money", True),
            "profitChange": show(result["profit"]-base["profit"], "money", True),
            "changes": [{"code": code, "name": names[code], "priceChange": show(step, "price", True),
                         "newPrice": show(changes[code], "price"),
                         "kgChange": show(lines[code]["quantity"]-next(p["volume"] for p in products if p["code"] == code),
                                          "kg", True),
                         "lossLimit": None if lines[code]["lossLimit"] is None else show(lines[code]["lossLimit"], "kg")}
                        for code, step in steps.items()]})
    return {"baseline": {"kg": show(base["volume"], "kg"), "revenue": show(base["revenue"], "money"),
                         "profit": show(base["profit"], "money"), "fixedCost": show(fixed, "money")},
            "scenarios": scenarios,
            "note": "Projections for the forecast month. Customer response is an assumption, not a measurement."}


def data_quality(payload, root):
    """The raw rows the active run kept and rejected, from its run log."""
    folder = root/"work/runs"/str(payload.get("runId"))
    try:
        log = json.loads((folder/"run.json").read_text(encoding="utf-8"))
        with (folder/"rejections.csv").open(encoding="utf-8", newline="") as source:
            rejected = [(row["line"], row["reason"]) for row in csv.DictReader(source)]
    except (OSError, ValueError, KeyError):
        return {"available": False, "note": "The run log of the active data is not available."}
    return {"available": True, "rawFile": Path(str(log.get("input"))).name,
            "accepted": {"exact": str(log.get("accepted")), "display": str(log.get("accepted"))},
            "rejected": {"exact": str(log.get("rejected")), "display": str(log.get("rejected"))},
            "rejectedRows": [{"line": {"exact": line, "display": line}, "reason": reason} for line, reason in rejected]}


def build_dana_evidence(payload, rows, root=ROOT):
    """Return Dana's evidence document and the numbers an answer may quote."""
    if not all(isinstance(payload.get(key), str) and MONTH.fullmatch(payload[key]) for key in ("asOf", "forecastMonth")):
        raise ValueError("The dashboard export has no valid data date or forecast month.")
    run_id = payload.get("runId")
    if run_id is not None and not (isinstance(run_id, str) and RUN.fullmatch(run_id)):
        raise ValueError("The dashboard export has an invalid run ID.")
    products = read_products(payload)
    if any(p["missing"] for p in products):
        raise ValueError("A product in the dashboard export is missing inputs.")
    sales, end = cells(rows), month_index(payload["asOf"])
    info = payload.get("forecast") if isinstance(payload.get("forecast"), dict) else {}
    evidence = {
        "meta": {"engine": ENGINE, "runId": run_id, "dataDate": month(end), "firstMonth": month(min(r[0] for r in sales)),
                 "forecastMonth": month(month_index(payload["forecastMonth"])),
                 "salesRows": {"exact": str(len(sales)), "display": str(len(sales))},
                 "customers": len({r[2] for r in sales}), "responseRate": RATE_NOTE},
        "products": [{"code": p["code"], "name": p["name"], "price": show(p["price"], "price"),
                      "unitCost": show(p["cost"], "price"), "margin": show(p["price"]-p["cost"], "price"),
                      "responseRate": show(p["response"], "rate"), "forecast": show(p["volume"], "kg")} for p in products],
        "years": years(sales, products),
        "months": months(sales, products),
        "companyMonths": by_month(sales),
        "customers": customers(sales, products, end),
        "topCustomers": top_customers(sales, products, end),
        "dashboard": dashboard(payload, products),
        "forecast": {"selected": info.get("selected"),
                     "testMonths": [month(month_index(info[key])) for key in ("start", "end")
                                    if isinstance(info.get(key), str) and MONTH.fullmatch(info[key])],
                     "errors": {name: show(Decimal(str(info[key])), "kg") for name, key in
                                (("Seasonal baseline", "baselineMae"), ("Seasonal regression", "regressionMae"))
                                if number(info.get(key)) is not None}},
        "dataQuality": data_quality(payload, root),
        "limits": list(DANA_LIMITS),
    }
    fixed_text = [label for label, _ in SCENARIOS] + [RATE_NOTE, *DANA_LIMITS]
    evidence["allowedNumbers"] = sorted(set(displays(evidence)) | {token for text in fixed_text for token, _ in quoted(text)})
    return evidence
