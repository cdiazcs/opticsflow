"""Aperturas por código, conteos por diferencia y compensaciones auditables."""

import json
from collections import Counter
from decimal import Decimal
from uuid import NAMESPACE_URL, uuid4, uuid5

from ..domain.identity import clave_variante
from ..domain.inventory import Kind, balance
from ..domain.products import clean, validar, validar_codigo
from ..domain.sales import SaleConflict, SaleError, cents, today
from .catalog import obtener
from .sales import now, signature


def post(repo, code, previous, delta, reason, initial=False):
    if not delta:
        return None
    kind = (
        Kind.INITIAL_STOCK if initial else Kind.ADJUSTMENT_IN if delta > 0 else Kind.ADJUSTMENT_OUT
    )
    return repo.append_movement(
        dict(
            codigo=code,
            quantity=abs(delta),
            kind=kind.value,
            reason=reason,
            request_key=str(uuid4()),
            balance=balance(previous, kind, abs(delta), reason),
        )
    )["id"]


def count(repo, code, quantity, key, reason):
    with repo.transaction():
        obtener(repo, code, active_only=True)
        prior = repo.operation(key, count=True)
        if prior:
            if (prior["code"], prior["actual"], prior["reason"]) != (code, quantity, reason):
                raise SaleConflict("Conteo reutilizado con otros datos.")
            return prior
        last = repo.movement(code)
        if not last and not repo.opening(code):
            raise SaleConflict("Registra primero una apertura.")
        prev = last["balance"] if last else 0
        data = dict(
            id=key,
            code=code,
            previous=prev,
            actual=quantity,
            created=now(),
            reason=reason,
            movement=post(repo, code, prev, quantity - prev, reason),
        )
        repo.log_operation("physical_counts", data)
        return data


def reconcile(repo, batch, write):
    branch = clean(batch["branch"])
    cutoff = batch["cutoff"]
    if branch != "LA MOLINA" or cutoff > today().isoformat():
        raise SaleError("Verifica sede y fecha de corte.")
    mode = batch["mode"]
    rows = batch["rows"]
    uid = str(
        uuid5(
            NAMESPACE_URL, signature(dict(batch, rows=sorted(rows, key=signature), branch=branch))
        )
    )
    with repo.transaction() if write else repo.snapshot():
        old = repo.operation(uid)
        if old:
            return dict(
                id=uid,
                repeated=True,
                reversed=bool(old["reversal"]),
                summary=json.loads(old["summary"]),
                errors=[],
            )
        codes = Counter(r["code"] for r in rows)
        seen = set()
        errors = []
        lines = []
        summary = dict(
            processed=len(rows),
            new=0,
            existing=0,
            units=0,
            cost=0,
            unknown_cost=0,
            potential=0,
            duplicates=0,
        )
        for i, r in sorted(enumerate(rows, 1), key=lambda item: item[1]["code"]):
            code = r["code"]
            try:
                validar_codigo(code)
                if codes[code] > 1:
                    summary["duplicates"] += 1
                    raise SaleError("Código repetido")
                if clean(r["branch"]) not in ("", branch) or r["cutoff"] not in ("", cutoff):
                    raise SaleError("Sucursal o fecha diferente")
                existing = repo.get(code)
                if existing and not existing["active"]:
                    raise SaleError("Ficha archivada")
                if mode == "stock" and not existing:
                    raise SaleError("Código desconocido")
                attrs = {
                    k: r[k]
                    for k in ("categoria", "marca", "modelo", "color", "talla", "precio")
                    if r[k]
                }
                p = validar(dict({"copias": 1, **(existing or {}), **attrs}, codigo=code))
                variant = clave_variante(p)
                if existing and any(p[k] != existing[k] for k in attrs):
                    raise SaleError("Diferencia con el catálogo")
                if variant in seen or (not existing and repo.matches(code, variant)):
                    raise SaleError("Variante duplicada")
                seen.add(variant)
                cost = cents(r["cost"]) if r["cost"] else None
                qty = None
                if mode != "catalog":
                    if not r["quantity"].isdecimal() or int(r["quantity"]) > 999999999:
                        raise SaleError("Cantidad inválida o sin coincidencia")
                    qty = int(r["quantity"])
                    if repo.movement(code) or repo.opening(code):
                        raise SaleError("Ya tiene historial. Usa conteo físico.")
                    summary["units"] += qty
                    summary["potential"] += qty * int(Decimal(p["precio"]) * 100)
                    if cost is None:
                        summary["unknown_cost"] += qty
                    else:
                        summary["cost"] += qty * cost
                summary["existing" if existing else "new"] += 1
                lines.append((p, existing, qty, cost, r))
            except ValueError as exc:
                errors.append(dict(row=i, code=code, error=str(exc)))
        summary.update(pending=len(errors), conflicts=len(errors) - summary["duplicates"])
        if write:
            if errors:
                raise SaleConflict("Hay conflictos. Valida otra vez.")
            repo.log_operation(
                "stock_batches",
                dict(
                    id=uid,
                    created=now(),
                    mode=mode,
                    branch=branch,
                    cutoff=cutoff,
                    summary=signature(summary),
                ),
            )
            for p, old, qty, cost, r in lines:
                if not old:
                    repo.insert(p, clave_variante(p))
                code = p["codigo"]
                mid = post(repo, code, None, qty, f"Apertura {uid} · {branch} · {cutoff}", True)
                repo.log_operation(
                    "stock_lines",
                    dict(
                        batch=uid,
                        code=code,
                        quantity=qty,
                        cost=cost,
                        details=signature(dict(r, created_product=not old, snapshot=p)),
                        movement=mid,
                    ),
                )
        return dict(id=uid, summary=summary, errors=errors, repeated=False)


