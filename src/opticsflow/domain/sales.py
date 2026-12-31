"""Montos PEN exactos. Un comprobante representa una sola operación en todas las fuentes."""

import re
from datetime import date, datetime
from decimal import ROUND_HALF_UP, Decimal
from zoneinfo import ZoneInfo

from .products import clean

LIMA = ZoneInfo("America/Lima")


class SaleError(ValueError):
    pass


class SaleConflict(Exception):
    pass


def today():
    return datetime.now(LIMA).date()


def cents(raw):
    value = str(raw).strip().replace(",", ".")
    if not re.fullmatch(r"[0-9]{1,10}(?:\.[0-9]{1,2})?", value):
        raise SaleError("Importe inválido. Usa PEN sin separador de miles y hasta dos decimales.")
    return int(Decimal(value) * 100)


def refund(net, qty, returned):
    return int((Decimal(net) * returned / qty).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def identity(data):
    doc = clean(data["document"])
    key = re.sub(r"(^|-)0+(?=\d+$)", r"\1", doc.replace(" ", ""))
    branch = clean(data["branch"])
    typ = clean(data["doc_type"])
    if not branch or not typ or not re.fullmatch("[A-Z0-9./_-]{1,60}", key):
        raise SaleError("Completa la sucursal, tipo y número de documento.")
    return dict(
        document=doc,
        doc_key=key,
        branch=branch,
        doc_type=typ,
        external_ref=clean(data.get("external_ref")) or None,
    )


def prepare(data, operational, *, historical_identity=None):
    sale = identity(data) if operational or historical_identity is None else historical_identity.copy()
    try:
        day = date.fromisoformat(data["issued"])
    except ValueError as exc:
        raise SaleError("Indica la fecha real de emisión.") from exc
    if day > today() or clean(data["currency"]) != "PEN":
        raise SaleError("Se requiere una fecha no futura y moneda PEN.")
    items = []
    seen = set()
    for row in sorted(data["items"], key=lambda x: x["code"]):
        code = row["code"]
        qty = row["quantity"]
        if (
            code in seen
            or not re.fullmatch("[0-9]{8}", code)
            or type(qty) != int
            or not 1 <= qty <= 100000
        ):
            raise SaleError("Usa cantidades positivas y una línea por código de ocho dígitos.")
        seen.add(code)
        price = cents(row["price"])
        off = cents(row.get("discount") or "0")
        net = price * qty - off
        if net < 0 or price <= 0:
            raise SaleError("Precio o descuento de línea inválido.")
        cost = cents(row["cost"]) if row.get("cost") not in (None, "") else None
        items.append(
            dict(
                code=code,
                quantity=qty,
                price=price,
                discount=off,
                net=net,
                cost=cost,
                material=clean(row.get("material")),
                supplier=clean(row.get("supplier")),
            )
        )
    if not items and operational:
        raise SaleError("Una venta operativa requiere detalle por variante.")
    if operational and not data.get("tax"):
        raise SaleError("Indica el impuesto total, incluido cero si corresponde.")
    tax = cents(data["tax"]) if data.get("tax") not in (None, "") else None
    total = sum(r["net"] for r in items) + (tax or 0) if items else cents(data["total"])
    if total <= 0 or total > 999999999999 or (tax or 0) > total:
        raise SaleError("El total está fuera del rango admitido.")
    if data.get("total") and cents(data["total"]) != total:
        raise SaleError("El total declarado no coincide con las líneas y el impuesto.")
    paid = cents(data["paid"]) if data.get("paid") not in (None, "") else None
    if paid is not None and paid > total:
        raise SaleError("El cobro supera el total.")
    payment = (
        "UNKNOWN" if paid is None else "PAID" if paid == total else "PARTIAL" if paid else "UNPAID"
    )
    discount = sum(i["discount"] for i in items) if items else cents(data.get("discount") or "0")
    sale.update(
        issued=day.isoformat(),
        currency="PEN",
        subtotal=total - (tax or 0) + discount,
        discount=discount,
        tax=tax,
        total=total,
        paid=paid,
        payment_status=payment,
        detail=bool(items),
    )
    return sale, items
