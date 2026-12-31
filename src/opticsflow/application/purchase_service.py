from ..domain.exceptions import ProductNotFoundError, ProductStateError
from ..domain.inventory import Kind, balance
from ..domain.products import clean
from ..domain.purchases import InvoiceError, PurchaseConflict, document_key, validate
from .catalog import obtener
from .ports import ManagedRepository


def existing(row):
    if not row:
        raise ProductNotFoundError()
    return row


def save(repo: ManagedRepository, data, uid=None):
    version = data.pop("version", None)
    status = data.pop("status")
    series, serial = document_key(data)
    data["series"] = series
    data["number"] = data["number"].strip()
    data["currency"] = clean(data["currency"])
    with repo.transaction():
        if uid:
            old = existing(repo.purchase(uid, lock=True))
            if old["status"] not in ("DRAFT", "PENDING_REVIEW") or version != old["version"]:
                raise PurchaseConflict("Compra cerrada o modificada. Vuelve a abrirla.")
            data.update(source=old["source"], trace=old["trace"])
        if not existing(repo.supplier(data["supplier_id"], lock=True))["active"]:
            raise PurchaseConflict("El proveedor está inactivo.")
        previous = repo.duplicate(data["supplier_id"], data["doc_type"], series, serial)
        if previous and previous["id"] != uid:
            raise PurchaseConflict("Ya existe una compra con ese comprobante.")
        validate(data, require_split=False)
        count = 0
        for item in data["items"]:
            count += int(item["quantity"])
            codes = [s["code"] for s in item["allocations"]]
            if len(codes) != len(set(codes)):
                raise InvoiceError("Agrupa la cantidad por variante dentro de la línea.")
        # Sincronizar las referencias de borradores con las bajas de fichas existentes.
        bindings={}
        for code in sorted({s["code"] for item in data["items"] for s in item["allocations"]}):
            row = repo.get(code)
            bindings[code]=row["product_id"] if row else None
            if row and not row["active"]:
                raise PurchaseConflict("Restaura la ficha antes de comprar.")
        data["_identities"]=bindings
        return repo.save_purchase(data, serial, status, count, uid)


def transition(repo: ManagedRepository, uid, version, cancel=False):
    target = "CANCELLED" if cancel else "CONFIRMED"
    with repo.transaction():
        purchase = existing(repo.purchase(uid, lock=True))
        if purchase["status"] == target:
            return purchase
        if version != purchase["version"] or purchase["status"] == "CANCELLED":
            raise PurchaseConflict("La compra cambió o está anulada. Vuelve a abrirla.")
        if cancel and purchase["status"] != "CONFIRMED":
            return repo.transition(uid, target)
        if not cancel and not existing(repo.supplier(purchase["supplier_id"], lock=True))["active"]:
            raise PurchaseConflict("El proveedor está inactivo.")
        counts = validate(purchase)["counts"]
        kind = Kind.RETURN_OUT if cancel else Kind.PURCHASE
        reason = ("Anulación " if cancel else "Compra ") + uid
        ids = {}
        for code, quantity in sorted(counts.items()):
            try:
                product=obtener(repo, code, active_only=not cancel)
                expected=repo.purchase_identity(uid,code) if cancel else purchase.get("_identities",{}).get(code)
                if expected!=product["product_id"] and (cancel or expected or repo.reused(code)):
                    raise PurchaseConflict("La asignación cambió. Reconcilia el documento antes de mover stock.")
                previous = repo.movement(code)
                new = balance(previous["balance"] if previous else None, kind, quantity, reason)
            except ProductStateError as exc:
                raise PurchaseConflict("Variante inactiva o saldo insuficiente.") from exc
            row = repo.append_movement(
                dict(
                    codigo=code,
                    kind=kind.value,
                    quantity=quantity,
                    reason=reason,
                    request_key=("R" if cancel else "P") + uid.replace("-", ""),
                    balance=new,
                )
            )
            ids[code] = row["id"]
        if cancel:
            repo.reverse_details(uid, ids)
        else:
            repo.save_details(uid, purchase["items"], ids)
        return repo.transition(uid, target)