def record_catalog_batch(repo, products):
    """Dentro de la transacción de Excel, identificar solo las altas efectivas."""
    uid = str(uuid4())
    repo.log_operation(
        "stock_batches",
        dict(
            id=uid,
            created=now(),
            mode="catalog",
            branch="",
            cutoff=today().isoformat(),
            summary=signature(dict(new=len(products))),
        ),
    )
    for product in products:
        repo.log_operation(
            "stock_lines",
            dict(
                batch=uid,
                code=product["codigo"],
                details=signature(dict(created_product=True, snapshot=product)),
            ),
        )


def inspect_batch(repo, batch):
    rows = []
    for line in repo.batch_lines(batch["id"]):
        code = line["code"]
        product = obtener(repo, code)
        last = repo.movement(code)
        details = json.loads(line["details"])
        created = details.get("created_product")
        issue = ""
        if (last and last["id"]) != line["movement"] and (created or line["quantity"] is not None):
            issue = "Movimientos posteriores"
        elif not product["active"]:
            issue = "Ficha inactiva"
        elif created is None and batch["mode"] == "catalog":
            issue = "Lote anterior sin identificación de altas"
        elif created and any(str(product[k]) != str(v) for k, v in details["snapshot"].items()):
            issue = "Ficha modificada"
        elif created and repo.referenced(code, batch["id"], line["movement"] or 0):
            issue = "Otras referencias"
        rows.append(dict(code=code, quantity=line["quantity"], created=created, issue=issue))
    return rows


def reverse(repo, uid, reason):
    with repo.transaction():
        batch = repo.operation(uid, lock=True)
        if not batch:
            raise SaleConflict("Lote inexistente.")
        if batch["reversal"]:
            return dict(id=uid)
        rows = inspect_batch(repo, batch)
        blocked = [r["code"] for r in rows if r["issue"]]
        if blocked:
            raise SaleConflict("Revisa el detalle de estos códigos: " + ", ".join(blocked[:10]))
        key = str(uuid4())
        if any(row["created"] for row in rows):
            repo.log_operation(
                "removal_receipts",
                dict(id=key, created=now(), payload=signature(dict(batch=uid, reason=reason))),
            )
        for row in rows:
            code = row["code"]
            qty = row["quantity"] or 0
            post(repo, code, qty, -qty, f"Reversión {uid} · {reason}")
            if row["created"]:
                repo.set_active(code, False)
                repo.log_operation("removed_products", dict(code=code, receipt=key))
        repo.reversed_batch(uid, signature(dict(reason=reason, created=now())))
        return dict(id=uid)
