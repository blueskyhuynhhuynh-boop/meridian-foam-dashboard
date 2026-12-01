"""Rank a fixed set of price moves and build the evidence every advisor answer must quote.

Code computes, and the model is told only to explain. Every profit figure comes from bonus.pricing.project.
Each number in the evidence is written twice: {"exact": "1234.56", "display": "CAD 1,234.56"}.
"""
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
import hashlib
import html
import json
import re

from bonus.pricing import project

ENGINE = "advisor-1"
# CEILING: no input may reach it. It is the bound clean() sets on every sales value in the refresh.
CENT, TENTH, CEILING = Decimal("0.01"), Decimal("0.1"), 10**9
STEPS = (Decimal("-0.10"), Decimal("-0.05"), Decimal("0.05"), Decimal("0.10"))
# Nobody has measured how customers react, so every move is priced three times: key, label, factor on the response rate.
CASES = (
    ("assumed", "as assumed", Decimal("1")),
    ("half", "customers react half as much", Decimal("0.5")),
    ("more", "customers react 50% more", Decimal("1.5")),
)
ORDER = ("robust", "reference", "depends on demand", "avoid")
INPUTS = (("volume", "forecast volume"), ("price", "price"), ("cost", "unit cost"), ("response", "response rate"))
MODELS = {"Seasonal baseline": "baselineMae", "Seasonal regression": "regressionMae"}
RATE_NOTE = "A response rate is the % change in kg for a 1% change in price."
LIMITS = (
    "The data is synthetic and describes a fictional company.",
    "Response rates are illustrative assumptions, not measured customer behaviour.",
    "Unit costs and the other products' prices are held constant.",
    "Capacity, competitors, contracts and freight are not modelled.",
    "Monthly fixed cost is deducted once for the company and never changes the ranking.",
    "Each move changes one product's price for the forecast month. Combined moves are not ranked.",
    "Moves for the same product are alternatives, so pick at most one per product.",
)
FORMATS = {"money": (CENT, "CAD {:,.2f}"), "kg": (CENT, "{:,.2f} kg"), "price": (CENT, "CAD {:,.2f}/kg"),
           "percent": (TENTH, "{:,.1f}%"), "rate": (CENT, "{:,.2f}")}
MONTHS = ("January", "February", "March", "April", "May", "June", "July", "August", "September",
          "October", "November", "December")
MONTH = re.compile(r"20\d{2}-(0[1-9]|1[0-2])")
RUN = re.compile(r"\d{8}T\d{6}-[a-f\d]{8}")
CODE = re.compile(r"[A-Za-z0-9]{1,12}")                          # a product code: nothing else belongs in a label or a --move
QUOTED = re.compile(
    r"(?<![A-Za-z0-9.])"                                        # never from inside a word or a number: v1.5, C001, x2.4
    r"((?:CAD|(?:CA?|US)?\$)[^\S\n]?)?[+-]?"                    # optional money mark, then an optional sign
    r"(\d{1,3}(?:,\d{3})+|\d+)(\.\d+)?"                         # digits with thousands commas, then decimals
    r"([^\S\n]?(?:%|percent\b|kgs?\b|kilograms?\b))?")          # optional unit, after at most one space
# A question may not carry a secret: the start of an API key, written in two halves so that no file holds it whole,
# or a value given to a name that contains one of these four words.
SECRET = re.compile(r"\b" + "sk-" + "ant-" + r"|(?:PASSWORD|API_KEY|ACCESS_CODE|TOKEN|SECRET)\w*\s*=", re.IGNORECASE)
NO_SECRETS = "Do not paste keys or passwords into a question."


def number(value):
    """A data cell as a Decimal, or None when it is not a finite number."""
    try:
        parsed = Decimal(str(value))
    except InvalidOperation:
        return None
    return parsed if parsed.is_finite() else None


def show(value, kind, signed=False):
    """One number written twice: an exact string for checks and a display string for answers."""
    step, pattern = FORMATS[kind]
    rounded = value.quantize(step, ROUND_HALF_UP)
    rounded = abs(rounded) if rounded == 0 else rounded          # never "-0.00"
    sign = "-" if rounded < 0 else "+" if signed and rounded > 0 else ""
    return {"exact": str(rounded), "display": sign + pattern.format(abs(rounded))}


