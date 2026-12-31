"""Costos almacenados en céntimos, importes de presentación en soles."""

from decimal import ROUND_HALF_UP, Decimal


def metrics(price, cost, quantity):
    sale = Decimal(str(price))
    result = dict(potential=f"{sale * quantity:.2f}")
    if cost is not None:
        unit = Decimal(int(cost)) / 100
        profit = sale - unit
        result.update(
            profit=f"{profit:.2f}",
            investment=f"{unit * quantity:.2f}",
            margin=str((profit * 100 / sale).quantize(Decimal(".01"), rounding=ROUND_HALF_UP))
            if sale
            else None,
        )
    return result
