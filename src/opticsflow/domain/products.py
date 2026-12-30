"""Reglas del catálogo compartidas por altas, importaciones y etiquetas."""
import re
from decimal import Decimal, InvalidOperation

from .exceptions import InvalidProductError

Product = dict[str, str]
FIELDS = "codigo categoria marca modelo color talla precio copias".split()
MAX_COPIAS = 500
OPCIONALES = ("color", "talla")


def clean(x: object) -> str:
    if isinstance(x, float) and x.is_integer():
        return str(int(x))
    return " ".join(str(x if x is not None else "").upper().split())


def validar_codigo(codigo: str) -> None:
    if not re.fullmatch("[0-9]{8}", codigo):
        raise InvalidProductError("Confirma el código oficial de ocho dígitos.")


def validar(row: object) -> Product:
    if not isinstance(row, dict):
        raise InvalidProductError("Se esperaba una ficha de producto.")
    r = {}
    for campo in FIELDS:
        valor = row.get(campo)
        if valor is not None and type(valor) not in (str, int, float):
            raise InvalidProductError(f"Tipo inválido en {campo}.")
        texto = clean(valor)
        if len(texto) > 160 or (texto and not texto.isprintable()):
            raise InvalidProductError(f"Texto inválido o demasiado largo en {campo}.")
        r[campo] = texto
    for campo in ("categoria", "marca", "modelo"):
        if not r[campo]:
            raise InvalidProductError(f"Completa {campo}.")
    validar_codigo(r["codigo"])
    if not r["copias"].isdecimal() or not 1 <= int(r["copias"]) <= MAX_COPIAS:
        raise InvalidProductError(f"Usa de 1 a {MAX_COPIAS} copias.")
    try:
        precio = Decimal(r["precio"].replace(",", "."))
        if not precio.is_finite() or not 0 < precio < 1000000 or precio != precio.quantize(Decimal(".01")):
            raise ValueError
    except (ValueError, InvalidOperation) as error:
        raise InvalidProductError("Revisa el precio de venta. Usa hasta dos decimales.") from error
    r["precio"] = f"{precio:.2f}"
    return r
