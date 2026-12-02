"""Check the active run independently: the raw file, the SQLite rows and the figures the dashboard starts from.

It only reads files. It shares no code with refresh_price_desk.py, but it follows the same rules, so a mistake in a shared rule
would pass in both. It does not check the product names or response rates, which come from generate_data.py and not from the
sales rows. It also does not check the line numbers and reasons in rejections.csv, or the forecast and steps in run.json.
"""
import csv
import hashlib
import io
import json
import re
import sqlite3
import sys
from collections import Counter
from contextlib import closing
from decimal import Decimal, InvalidOperation
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NUMBERS = {"kg": "kg", "price": "price_cad_kg", "cost": "cost_cad_kg", "fixed": "fixed_cad"}  # name in SQLite: name in the raw file
ROUNDED = Decimal("0.005001")                                    # a figure rounded to two decimals moves by at most 0.005
CLOSE = Decimal("0.000001")                                      # the refresh uses floats, which differ in the last digits
MAX_PRICE = Decimal("55")                                        # the team's price limit in CAD per kg, as in the refresh


class ReviewFailed(Exception):
    """One check did not pass. The message says which one."""


def check(passed, message):
    if not passed:
        raise ReviewFailed(message)


def read(path, root):
    """The contents of one project file."""
    check(path.is_file(), f"{path.relative_to(root).as_posix()} is missing.")
    return path.read_bytes()


def table(contents):
    """The rows of a CSV file."""
    return list(csv.DictReader(io.StringIO(contents.decode("utf-8-sig"), newline="")))


def usable(original):
    """True if a raw row has every cell, no extra ones, four numbers above zero and below a billion, and a price of at most
    CAD 55 per kg."""
    try:
        return (None not in original and all(original.values())
                and all(0 < Decimal(original[column]) < 10**9 for column in NUMBERS.values())
                and Decimal(original["price_cad_kg"]) <= MAX_PRICE)
    except InvalidOperation:                                     # a cell that is not a number
        return False


def same(stored, original):
    """True if one SQLite row has the same text and numbers as one usable row of the raw file."""
    return (all(stored[name] == original[name] for name in ("month", "product", "customer"))
            and all(Decimal(stored[name]) == Decimal(original[column]) for name, column in NUMBERS.items()))


def recalculate(rows):
    """Work out the dashboard's starting figures again, using only the SQLite rows."""
    kg, sales, costs = Counter(), Counter(), Counter()           # totals for each month and product
    for row in rows:
        key, amount = (row["month"], row["product"]), Decimal(row["kg"])
        kg[key] += amount
        sales[key] += amount*Decimal(row["price"])
        costs[key] += amount*Decimal(row["cost"])
    months, codes = sorted({month for month, _ in kg}), sorted({code for _, code in kg})
    check(len(months) == 36, f"SQLite has {len(months)} months of sales, not 36.")
    check(all(later == f"{int(month[:4])+1}{month[4:]}" for month, later in zip(months, months[12:])),
          "The 36 months in SQLite are not in a row.")
    check(len(kg) == 36*len(codes), "SQLite does not have sales for every product in every month.")
    last = months[-1]
    fixed = {Decimal(row["fixed"]) for row in rows if row["month"] == last}
    check(len(fixed) == 1, f"SQLite has {len(fixed)} different fixed costs for {last}, not one.")
    change, baseline, regression = {}, [], []
    for code in codes:
        sold = [kg[month, code] for month in months]
        # The average change from the same month a year earlier: months 13 to 30 minus months 1 to 18.
        # Months 31 to 36 test both forecasts. Their months a year earlier are months 19 to 24.
        change[code] = (sum(sold[12:30])-sum(sold[:18]))/18
        for actual, year_before in zip(sold[30:], sold[18:24]):
            baseline.append(abs(actual-year_before))
            regression.append(abs(actual-max(Decimal(0), year_before+change[code])))
    errors = sum(baseline)/len(baseline), sum(regression)/len(regression)
    regression_wins = errors[1] <= errors[0]
    products = {}
    for code in codes:
        # The forecast starts from the same month a year earlier, which is the 25th of the 36 months.
        volume = kg[months[24], code]+(change[code] if regression_wins else 0)
        products[code] = {"volume": max(Decimal(0), volume),
                          "price": sales[last, code]/kg[last, code], "cost": costs[last, code]/kg[last, code]}
    year, month = map(int, last.split("-"))
    return {"asOf": last, "forecastMonth": f"{year+month//12}-{month%12+1:02}", "testMonths": (months[30], last),
            "selected": "Seasonal regression" if regression_wins else "Seasonal baseline",
            "errors": errors, "fixedCost": fixed.pop(), "products": products}


