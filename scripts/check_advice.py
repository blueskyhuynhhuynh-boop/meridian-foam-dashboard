"""Independently check one advisor run: the evidence arithmetic first, then the figures in the answer."""
import argparse
import json
import re
import sys
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from bonus.advisor import quoted, seal, unsupported_numbers

HALF_CENT = Decimal("0.005000001")                              # half a cent, plus a hair for a division's last digit
FACTORS = {"assumed": Decimal("1"), "half": Decimal("0.5"), "more": Decimal("1.5")}


def own_change(product, new, factor):
    """Profit change from one new price, by a formula written separately from the engine.

    Kg lost = volume x response x factor x price change / old price, and never more than the volume.
    The other products and the fixed cost do not move, so company profit changes by this product's
    contribution alone: kg kept x new margin - volume x old margin.
    """
    volume, price, cost, response = (Decimal(str(product[key])) for key in ("volume", "price", "cost", "response"))
    lost = volume * -response * factor * (new-price)/price
    kept = max(Decimal(0), volume-lost)
    return kept*(new-cost) - volume*(price-cost)


def compare(reasons, label, what, shown, mine):
    """Add a reason when a figure in the evidence is not the recomputed value to the cent."""
    if abs(mine-Decimal(shown["exact"])) > HALF_CENT:
        reasons.append(f"{label}: {what} is {shown['exact']} in the evidence and {mine:.2f} recomputed.")


def findings(folder, root):
    """Every reason the run fails, and a count of what was checked. No reasons means PASS."""
    reasons = []
    evidence = json.loads((folder/"evidence.json").read_text(encoding="utf-8"))
    request = json.loads((folder/"request.json").read_text(encoding="utf-8"))
    active = json.loads((root/"docs/data.json").read_text(encoding="utf-8"), parse_float=Decimal)
    if seal(evidence) != request.get("evidenceSha256"):
        reasons.append("evidence.json was changed after ask_advisor.py wrote it: its SHA-256 differs from request.json.")
    if evidence["meta"]["runId"] != active["runId"]:
        reasons.append("The evidence was built from a different run than the active dashboard export.")
    keep = None
    if evidence["baseline"]:                                     # profit at today's prices: contribution less fixed cost
        keep = sum(p["volume"]*(p["price"]-p["cost"]) for p in active["products"]) - active["fixedCost"]
        compare(reasons, "Keep prices", "profit", evidence["baseline"]["profit"], keep)
    products = {product["code"]: product for product in active["products"]}
    moves = [move for move in evidence["moves"] if move["kind"] != "keep"]
    for move in moves:
        label, product = move["label"], products.get(move["code"])
        if product is None:
            reasons.append(f"{label}: the product is not in the active dashboard export.")
            continue
        new, rises = Decimal(move["newPrice"]["exact"]), []
        for case, factor in FACTORS.items():
            mine, written = own_change(product, new, factor), move["cases"][case]
            compare(reasons, label, f"profit change ({case})", written["profitChange"], mine)
            if written["profit"]:
                compare(reasons, label, f"profit ({case})", written["profit"], keep+mine)
            rises.append(Decimal(written["profitChange"]["exact"]) > 0)
        verdict = "robust" if all(rises) else "depends on demand" if rises[0] else "avoid"
        if move["verdict"] != verdict:
            reasons.append(f"{label}: the verdict is {move['verdict']} in the evidence and {verdict} by the rule.")
        if move["breakEven"]:                                    # profit is unchanged at a response of -old price / new margin
            even = -product["price"]/(new-product["cost"])
            compare(reasons, label, "break-even response rate", move["breakEven"]["responseRate"], even)
            # Robust needs the hardest case to pay too: 50% more for a rise, half as much for a cut.
            compare(reasons, label, "robust response rate", move["breakEven"]["robustRate"],
                    even/FACTORS["more" if new > product["price"] else "half"])
    answer = (folder/"answer.md").read_text(encoding="utf-8-sig") if (folder/"answer.md").is_file() else ""
    if not answer.strip():
        reasons.append("answer.md is missing or empty.")
    reasons += [f"The answer quotes {token}, which is not in the evidence." for token in unsupported_numbers(answer, evidence)]
    return reasons, {"profitChanges": len(moves)*len(FACTORS), "answerFigures": len(quoted(answer))}


def check(folder, root=ROOT):
    """Review one advisor run folder, write review.json into it and return the review."""
    folder = Path(folder) if Path(folder).is_absolute() else root/folder
    if (not re.fullmatch(r"advisor-\d{8}T\d{6}-[a-f\d]{8}", folder.name) or not folder.is_dir()
            or folder.resolve().parent != (root/"work/runs").resolve()):
        raise ValueError("Give one advisor run folder under work/runs.")
    try:
        reasons, checked = findings(folder, root)
    except (KeyError, TypeError, AttributeError, ValueError, ArithmeticError, OSError) as exc:
        reasons, checked = [f"The run could not be read ({type(exc).__name__}: {exc})."], {}
    review = {"status": "FAIL" if reasons else "PASS", "run": folder.name, "checked": checked, "reasons": reasons}
    (folder/"review.json").write_text(json.dumps(review, indent=2)+"\n", encoding="utf-8", newline="\n")
    return review


def main(argv=None, root=ROOT):
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("folder", help="the run folder printed by ask_advisor.py, with answer.md inside")
    args = cli.parse_args(argv)
    try:
        review = check(args.folder, root)
    except ValueError as exc:
        print(f"Check stopped: {exc}", file=sys.stderr)
        return 1
    print(review["status"], review["run"], json.dumps(review["checked"]))
    for reason in review["reasons"]:
        print("-", reason)
    return 0 if review["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