def exact(shown):
    return Decimal(shown["exact"])


def plain(shown):
    """A display string without its sign, for sentences that already say more or less."""
    return shown["display"].lstrip("+-")


def month_index(text):
    return int(text[:4])*12 + int(text[5:]) - 1


def month(index):
    """A month counted from year 0, written as 2025-12 and as December 2025."""
    return {"exact": f"{index//12}-{index%12+1:02}", "display": f"{MONTHS[index%12]} {index//12}"}


def read_products(payload):
    """Every product with its inputs as Decimals and the list of inputs that are missing or unusable."""
    listed = payload.get("products")
    codes = [p.get("code") for p in listed] if isinstance(listed, list) and all(isinstance(p, dict) for p in listed) else []
    if not codes or not all(isinstance(c, str) and CODE.fullmatch(c) for c in codes) or len(set(codes)) != len(codes):
        raise ValueError("The dashboard export has no valid product list.")
    products = []
    for item in listed:
        name = item.get("name")                                  # a missing or over-long name gives way to the code
        product = {"code": item["code"], "name": name if isinstance(name, str) and 0 < len(name) <= 60 else item["code"]}
        for key, _ in INPUTS:
            product[key] = number(item.get(key))
        # A move needs a volume, price and unit cost of at least 0.01 and a response rate that is zero or negative.
        product["missing"] = [label for key, label in INPUTS if product[key] is None or not (
            -CEILING < product[key] <= 0 if key == "response" else CENT <= product[key] < CEILING)]
        products.append(product)
    return products


def candidates(products, custom):
    """The moves to price as [product, new price, step, custom]: four fixed steps each, then any custom price."""
    chosen = {}
    for product in products:
        if product["missing"]:
            continue                                             # explained under notEnoughData
        for step in STEPS:
            new = (product["price"]*(1+step)).quantize(CENT, ROUND_HALF_UP)
            if new != product["price"]:                          # a price of a few cents can round back to itself
                chosen[product["code"], new] = [product, new, step, False]
    by_code = {product["code"]: product for product in products}
    for code, wanted in custom:
        new = number(wanted)
        if not isinstance(code, str) or code not in by_code or new is None or not 0 < new < CEILING:
            raise ValueError("A custom move needs a known product code and a positive price.")
        product, new = by_code[code], new.quantize(CENT, ROUND_HALF_UP)
        if new in (0, product["price"]):
            raise ValueError("A custom price must be at least one cent and differ from the current price.")
        if not product["missing"]:                               # a price already on the list is only marked
            chosen.setdefault((code, new), [product, new, None, False])[3] = True
    return list(chosen.values())


def break_even(product, new, line):
    """Kg a rise can lose, or a cut must gain, to earn today's contribution, and the response rate that does it."""
    volume, price, cost = product["volume"], product["price"], product["cost"]
    if new > price:
        limit = line["lossLimit"]                                # from the pricing function
    else:
        limit = volume*(price-cost)/(new-cost) - volume if new > cost else None
    if limit is None:
        return None
    predicted = abs(line["quantity"]-volume)                     # kg change the assumed response predicts
    spare = exact(show(limit, "kg")) - exact(show(predicted, "kg"))   # from the rounded figures, so they agree
    rate = -(limit/volume)/abs(new/price-1)                      # response rate at which profit is unchanged
    # Robust means the hardest case still pays: the strongest reaction for a rise, the weakest for a cut.
    hardest = (max if new > price else min)(factor for _, _, factor in CASES)
    even = {"limit": show(limit, "kg"), "limitShare": show(100*limit/volume, "percent"),
            "predicted": show(predicted, "kg"), "predictedShare": show(100*predicted/volume, "percent"),
            "cushion": show(spare if new > price else -spare, "kg", True),
            "responseRate": show(rate, "rate"), "robustRate": show(rate/hardest, "rate")}
    start, end = ("Can lose", "before the rise stops paying") if new > price else ("Must gain", "for the cut to pay")
    even["text"] = (f"{start} {even['limit']['display']} ({even['limitShare']['display']} of its volume) {end}. "
                    f"The assumption predicts {even['predicted']['display']} ({even['predictedShare']['display']}). "
                    f"Break-even response rate {even['responseRate']['display']}.")
    return even


