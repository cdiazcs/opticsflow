"""Reglas monetarias de compras. Los importes documentados no se recalculan con una tasa fija."""

import re
from collections import Counter
from datetime import date
from decimal import Decimal, InvalidOperation

from .products import clean


class InvoiceError(ValueError):
    pass


class PurchaseConflict(Exception):
    pass


def document_key(data):
    series = clean(data["series"])
    number = data["number"].strip()
    if (
        not re.fullmatch("[A-Z0-9]{1,12}", series)
        or not re.fullmatch("[0-9]{1,16}", number)
        or not int(number)
    ):
        raise InvoiceError("Revisa la serie y el correlativo.")
    return series, number.lstrip("0")


def amount(value, digits=2):
    try:
        raw = str(value).strip().replace(",", ".")
        if not re.fullmatch(r"[0-9]{1,9}(?:\.[0-9]{1,10})?", raw):
            raise InvoiceError(
                "Revisa los importes. Usa valores positivos sin separadores de miles."
            )
        number = Decimal(raw)
        if number != number.quantize(Decimal(1).scaleb(-digits)):
            raise InvoiceError(f"Se admiten hasta {digits} decimales.")
        return number
    except InvalidOperation as exc:
        raise InvoiceError("Importe inválido.") from exc


def units(value):
    n = amount(value, 0)
    if not n:
        raise InvoiceError("La cantidad debe ser un entero positivo.")
    return int(n)


def validate(data, *, require_split=True):
    document_key(data)
    try:
        issued = date.fromisoformat(data["issued"])
        if data["due"] and date.fromisoformat(data["due"]) < issued:
            raise InvoiceError("Vencimiento anterior a la emisión.")
    except ValueError as exc:
        raise InvoiceError("Revisa las fechas del documento.") from exc
    if data["currency"] != "PEN":
        raise InvoiceError("Solo se confirma en PEN. No se convierten monedas.")
    if not data["items"]:
        raise InvoiceError("Agrega al menos una línea.")
    subtotal, tax, discount, total = (
        amount(data[k]) for k in ("subtotal", "tax", "discount", "total")
    )
    warnings = []

    def compare(a, b, name):
        delta = abs(a - b)
        if delta > Decimal("0.01"):
            raise InvoiceError(f"No cuadra {name}. Revisa costos, descuentos e impuestos.")
        if delta:
            warnings.append(f"Redondeo en {name}. Diferencia de {delta}.")

    base_sum = tax_sum = Decimal(0)
    counts = Counter()
    for i, item in enumerate(data["items"], 1):
        qty = units(item["quantity"])
        base = amount(item["base"])
        cost = amount(item["cost"], 6)
        off = amount(item["discount"])
        if item["unit_gross"]:
            price = amount(item["unit_gross"], 6)
            if item["gross"] and not off:
                compare(price * qty, amount(item["gross"]), f"el precio con impuesto de línea {i}")
        if off > qty * cost:
            raise InvoiceError(f"Descuento excesivo en línea {i}.")
        if item["tax"] != "":
            line_tax = amount(item["tax"])
            tax_sum += line_tax
            if item["gross"] != "":
                compare(base + line_tax, amount(item["gross"]), f"el importe de línea {i}")
        elif item["gross"] != "":
            if amount(item["gross"]) < base:
                raise InvoiceError(f"Importe menor a la base en línea {i}.")
            tax_sum += amount(item["gross"]) - base
        if item["basis"] == "net":
            compare(cost * qty - off, base, f"la base de línea {i}")
        else:
            gross = cost * qty - off
            if gross < base:
                raise InvoiceError(f"El importe con impuestos es inferior a la base en línea {i}.")
            if item["gross"] != "":
                compare(gross, amount(item["gross"]), f"el precio de línea {i}")
            if item["tax"] != "":
                compare(gross, base + line_tax, f"el impuesto de línea {i}")
            elif item["gross"] == "":
                tax_sum += gross - base
        base_sum += base
        if require_split:
            if sum(x["quantity"] for x in item["allocations"]) != qty:
                raise InvoiceError(f"Distribuye exactamente {qty} unidades en la línea {i}.")
            for split in item["allocations"]:
                counts[split["code"]] += split["quantity"]
    compare(base_sum, subtotal, "el subtotal")
    if not total or discount > subtotal:
        raise InvoiceError("Revisa el total y el descuento global.")
    compare(subtotal - discount + tax, total, "el total")
    if all(x["tax"] != "" or x["gross"] != "" or x["basis"] == "gross" for x in data["items"]):
        compare(tax_sum, tax, "los impuestos")
    elif tax_sum > tax + Decimal("0.01"):
        raise InvoiceError("Impuestos de líneas superiores al total declarado.")
    else:
        warnings.append("Impuesto incompleto por línea. Verifica el IGV del documento.")
    return dict(counts=counts, warnings=warnings)
