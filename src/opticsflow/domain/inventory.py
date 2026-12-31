"""El saldo representa unidades físicas de una variante."""
from enum import StrEnum

from .exceptions import InvalidProductError, ProductStateError


class Kind(StrEnum):
    INITIAL_STOCK = "INITIAL_STOCK"
    PURCHASE = "PURCHASE"
    SALE = "SALE"
    ADJUSTMENT_IN = "ADJUSTMENT_IN"
    ADJUSTMENT_OUT = "ADJUSTMENT_OUT"
    RETURN_IN = "RETURN_IN"
    RETURN_OUT = "RETURN_OUT"


def balance(previous: int | None, kind: Kind, quantity: int, reason: str) -> int:
    if kind == Kind.SALE:
        raise InvalidProductError("Las ventas aún no están habilitadas.")
    if not reason.strip() or not 1 <= quantity <= 999999999:
        raise InvalidProductError("Indica un motivo y una cantidad positiva.")
    if kind == Kind.INITIAL_STOCK and previous is not None:
        raise ProductStateError("Ya hay movimientos en esta variante.")
    sign = -1 if kind in (Kind.ADJUSTMENT_OUT, Kind.RETURN_OUT) else 1
    result = (previous or 0) + sign * quantity
    if not 0 <= result <= 999999999:
        raise ProductStateError("Saldo insuficiente o fuera del límite.")
    return result
