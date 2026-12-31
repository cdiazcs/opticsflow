"""Importación documental sin efectos en existencias. Importes en céntimos."""
from collections import Counter, defaultdict
from datetime import date
from hashlib import sha256
from uuid import uuid4

from ..domain.products import clean
from ..domain.sales import SaleConflict, SaleError, cents, identity, today
from .sales import inspect_sale, now, signature


def single(rows, field):
    values = {r[field] for r in rows if r[field]}
    if len(values) > 1:
        raise SaleConflict("Valores distintos para " + field)
    return next(iter(values), "")


def positive(value):
    if not value:
        return None
    if not value.isdecimal() or not 1 <= int(value) <= 100000:
        raise SaleError("Cantidad inválida.")
    return int(value)


def money(value):
    return cents(value) if value else None


def prepare_history(repo, rows, batch, key):
    monthly = batch["mode"] == "MONTHLY"
    kind = batch["pricing"]
    first = rows[0]
    issued = single(rows, "issued")
    try:
        day = date.fromisoformat(issued + "-01" if monthly else issued)
    except ValueError as exc:
        raise SaleError("Revisa la fecha o el periodo AAAA-MM.") from exc
    if day > today() or (day.isoformat()[:7] if monthly else day.isoformat()) != issued:
        raise SaleError("Se requiere una fecha válida no futura.")
    if any(clean(r["currency"] or batch["currency"]) != "PEN" for r in rows):
        raise SaleError("Solo se admiten importes PEN.")
    branch = first["branch"]
    repo.check_period(branch, issued[:7], monthly)
    documents = positive(first["documents"]) if monthly else (1 if first["document"] else None)
    if monthly and (len(rows) != 1 or any(first[k] for k in ("code","quantity","price","document","tax","paid","customer","method"))):
        raise SaleConflict("Usa una sola fila de resumen por sede y mes.")
    if len(rows) > 1:
        lines = [r["line"] or r["code"] for r in rows]
        if not all(lines) or len(set(lines)) != len(lines) or kind == "FINAL":
            raise SaleConflict("Documento repetido. Verifica las líneas y la modalidad de precio.")
    tax = money(single(rows, "tax"))
    paid = money(single(rows, "paid"))
    total = money(single(rows, "total"))
    products, items = {}, []
    discount = 0
    amounts = []
    for r in rows:
        qty, price = positive(r["quantity"]), money(r["price"])
        off = money(r["discount"]) or 0
        discount += off
        cost = money(r["cost"])
        product = repo.historical(r["code"], issued) if r["code"] else None
        if product:
            products[r["row"]] = product["product_id"]
        if kind == "FINAL":
            if total is not None and price is not None and total != price:
                raise SaleError("Los dos importes finales no coinciden.")
            if total is None:
                total = price
        elif qty and price is not None:
            net = qty * price - off
            if net < 0:
                raise SaleError("Descuento superior al importe.")
            amounts.append(net)
            if product and price and (kind == "EXCLUDED" or not tax):
                items.append(dict(r, quantity=qty))
        if cost is not None and qty and cost * qty > 999999999999:
            raise SaleError("Costo fuera de rango.")
    if kind != "FINAL" and len(amounts) == len(rows):
        if kind == "EXCLUDED" and tax is None and total is None:
            raise SaleError("Indica el impuesto o el total para precios sin impuestos.")
        calculated = sum(amounts) + ((tax or 0) if kind == "EXCLUDED" else 0)
        if total is None:
            total = calculated
        elif total != calculated and (kind != "EXCLUDED" or tax is not None):
            raise SaleError("El total no coincide con el detalle.")
    if not total or total > 999999999999 or max(tax or 0, paid or 0) > total:
        raise SaleError("Revisa el importe de venta, impuesto y cobro.")
    method, customer = single(rows, "method"), single(rows, "customer")
    ref = clean(single(rows, "external_ref")) or None
    data = dict(first, issued=issued, currency="PEN", external_ref=ref, method=method, customer=customer,
                tax=single(rows,"tax"), paid=single(rows,"paid"), total=f"{total//100}.{total%100:02d}")
    # El contrato anterior conserva su huella y sus líneas cuando hay detalle comparable.
    if (len(items) == len(rows)
            and len(set(products.values())) == len(products)
            and sum(amounts) + (tax or 0) == total):
        prior, head, items = inspect_sale(repo, dict(data, items=items), False,
            historical_identity=dict(branch=branch, doc_type=clean(first["doc_type"]), document=clean(first["document"]),
                                     doc_key=key, external_ref=ref), lookup=False)
    else:
        items = []
        head = dict(branch=branch, issued=issued, doc_type=clean(first["doc_type"]),
                    document=first["document"], doc_key=key, currency="PEN", external_ref=ref,
                    tax=tax, paid=paid, total=total, discount=discount,
                    subtotal=total-(tax or 0)+discount, detail=False,
                    payment_status="UNKNOWN" if paid is None else "PAID" if paid == total else "PARTIAL" if paid else "UNPAID",
                    notes=dict(customer=customer, method=method))
        fingerprint = signature([head, documents, [{k:v for k,v in r.items() if k!="row" and v} for r in rows]])
        prior = None
        head.update(id=str(uuid4()), fingerprint=fingerprint, created=now(), status="CONFIRMED",
                    source="HISTORICAL", refunded=0)
    prior = repo.find_sale(head)
    payload = dict(pricing=kind)
    entry = dict(links=products if not items else {},
                 documents=documents, payload=payload)
    return prior, head, items, entry, len(products)