def advise(move, product):
    """Pros, cons and what would change the verdict, written by fixed rules from the move's own numbers."""
    assumed, even, rise, pros, cons = move["cases"]["assumed"], move["breakEven"], move["kind"] == "rise", [], []
    gain, rate = exact(assumed["profitChange"]), show(product["response"], "rate")["display"]
    if gain > 0:
        pros.append(f"Adds {plain(assumed['profitChange'])} a month to operating profit as assumed.")
    elif gain < 0:
        cons.append(f"Takes {plain(assumed['profitChange'])} a month off operating profit as assumed.")
    else:
        cons.append("Leaves operating profit unchanged as assumed.")
    for key, label, _ in CASES[1:]:
        change = move["cases"][key]["profitChange"]
        pays = exact(change) > 0
        (pros if pays else cons).append(f"{'Pays' if pays else 'Does not pay'} if {label}: {change['display']} a month.")
    if even:
        safe = exact(even["cushion"]) > 0
        (pros if safe else cons).append(
            f"{'Margin of safety of ' + plain(even['cushion']) if safe else 'No margin of safety'}: it "
            f"{'can lose' if rise else 'must gain'} {even['limit']['display']} and the assumption predicts "
            f"{even['predicted']['display']}.")
        flip = (f"The verdict is robust only {'while' if rise else 'if'} the response rate is "
                f"{'closer to' if rise else 'further from'} zero than {even['robustRate']['display']}. "
                f"It {'stops paying if' if rise else 'pays only if'} the response rate is further from zero than "
                f"{even['responseRate']['display']}. The assumption is {rate}.")
    else:
        cons.append("No break-even applies because the price is at or below the unit cost of "
                    f"{show(product['cost'], 'price')['display']} before or after the move.")
        flip = "Not enough data to name a break-even response rate for this move."
    revenue, kg = assumed["revenueChange"], assumed["kgChange"]
    if gain > 0 and exact(revenue) < 0:
        cons.append(f"Revenue falls by {plain(revenue)} a month while profit rises.")
    if gain > 0 and exact(revenue) > 0:
        pros.append(f"Revenue also rises, by {plain(revenue)} a month as assumed.")
    if exact(kg) != 0:
        (pros if exact(kg) > 0 else cons).append(f"Sells {plain(kg)} {'more' if exact(kg) > 0 else 'less'} a month as assumed.")
    cons.append(f"Rests on an unmeasured assumption: a response rate of {rate}.")
    return {"pros": pros, "cons": cons, "whatWouldChange": flip}


def evaluate(product, new, step, custom, usable, fixed, base):
    """One move: its change against keeping prices in each demand case, priced by the project's own function."""
    code, name, price, cases = product["code"], product["name"], product["price"], {}
    for key, _, factor in CASES:
        scaled = [dict(p, response=p["response"]*factor) for p in usable]
        after = project(scaled, fixed, {code: new})
        cases[key] = {"kgChange": show(after["volume"]-base["volume"], "kg", True),
                      "revenueChange": show(after["revenue"]-base["revenue"], "money", True),
                      "profitChange": show(after["profit"]-base["profit"], "money", True),
                      "profit": show(after["profit"], "money")}
        if key == "assumed":
            line = next(row for row in after["lines"] if row["code"] == code)
    gains = [exact(cases[key]["profitChange"]) > 0 for key, _, _ in CASES]
    target = show(new, "price")["display"]
    move = {"rank": None, "kind": "rise" if new > price else "cut", "code": code, "name": name,
            "label": f"{'Raise' if new > price else 'Cut'} {name} {abs(step*100):.0f}% to {target}" if step
                     else f"Set {name} to {target} (custom price)",
            "custom": custom, "step": {"exact": f"{step*100:.0f}", "display": f"{step:+.0%}"} if step else None,
            "price": show(price, "price"), "newPrice": show(new, "price"),
            "priceChange": show(new-price, "price", True), "newMargin": show(new-product["cost"], "price"),
            # robust: profit rises in all three cases. avoid: it falls or is flat as assumed.
            "verdict": "robust" if all(gains) else "depends on demand" if gains[0] else "avoid",
            "cases": cases, "breakEven": break_even(product, new, line)}
    move.update(advise(move, product))
    return move


