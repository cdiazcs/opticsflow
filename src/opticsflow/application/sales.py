import json
from datetime import datetime, timezone
from uuid import uuid4

from ..domain.exceptions import ProductNotFoundError, ProductStateError
from ..domain.inventory import Kind, balance
from ..domain.sales import SaleConflict, SaleError, prepare, refund
from .catalog import obtener
from .ports import ManagedRepository


def now():
    return datetime.now(timezone.utc).isoformat()


def signature(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def inspect_sale(repo, data, operational, *, historical_identity=None, lookup=True):
    head, items = prepare(data, operational, historical_identity=historical_identity)
    # Identidad común a ventas locales e históricas, independiente del orden de líneas.
    fingerprint = signature(
        [{k: v for k, v in head.items() if k not in ("document", "external_ref")}, items]
    )
    method = data.get("method", "").strip().capitalize()
    customer = data.get("customer", "").strip()
    if operational and method not in ("", "Efectivo", "Yape", "Plin", "Tarjeta", "Transferencia", "Mixto"):
        raise SaleError("Método de pago inválido")
    head["notes"] = dict(method=method, customer=customer)
    if method or customer:
        fingerprint = signature([fingerprint, head["notes"]])
    prior = repo.find_sale(head) if lookup else None
    if prior:
        if prior["fingerprint"] != fingerprint or (
            head["external_ref"]
            and prior["external_ref"]
            and head["external_ref"] != prior["external_ref"]
        ):
            raise SaleConflict("Referencia repetida con datos diferentes.")
        return prior["id"], head, items
    products = {p["codigo"]: p for p in repo.candidates([i["code"] for i in items], [])}
    for item in items:
        row = products.get(item["code"]) if operational else repo.historical(item["code"],str(head["issued"]))
        if not row:
            raise ProductNotFoundError()
        if operational and not row["active"]:
            raise SaleConflict("La variante está desactivada.")
        item.update(
            product_id=row["product_id"],brand=row["marca"],
            model=row["modelo"],
            category=row["categoria"],
            color=row["color"],
            size=row["talla"],
        )
    head.update(
        id=str(uuid4()),
        fingerprint=fingerprint,
        created=now(),
        status="DRAFT" if operational else "CONFIRMED",
        source="OPERATIONAL" if operational else "HISTORICAL",
        refunded=0,
    )
    return None, head, items


def create(repo: ManagedRepository, data):
    with repo.transaction():
        prior, head, items = inspect_sale(repo, data, True)
        if not prior:
            repo.add_sale(head, items)
        return repo.sale(prior or head["id"])


def get(repo, uid, lock=False):
    sale = repo.sale(uid, lock)
    if not sale:
        raise ProductNotFoundError()
    return sale


def move(repo, code, quantity, kind, uid):
    if not obtener(repo, code)["active"]:
        raise SaleConflict("Restaura la ficha antes de modificar existencias.")
    previous = repo.movement(code)
    reason = ("Venta " if kind == Kind.SALE else "Reintegro ") + uid
    try:
        after = balance(previous["balance"] if previous else None, kind, quantity, reason)
    except ProductStateError as exc:
        raise SaleConflict("Stock insuficiente o saldo fuera de rango.") from exc
    return repo.append_movement(
        dict(
            codigo=code,
            kind=kind.value,
            quantity=quantity,
            reason=reason,
            request_key=str(uuid4()),
            balance=after,
        )
    )["id"]


def confirm(repo, uid):
    with repo.transaction():
        return confirm_locked(repo, uid)


def confirm_locked(repo, uid):
    sale = get(repo, uid, True)
    if sale["status"] == "CANCELLED":
        raise SaleConflict("La venta está anulada.")
    if sale["status"] != "DRAFT":
        return sale
    if sale["source"] != "OPERATIONAL":
        raise SaleConflict("El historial no modifica stock.")
    for item in sale["items"]:
        if obtener(repo,item["code"],active_only=True)["product_id"]!=item["product_id"]:
            raise SaleConflict("La variante de la venta fue retirada.")
        opening = repo.opening(item["code"])
        if opening and (sale["issued"] <= opening["cutoff"] or sale["branch"] != opening["branch"]):
            raise SaleConflict(
                "La salida debe corresponder a la sede y ser posterior al cierre de apertura."
            )
        mid = move(repo, item["code"], item["quantity"], Kind.SALE, uid)
        repo.sold(uid, item["code"], mid)
    repo.sale_state(uid, "CONFIRMED")
    return get(repo, uid)


def reverse(repo, uid, request=None, reason=""):
    reason = (request["reason"] if request else reason).strip()
    if not reason:
        raise SaleError("Motivo obligatorio.")
    cancel = request is None
    with repo.transaction():
        sale = get(repo, uid, True)
        if sale["source"] != "OPERATIONAL":
            raise SaleConflict("Los reportes históricos se conservan separados del kardex.")
        if cancel:
            if sale["status"] == "CANCELLED":
                return sale
            repo.cancel_note(uid, reason)
            if sale["status"] == "DRAFT":
                repo.sale_state(uid, "CANCELLED")
                return get(repo, uid)
            if sale["status"] != "CONFIRMED":
                raise SaleConflict(
                    "Hay devoluciones previas. Devuelve solo las unidades restantes."
                )
            key = "cancel"
            parts = [
                dict(code=r["code"], quantity=r["quantity"], restock=True) for r in sale["items"]
            ]
        else:
            key = request["key"]
            parts = sorted(request["items"], key=lambda x: x["code"])
        fingerprint = signature([parts, reason])
        prior = repo.prior_return(uid, key)
        if prior:
            if prior["fingerprint"] != fingerprint:
                raise SaleConflict("Clave reutilizada para otra devolución.")
            return sale
        if sale["status"] not in ("CONFIRMED", "PARTIALLY_RETURNED"):
            raise SaleConflict("La venta no admite más devoluciones.")
        lines = {item["code"]: item for item in sale["items"]}
        if len({p["code"] for p in parts}) != len(parts):
            raise SaleError("Agrupa cada variante una sola vez.")
        rid = str(uuid4())
        for part in parts:
            row = lines.get(part["code"])
            if not row or row["returned"] + part["quantity"] > row["quantity"]:
                raise SaleConflict("La cantidad supera el saldo vendido.")
            part["product_id"]=row["product_id"]
            if part["restock"]:
                current=repo.get(part["code"])
                if not current or current["product_id"]!=row["product_id"]:
                    raise SaleConflict("Ficha retirada. Registra la devolución sin reponer stock.")
            row["returned"] += part["quantity"]
            target = refund(row["net"], row["quantity"], row["returned"])
            part["amount"] = target - row["refund"]
            row["refund"] = target
            part["movement_id"] = (
                move(repo, part["code"], part["quantity"], Kind.RETURN_IN, rid)
                if part["restock"]
                else None
            )
        complete = all(r["returned"] == r["quantity"] for r in lines.values())
        base = sum(r["net"] for r in lines.values())
        refunded = (
            sale["total"]
            if complete
            else refund(sale["total"], base, sum(r["refund"] for r in lines.values()))
            if base
            else 0
        )
        repo.add_return(
            dict(
                id=rid,
                sale_id=uid,
                request_key=key,
                created=now(),
                fingerprint=fingerprint,
                kind="CANCEL" if cancel else "RETURN",
                amount=refunded - sale["refunded"],
            ),
            parts,
        )
        repo.log_operation("return_reasons", dict(return_id=rid, reason=reason))
        repo.sale_state(
            uid,
            "CANCELLED" if cancel else "RETURNED" if complete else "PARTIALLY_RETURNED",
            refunded,
        )
        return get(repo, uid)
