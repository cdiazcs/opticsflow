"""Ediciones serializadas por venta y producto, con comparación optimista."""
from uuid import uuid4
from ..domain.sales import prepare, SaleConflict, SaleError
from ..domain.inventory import Kind
from .sales import get, move, now, signature


def revision(sale):
    return signature(sale)


def edit(repo, uid, data):
    reason = data["reason"].strip()
    if not reason:
        raise SaleError("Motivo obligatorio.")
    with repo.transaction():
        old = get(repo, uid, True)
        if repo.sale_removed(uid) or old["status"] not in ("DRAFT", "CONFIRMED") or old["returns"]:
            raise SaleConflict("No se puede modificar una venta anulada o con devoluciones.")
        operational = old["source"] == "OPERATIONAL"
        if revision(old) != data["revision"]:
            raise SaleConflict("La venta cambió. Actualiza el formulario.")
        original = {i["code"]:i for i in old["items"]}
        body = dict(data, **{k:old[k] for k in ("branch","document","doc_type","currency","external_ref")})
        head, items = prepare(body, operational, historical_identity=None if operational else {
            k:old[k] for k in ("branch","document","doc_type","doc_key","external_ref")
        })
        repo.check_period(head["branch"], head["issued"][:7], False, True)
        products = {}
        for code in sorted(set(original) | {i["code"] for i in items}):
            product = repo.get(code) if operational else repo.historical(code,head["issued"])
            if not product or (operational and not product["active"]) or (code in original and product["product_id"] != original[code]["product_id"]):
                raise SaleConflict("Una variante fue retirada o archivada.")
            products[code] = product
        movements = []
        for item in items:
            code = item["code"]
            row = products[code]
            prior = original.get(code)
            if prior:
                item["cost"] = prior["cost"]
            item.update(product_id=row["product_id"], **{k:prior[k] if prior else row[v] for k,v in
                        (("brand","marca"),("model","modelo"),("category","categoria"),("color","color"),("size","talla"))})
            item["movement_id"] = prior["movement_id"] if prior else None
        quantities = {i["code"]:i["quantity"] for i in items}
        if old["status"] == "CONFIRMED" and operational:
            for code in sorted(products):
                delta = quantities.get(code,0) - original.get(code,{}).get("quantity",0)
                if delta:
                    opening = repo.opening(code)
                    if opening and (head["issued"] <= opening["cutoff"] or head["branch"] != opening["branch"]):
                        raise SaleConflict("La fecha debe ser posterior al corte de apertura.")
                    movements.append(move(repo,code,abs(delta),Kind.SALE if delta>0 else Kind.RETURN_IN,uid))
        head["notes"] = dict(customer=data.get("customer","").strip(),method=data.get("method",""))
        repo.replace_sale(uid,head,items,dict(id=str(uuid4()),sale_id=uid,created=now(),reason=reason,
                         before_data=signature(old),after_data=signature(dict(head,items=items)),
                         movements=signature(movements),actor=None))
        return get(repo,uid)