def keep_prices(best, base):
    """The reference move: change nothing. `best` is the top robust move, or None when there is none."""
    zero = {"kgChange": show(Decimal(0), "kg", True), "revenueChange": show(Decimal(0), "money", True),
            "profitChange": show(Decimal(0), "money", True), "profit": show(base["profit"], "money")}
    return {"rank": None, "kind": "keep", "code": None, "name": None, "label": "Keep prices", "custom": False,
            "step": None, "price": None, "newPrice": None, "priceChange": None, "newMargin": None,
            "verdict": "reference", "cases": {key: dict(zero) for key, _, _ in CASES}, "breakEven": None,
            "pros": ["No demand risk: prices, volume and profit stay at the forecast."],
            "cons": [f"Gives up {plain(best['cases']['assumed']['profitChange'])} a month as assumed against "
                     f"the top-ranked move: {best['label']}."] if best else [],
            "whatWouldChange": "A measured response rate would replace the assumption and could re-rank every move."}


def rank_key(move):
    """Robust first, then keep prices, then depends on demand, then avoid; bigger assumed gain first; then code, price."""
    return (ORDER.index(move["verdict"]), -exact(move["cases"]["assumed"]["profitChange"]),
            move["code"] or "", exact(move["newPrice"]) if move["newPrice"] else 0)


def year(sums, code, last):
    """Kg, average price and average unit cost over the 12 months ending at `last`, weighted by kg."""
    kg, sales, spend = (sum(sums.get((when, code), [0]*3)[i] for when in range(last-11, last+1)) for i in range(3))
    return (kg, sales/kg, spend/kg) if kg else None


def history(payload, products, rows):
    """Each product's last 12 months against the 12 before. It says what happened and never why."""
    section = {"available": False, "note": "History not available: no sales rows were supplied.",
               "last12Months": None, "previous12Months": None, "products": []}
    if not rows:
        return section, []
    end, sums = month_index(payload["asOf"]), {}                 # (month, product) -> kg, kg x price, kg x cost
    for _, when, code, _, kg, price, cost, _ in rows:
        kg, price, cost = (Decimal(str(value)) for value in (kg, price, cost))
        cell = sums.setdefault((month_index(when), code), [Decimal(0)]*3)
        cell[0], cell[1], cell[2] = cell[0]+kg, cell[1]+kg*price, cell[2]+kg*cost
    months = {when for when, _ in sums}
    if max(months) != end or not set(range(end-23, end+1)) <= months:
        section["note"] = f"History not available: the sales rows do not cover the 24 months to {payload['asOf']}."
        return section, []
    section.update(available=True, note=None, last12Months={"from": month(end-11), "to": month(end)},
                   previous12Months={"from": month(end-23), "to": month(end-12)})
    gaps, target = [], month(month_index(payload["forecastMonth"]))["display"]
    for product in products:
        name, now, before = product["name"], year(sums, product["code"], end), year(sums, product["code"], end-12)
        # A month with no rows for this product is a gap. It is said, never counted as zero kg.
        if not now or not before or any((when, product["code"]) not in sums for when in range(end-23, end+1)):
            gaps.append(f"{name} ({product['code']}): its sales rows do not cover every one of the 24 months, "
                        "so its history is not shown.")
            continue
        entry = {"code": product["code"], "name": name}
        for key, kind, last, prior in zip(("kg", "price", "cost"), ("kg", "price", "price"), now, before):
            entry[key] = {"last12Months": show(last, kind), "previous12Months": show(prior, kind),
                          "change": show(100*(last/prior-1), "percent", True)}
        entry["averageMonth"] = show(now[0]/12, "kg")
        ok = "forecast volume" not in product["missing"]
        entry["forecast"] = show(product["volume"], "kg") if ok else None
        entry["forecastAgainstAverage"] = show(100*(product["volume"]/(now[0]/12)-1), "percent", True) if ok else None
        text = [f"{name}: {entry['kg']['last12Months']['display']} in the 12 months to {month(end)['display']}, against "
                f"{entry['kg']['previous12Months']['display']} in the 12 months before ({entry['kg']['change']['display']})."]
        for key, label in (("price", "Average price"), ("cost", "Average unit cost")):
            text.append(f"{label} {entry[key]['last12Months']['display']} against "
                        f"{entry[key]['previous12Months']['display']} ({entry[key]['change']['display']}).")
        if ok:
            text.append(f"The {target} forecast of {entry['forecast']['display']} is "
                        f"{entry['forecastAgainstAverage']['display']} against an average month of "
                        f"{entry['averageMonth']['display']}.")
        entry["text"] = " ".join(text)
        section["products"].append(entry)
    return section, gaps