def review(root=ROOT):
    """Return the lines to print. Raise ReviewFailed at the first check that does not pass."""
    exported = read(root/"docs/data.json", root)
    active = json.loads(exported, parse_float=Decimal)
    run_id = str(active.get("runId"))
    check(re.fullmatch(r"\d{8}T\d{6}-[a-f\d]{8}", run_id), "docs/data.json has no valid run ID.")
    folder = root/"work/runs"/run_id
    log = json.loads(read(folder/"run.json", root))
    check(log.get("status") == "PASS", "run.json does not say PASS.")
    check(read(folder/"dashboard.json", root) == exported, "dashboard.json and docs/data.json are different.")

    # 1. This is the raw file that was used, and the numbers of stored and rejected rows add up.
    raw = root/"data/raw"/Path(str(log.get("input"))).name
    contents = read(raw, root)
    check(hashlib.sha256(contents).hexdigest() == log.get("sha256"), f"{raw.name} is not the file described in run.json.")
    originals, rejected = table(contents), table(read(folder/"rejections.csv", root))
    database = folder/"price-desk.sqlite"
    check(database.is_file(), f"{database.relative_to(root).as_posix()} is missing.")
    with closing(sqlite3.connect(database.as_uri()+"?mode=ro", uri=True)) as db:
        db.row_factory = sqlite3.Row
        rows = [dict(row) for row in db.execute("SELECT * FROM sales")]
        saved = json.loads(db.execute("SELECT payload FROM dashboard").fetchone()[0], parse_float=Decimal)
    check(len(rows) == log.get("accepted"), f"SQLite has {len(rows)} rows, but run.json says {log.get('accepted')}.")
    check(len(rejected) == log.get("rejected"),
          f"rejections.csv has {len(rejected)} rows, but run.json says {log.get('rejected')}.")
    check(len(rows)+len(rejected) == len(originals),
          f"{raw.name} has {len(originals)} rows, but {len(rows)} were stored and {len(rejected)} were rejected.")
    check(len(rejected)*20 <= len(rows), "The rejected rows are more than five percent of the stored rows.")

    # 2. SQLite has exactly the usable rows of the raw file. Copies of a row count once, and they must be identical.
    good = {}
    for original in filter(usable, originals):
        first = good.setdefault(original["sale_id"], original)
        check(original == first, f"{raw.name} has different values for sale {original['sale_id']}.")
    for row in rows:
        check(row["id"] in good and same(row, good[row["id"]]), f"Sale {row['id']} in SQLite does not match {raw.name}.")
    check(len(rows) == len(good), f"{raw.name} has {len(good)} usable sales, but SQLite has {len(rows)}.")
    check(len({row["id"] for row in rows}) == len(rows), "SQLite has the same sale more than once.")

    # 3. The dashboard's starting figures are the ones these rows give.
    check(saved == active, "The dashboard data in SQLite and docs/data.json are different.")
    expected, forecast = recalculate(rows), active["forecast"]
    for name in ("asOf", "forecastMonth"):
        check(active[name] == expected[name], f"{name} should be {expected[name]}, not {active[name]}.")
    check(abs(active["fixedCost"]-expected["fixedCost"]) <= CLOSE,
          f"fixedCost should be {expected['fixedCost']}, not {active['fixedCost']}.")
    check((forecast["start"], forecast["end"]) == expected["testMonths"], "The forecast test should use the last six months.")
    for name, error in zip(("baselineMae", "regressionMae"), expected["errors"]):
        check(abs(forecast[name]-error) <= CLOSE, f"{name} should be {error:.6f} kg, not {forecast[name]:.6f} kg.")
    check(forecast["selected"] == expected["selected"],
          f"The forecast should be {expected['selected']}, not {forecast['selected']}.")
    check(sorted(product["code"] for product in active["products"]) == sorted(expected["products"]),
          "The dashboard and SQLite have different products.")
    products = {product["code"]: product for product in active["products"]}
    for code, figures in expected["products"].items():
        for name, figure in figures.items():
            shown = products[code][name]
            check(shown == round(shown, 2) and abs(shown-figure) <= ROUNDED,
                  f"{code} {name} should be {figure:.2f}, not {shown}.")

    revenue = sum(product["volume"]*product["price"] for product in products.values())
    profit = revenue-sum(product["volume"]*product["cost"] for product in products.values())-active["fixedCost"]
    return [f"PASS {run_id} SQLite rows {len(rows)}; rejected {len(rejected)}",
            f"Baseline revenue CAD {revenue:.2f}; profit CAD {profit:.2f}",
            f"SQLite has exactly the usable rows of {raw.name}. The dates, fixed cost, forecast errors, and each product's kg, price and "
            "unit cost were worked out again from the stored rows, and they match the dashboard."]


def main(root=ROOT):
    try:
        lines = review(root)
    except ReviewFailed as reason:
        lines = [f"FAIL {reason}"]
    except Exception as error:                                   # anything unexpected is also a FAIL
        lines = [f"FAIL The check could not finish: {type(error).__name__}: {error}"]
    print("\n".join(lines))
    if lines[0].startswith("FAIL"):
        print("The dashboard data is not approved. Do not publish it.")
        return 1
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(errors="backslashreplace")            # a file name can have letters the console cannot show
    sys.exit(main())
