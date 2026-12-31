"""La confirmación compara el estado revisado dentro de la transacción."""

from hashlib import sha256

from ..domain.exceptions import ProductStateError
from .catalog import obtener
from .opening import post
from .sales import now, signature


def review(repo, codes):
    if len(codes) != len(set(codes)):
        raise ProductStateError("La selección contiene códigos repetidos.")
    products = [obtener(repo, code) for code in sorted(codes)]
    rows = []
    for product in repo.enrich(products):
        code = product["codigo"]
        if product["deleted"]:
            raise ProductStateError(f"{code} ya está eliminado.")
        last = repo.movement(code)
        rows.append(
            dict(
                code=code,
                brand=product["marca"],
                model=product["modelo"],
                active=bool(product["active"]),
                stock=product["stock"],
                cost=int(product["cost"]) if product["cost"] is not None else None,
                movement=last["id"] if last else None,
                permanent=not repo.referenced(code),
            )
        )
    return rows


def remove(repo, key, items, reason, confirmed, write_off, phrase):
    if not confirmed or not items:
        raise ProductStateError("Confirma la eliminación.")
    stocked = any(i["stock"] for i in items)
    if stocked and (not reason.strip() or not write_off):
        raise ProductStateError("Indica un motivo y acepta la baja física.")
    if stocked and len(items) > 1 and phrase != "ELIMINAR":
        raise ProductStateError("Escribe ELIMINAR para confirmar el lote.")
    # El comprobante sobrevive al borrado sin conservar la ficha definitiva.
    payload = signature(
        dict(selection=sha256(signature(items).encode()).hexdigest(), reason=reason)
    )
    with repo.transaction():
        prior = repo.receipt(key)
        if prior:
            if prior["payload"] != payload:
                raise ProductStateError("La clave ya corresponde a otra baja.")
            return {"repeated": True}
        current = review(repo, [i["code"] for i in items])
        if current != items:
            raise ProductStateError("Cambió la selección o el saldo. Vuelve a revisar la baja.")
        repo.log_operation("removal_receipts", dict(id=key, created=now(), payload=payload))
        for row in current:
            code = row["code"]
            if row["permanent"]:
                repo.purge(code)
                continue
            if row["stock"]:
                post(repo, code, row["stock"], -row["stock"], f"Baja {key} · {reason}")
            repo.set_active(code, False)
            repo.log_operation("removed_products", dict(code=code, receipt=key))
    return {"repeated": False}