def review_history(repo, batch, confirm):
    groups = defaultdict(list)
    occurrences = Counter()
    statuses, messages, accepted, seen = {}, {}, [], set()
    monthly = batch["mode"] == "MONTHLY"
    originals = {r["row"]: {k:v or None for k,v in r.items()} for r in batch["rows"]}
    if len(originals) != len(batch["rows"]):
        raise SaleError("Números de fila repetidos.")
    for raw in batch["rows"]:
        r = dict(raw, branch=clean(raw["branch"] or batch["branch"]))
        if not r["branch"]:
            raise SaleError("Configura la sucursal del lote.")
        if monthly:
            if r["doc_type"]:
                raise SaleError("Un resumen mensual no tiene tipo de documento.")
            r["issued"] = r["period"] or r["issued"]
            key = "@" + r["issued"]
        elif r["document"]:
            if r["series"]:
                r["document"] = r["series"] + "-" + r["document"]
            try:
                key = identity(dict(r, doc_type=r["doc_type"] or "_"))["doc_key"]
            except SaleError:
                statuses[r["row"]] = "INCOMPLETE"
                messages[r["row"]] = "Número de documento inválido."
                continue
        else:
            digest = sha256(signature({k:v for k,v in r.items() if k!="row" and v}).encode()).hexdigest()
            occurrences[digest] += 1
            key = f"#{digest}.{occurrences[digest]}"
        groups[r["branch"], clean(r["doc_type"]), key].append(r)
    types = defaultdict(set)
    for branch, doc_type, key in groups:
        types[branch, key].add(doc_type)
    resolutions, differences, replacements = {}, {}, {}
    partial = identified = covered = total = duplicates = without = 0
    for (branch, _, key), rows in sorted(groups.items()):
        message = ""
        try:
            if "" in types[branch, key] and len(types[branch, key]) > 1:
                raise SaleConflict("Hay otro documento con el mismo número y falta el tipo.")
            prior, head, items, entry, count = prepare_history(repo, rows, batch, key)
            ref = head["external_ref"]
            if ref and ref in seen:
                raise SaleConflict("Referencia repetida en el lote.")
            seen.add(ref)
            resolution = "NEW"
            if prior:
                existing = repo.sale(prior["id"])
                removed = repo.sale_removed(prior["id"]) or existing["status"]=="CANCELLED"
                resolution = "REMOVED" if removed else "DUPLICATE" if prior["fingerprint"]==head["fingerprint"] else "UPDATE"
                changes = {k:dict(before=existing.get(k),after=head.get(k)) for k in
                           ("issued","total","tax","paid","discount","currency") if existing.get(k)!=head.get(k)}
                for k in ("customer","method"):
                    if existing.get(k)!=head["notes"].get(k):
                        changes[k]=dict(before=existing.get(k),after=head["notes"].get(k))
                if existing["items"] or items:
                    changes["items"]=dict(before=existing["items"],after=items)
                for row in rows:
                    resolutions[row["row"]]=resolution
                    differences[row["row"]]=changes
                decision = batch.get("decisions",{}).get(str(rows[0]["row"]), batch.get("on_conflict","skip"))
                allowed = (resolution=="UPDATE" and decision=="update") or (resolution=="REMOVED" and decision=="reimport")
                if allowed:
                    if existing["source"]!="HISTORICAL" or repo.sale_stock(existing["id"]):
                        raise SaleConflict("La importación histórica no reemplaza ventas operativas ni movimientos.")
                    if existing["returns"]:
                        raise SaleConflict("Concilia las devoluciones antes de reemplazar.")
                    replacements[head["id"]] = existing
                    prior = None
            else:
                for row in rows:
                    resolutions[row["row"]]=resolution
            status = "DUPLICATE" if prior else "VALID"
            if prior:
                duplicates += 1
            else:
                entry["payload"] = signature(dict(entry["payload"], rows=[
                    dict(originals[r["row"]], branch=r["branch"]) for r in rows
                ]))
                accepted.append((head, items, entry))
                total += head["total"]
                identified += count
                without += int(not count)
                costs = bool(items) and all(i["cost"] is not None for i in items)
                covered += int(costs)
                incomplete = not entry["documents"] or (not monthly and (
                    not costs or head["tax"] is None or head["paid"] is None
                    or not head["notes"]["method"] or not head["notes"]["customer"]
                ))
                if incomplete:
                    partial += 1
                    message = "Información parcial" if entry["documents"] or monthly else "Sin número. Usa una referencia para distinguir ventas idénticas."
        except (SaleError, SaleConflict) as exc:
            status = "CONFLICT" if isinstance(exc, SaleConflict) else "INCOMPLETE"
            message = str(exc)
        for r in rows:
            statuses[r["row"]] = status
            if message:
                messages[r["row"]] = message
    summary = dict(Counter(statuses.values()))
    uid = None
    if confirm:
        if set(summary) - {"VALID","DUPLICATE"}:
            raise SaleConflict("Corrige u omite las filas con errores.")
        if accepted:
            uid = str(uuid4())
            repo.record_import(dict(id=uid, mode=batch["mode"], created=now(), summary=signature(summary), rotation="[]"))
            for head, items, entry in accepted:
                if head["id"] in replacements:
                    repo.supersede_history(replacements[head["id"]],head["id"])
                repo.add_sale(dict(head,batch_id=uid),items)
                repo.add_history(dict(entry,sale_id=head["id"]))
    n = sum(e["documents"] or 0 for _,_,e in accepted)
    known = n and all(e["documents"] for _,_,e in accepted)
    return dict(resolutions=resolutions,differences=differences,batch_id=uid, summary=summary, statuses=statuses, messages=messages,
                document_count=n if known else None, detected=len(groups), documents=len(accepted), partial=partial, total=total,
                ticket=total/n if known else None, identified=identified, without=without,
                covered=covered, duplicates=duplicates, stock=0)
