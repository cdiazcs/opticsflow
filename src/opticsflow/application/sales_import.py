from collections import Counter, defaultdict
from uuid import uuid4

from ..domain.exceptions import ProductNotFoundError
from ..domain.products import clean
from ..domain.sales import SaleConflict, SaleError, identity
from .sales import inspect_sale, now, signature


def review(repo, batch, confirm=False):
    mode = batch["mode"]
    if mode in ("HISTORICAL", "MONTHLY"):
        from .history import review_history
        return review_history(repo, batch, confirm)
    operational = mode == "OPERATIONAL"
    if operational and confirm and not batch["authorize_stock"]:
        raise SaleError("Confirma expresamente el descuento de existencias.")
    groups = defaultdict(list)
    statuses = {}
    rotations = []
    accepted = []
    ids = set()
    for r in batch["rows"]:
        if operational and r["series"] and r["document"]:
            r = dict(r, document=r["series"] + "-" + r["document"])
        num = r["row"]
        if num in ids:
            raise SaleError("Números de fila repetidos.")
        ids.add(num)
        if mode == "ROTATION":
            if (
                r.get("issued")
                or len(r["code"]) != 8
                or not r["code"].isascii()
                or not r["code"].isdecimal()
                or not r.get("quantity", "").isdecimal()
            ):
                statuses[num] = "INCOMPLETE"
            else:
                rotations.append(dict(code=r["code"], quantity=int(r["quantity"])))
                statuses[num] = "UNDATED"
            continue
        if not r.get("issued"):
            statuses[num] = "UNDATED"
            continue
        try:
            ident = identity(r)
            groups[(ident["branch"], ident["doc_type"], ident["doc_key"])].append(r)
        except SaleError:
            statuses[num] = "INCOMPLETE"

    refs = set()
    for rows in groups.values():
        try:
            data = dict(rows[0], items=[])
            for k in ("issued", "currency", "external_ref", "method", "tax", "paid", "total"):
                nonempty = {r[k] for r in rows if r.get(k)}
                if len(nonempty) > 1:
                    raise SaleConflict("Cabeceras distintas.")
                data[k] = next(iter(nonempty), "")
            if data["external_ref"]:
                key = clean(data["external_ref"])
                if key in refs:
                    raise SaleConflict("Referencia repetida.")
                refs.add(key)
            if batch["layout"] == "DOCUMENT":
                if len(rows) > 1 or operational or any(r["code"] or r["quantity"] for r in rows):
                    raise SaleConflict("Revisa la modalidad.")
            else:
                codes = set()
                for row in rows:
                    if not row["code"]:
                        raise ProductNotFoundError()
                    if row["code"] in codes:
                        raise SaleConflict("Variante repetida.")
                    codes.add(row["code"])
                    if not row["quantity"].isdecimal():
                        raise SaleError("Cantidad inválida.")
                    data["items"].append(dict(row, quantity=int(row["quantity"])))
            prior, head, items = inspect_sale(repo, data, operational)
            if operational and not prior:
                repo.check_period(head["branch"], head["issued"][:7], False)
                for item in items:
                    opening = repo.opening(item["code"])
                    if opening and (
                        head["issued"] <= opening["cutoff"] or head["branch"] != opening["branch"]
                    ):
                        raise SaleConflict("Revisa corte y sede")
            status = "DUPLICATE" if prior else "VALID"
            if not prior:
                accepted.append((head, items))
        except SaleConflict:
            status = "CONFLICT"
        except ProductNotFoundError:
            status = "UNMATCHED"
        except SaleError:
            status = "INCOMPLETE"
        for row in rows:
            statuses[row["row"]] = status

    summary = dict(Counter(statuses.values()))
    if confirm:
        if set(summary) - ({"UNDATED"} if mode == "ROTATION" else {"VALID", "DUPLICATE"}):
            raise SaleConflict("Corrige las filas observadas antes de importar.")
        uid = str(uuid4())
        if rotations:
            from uuid import NAMESPACE_URL, uuid5

            uid = str(
                uuid5(
                    NAMESPACE_URL,
                    signature(sorted(rotations, key=lambda r: (r["code"], r["quantity"]))),
                )
            )
            if repo.has_import(uid):
                return dict(summary=summary, statuses=statuses, documents=0, repeated=True)
        if accepted or rotations:
            repo.record_import(
                dict(
                    id=uid,
                    mode=mode,
                    created=now(),
                    summary=signature(summary),
                    rotation=signature(rotations),
                )
            )
        for head, items in sorted(accepted, key=lambda x: x[0]["doc_key"]):
            repo.add_sale(dict(head, batch_id=uid), items)
        if operational:
            from .sales import confirm_locked as post

            for code in sorted({i["code"] for _, items in accepted for i in items}):
                repo.get(code)
            for head, _ in accepted:
                post(repo, head["id"])
    return dict(summary=summary, statuses=statuses, documents=len(accepted))