def forecast(payload, products):
    """The forecast month, each product's forecast kg and how both models did on the test months."""
    info = payload["forecast"] if isinstance(payload.get("forecast"), dict) else {}
    section = {"month": month(month_index(payload["forecastMonth"])),
               "products": [{"code": p["code"], "name": p["name"], "kg": show(p["volume"], "kg")}
                            for p in products if "forecast volume" not in p["missing"]],
               "model": None, "tested": None, "errors": [], "selectedError": None, "averageProductMonth": None,
               "errorShare": None, "text": "Forecast test results not available."}
    errors = {model: number(info.get(key)) for model, key in MODELS.items()}
    tested = [info.get("start"), info.get("end")]
    if (str(info.get("selected")) not in errors or not all(e is not None and 0 <= e < CEILING for e in errors.values())
            or not all(isinstance(t, str) and MONTH.fullmatch(t) for t in tested)):
        return section, ["Forecast test results are missing or not recognised, so the model and its errors are not shown."]
    model = info["selected"]
    other = next(name for name in errors if name != model)
    section.update(model=model, tested={"from": month(month_index(tested[0])), "to": month(month_index(tested[1]))},
                   errors=[{"model": name, "averageError": show(error, "kg")} for name, error in errors.items()],
                   selectedError=show(errors[model], "kg"))
    section["text"] = (f"The {section['month']['display']} forecast uses {model}. On the test months "
                       f"{section['tested']['from']['display']} to {section['tested']['to']['display']} its average error "
                       f"was {section['selectedError']['display']}, against {show(errors[other], 'kg')['display']} for {other}.")
    if len(section["products"]) == len(products):                # the share needs every product's forecast
        average = sum(p["volume"] for p in products)/len(products)
        section.update(averageProductMonth=show(average, "kg"), errorShare=show(100*errors[model]/average, "percent"))
        section["text"] += (f" That error is {section['errorShare']['display']} of an average product's forecast "
                            f"month ({section['averageProductMonth']['display']}).")
    return section, []


def displays(node):
    """Every display string in the document."""
    if isinstance(node, dict):
        return [node["display"]] if "display" in node else [text for value in node.values() for text in displays(value)]
    return [text for value in node for text in displays(value)] if isinstance(node, list) else []


