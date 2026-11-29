"""Decimal mirror of the public browser pricing contract."""
from decimal import Decimal

def project(products, fixed_cost, changes=None):
    changes = changes or {}
    volume = revenue = contribution = Decimal(0)
    lines = []
    for product in products:
        code = product["code"]
        base, quantity, cost, response = (Decimal(str(product[k])) for k in ("price","volume","cost","response"))
        price = Decimal(str(changes.get(code, base)))
        if not price.is_finite() or price <= 0:
            raise ValueError("Price must be positive.")
        demand = quantity * max(Decimal(0), 1 + response * (price/base - 1))
        margin = price - cost
        base_contribution = quantity * (base - cost)
        limit = max(Decimal(0), quantity - base_contribution/margin) if (
            price > base and margin > 0 and quantity > 0 and base_contribution >= 0
        ) else None
        volume += demand
        revenue += demand * price
        contribution += demand * margin
        lines.append({"code":code,"quantity":demand,"lossLimit":limit})
    return {"volume":volume,"revenue":revenue,"profit":contribution-Decimal(str(fixed_cost)),"lines":lines}