def build_evidence(payload, rows=None, custom=()):
    """Return the evidence document: ranked moves, history, forecast, gaps, limits and the numbers an answer may quote."""
    if not all(isinstance(payload.get(key), str) and MONTH.fullmatch(payload[key]) for key in ("asOf", "forecastMonth")):
        raise ValueError("The dashboard export has no valid data date or forecast month.")
    run_id, fixed = payload.get("runId"), number(payload.get("fixedCost"))
    if run_id is not None and not (isinstance(run_id, str) and RUN.fullmatch(run_id)):
        raise ValueError("The dashboard export has an invalid run ID.")
    if fixed is None or not 0 <= fixed < CEILING:
        raise ValueError("The dashboard export has no valid monthly fixed cost.")
    products = read_products(payload)
    usable = [product for product in products if not product["missing"]]
    gaps = [f"{p['name']} ({p['code']}): {' and '.join(p['missing'])} missing or not usable, so its price moves "
            "are not evaluated." for p in products if p["missing"]]
    if gaps:
        gaps.append("Company totals are not shown because a product is missing inputs. Profit changes are unaffected.")
    base = project(usable, fixed)                                # keep prices: the same in every demand case
    moves = [evaluate(*move, usable, fixed, base) for move in candidates(products, custom)]
    best = min((move for move in moves if move["verdict"] == "robust"), key=rank_key, default=None)
    if best:
        decision = (f"{best['label']} is the top-ranked move and it is robust: operating profit rises by "
                    f"{plain(best['cases']['assumed']['profitChange'])} a month as assumed and still rises in "
                    "the other two demand cases.")
    else:
        decision = ("Keep prices: no price move raises profit in all three demand cases." if moves else
                    "Keep prices: there is not enough data to evaluate any price move.")
    moves = sorted(moves + [keep_prices(best, base)], key=rank_key)
    for position, move in enumerate(moves, 1):
        move["rank"] = position
        if gaps:                                                 # a company total would leave a product out
            for case in move["cases"].values():
                case["profit"] = None
    past, past_gaps = history(payload, products, rows)
    ahead, ahead_gaps = forecast(payload, products)
    evidence = {
        "meta": {"engine": ENGINE, "runId": run_id, "dataDate": month(month_index(payload["asOf"])),
                 "forecastMonth": month(month_index(payload["forecastMonth"])), "responseRate": RATE_NOTE},
        "decision": decision,
        "cases": [{"key": key, "label": label, "responseFactor": {"exact": str(factor), "display": str(factor)}}
                  for key, label, factor in CASES],
        "baseline": None if gaps else {
            "label": "Keep prices", "kg": show(base["volume"], "kg"), "revenue": show(base["revenue"], "money"),
            "profit": show(base["profit"], "money"), "fixedCost": show(fixed, "money")},
        "products": [{"code": p["code"], "name": p["name"], "volume": show(p["volume"], "kg"),
                      "price": show(p["price"], "price"), "cost": show(p["cost"], "price"),
                      "margin": show(p["price"]-p["cost"], "price"), "response": show(p["response"], "rate")}
                     for p in usable],
        "moves": moves,
        "history": past,
        "forecast": ahead,
        "notEnoughData": gaps + ([] if past["available"] else [past["note"]]) + past_gaps + ahead_gaps,
        "limits": list(LIMITS),
    }
    # An answer may quote every display string above and the figures in the engine's own fixed wording.
    fixed_text = [label for _, label, _ in CASES] + [RATE_NOTE, *LIMITS]
    evidence["allowedNumbers"] = sorted(set(displays(evidence)) | {token for text in fixed_text for token, _ in quoted(text)})
    return evidence


def seal(evidence):
    """SHA-256 of the evidence in one fixed spelling, so any later edit to the document can be detected."""
    return hashlib.sha256(json.dumps(evidence, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def quoted(text):
    """The checked figures in a text as (token, value) pairs. unsupported_numbers states the rule."""
    found = []
    text = RUN.sub(" ", html.unescape(text))                     # read as a page shows it; a run id is a name, not a figure
    for match in QUOTED.finditer(text):
        money, whole, decimals, unit = match.groups()
        # A plain whole number counts from three digits up, unless it is a year or is glued to a letter (100th, 4945f40).
        plain_number = (len(whole) > 2 and not re.fullmatch(r"20\d\d", whole)
                        and not text[match.end():match.end()+1].isalnum())
        if money or decimals or unit or "," in whole or plain_number:
            found.append((match.group(), Decimal(whole.replace(",", "") + (decimals or ""))))
    return found


def unsupported_numbers(answer, evidence):
    """A figure is checked when it has a decimal point, a thousands comma, CAD or $ in front, %, percent,
    kg or kilograms behind, or three or more digits (a year from 2000 to 2099, a run id and digits glued
    to a letter excepted), and it passes only when a figure of the same value is in the evidence's
    allowedNumbers; whole numbers of one or two digits (list numbering, small counts) are never checked."""
    allowed = {value for text in evidence["allowedNumbers"] for _, value in quoted(text)}
    return list(dict.fromkeys(token for token, value in quoted(answer) if value not in allowed))
