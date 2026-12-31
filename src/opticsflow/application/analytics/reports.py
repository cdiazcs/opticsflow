from ...domain.sales import SaleError, today
from .metrics import period, ranking, summary, trend
from .replenishment import facts, grouped, recommend


def report(repo, name, q, export=False):
    current = name in ("inventory-aging", "replenishment", "inventory")
    start, end = period(q["period"], q["since"], q["until"])
    if current:
        from datetime import timedelta

        end = today()
        start = end - timedelta(days=q["window"] - 1)
    q = dict(q, since=start.isoformat(), until=end.isoformat())
    result = dict(
        since=start, until=end, report=name, unit="PEN_CENTS", source=q["source"] or "TODAS"
    )
    with repo.snapshot():
        stats, days = summary(repo, q, start, end)
        result.update(warnings=stats["warnings"], summary=stats)
        if name in ("summary", "data-quality", "sales"):
            if name == "summary":
                from decimal import Decimal

                inventory = facts(repo, q)
                result["methods"] = repo.payment_mix(q)
                result["customers"] = repo.customer_mix(q)
                filtered = any(
                    q.get(k) for k in ("branch", "code", "brand", "category", "model", "source")
                )
                purchases = None if filtered else repo.period_purchases(q)
                stats["purchases"] = (
                    None if purchases is None else int(Decimal(str(purchases)) * 100)
                )
                if filtered:
                    result["warnings"].append(
                        "Compras sin atribución comparable a los filtros. Stock global actual."
                    )
                if any(r["stock"] is None for r in inventory):
                    result["warnings"].append(
                        "Hay fichas sin saldo verificado. Los totales globales incompletos se omiten."
                    )
                costs = [
                    r["estimated_value"] for r in inventory if r["estimated_value"] is not None
                ]
                result["slow"] = [
                    dict(label=r["code"], days=r["days_since_sale"])
                    for r in sorted(
                        (
                            r
                            for r in inventory
                            if r["days_since_sale"] is not None and (r["stock"] or 0) > 0
                        ),
                        key=lambda r: -r["days_since_sale"],
                    )[:10]
                ]
                known = [i for i in inventory if i["stock"] is not None]
                candidates = [recommend(i, q) for i in known]

                def complete(k):
                    return (
                        sum(i[k] for i in inventory)
                        if inventory and all(i[k] is not None for i in inventory)
                        else None
                    )

                result["inventory"] = dict(
                    known_value=sum(costs) if costs else None,
                    cost_coverage=len(costs),
                    idle=sum(
                        (r["stock"] or 0) > 0 and (r["days_idle"] or 0) >= 90 for r in inventory
                    ),
                    available=complete("stock"),
                    potential=complete("potential"),
                    estimated_value=complete("estimated_value"),
                    depleted=sum(i["stock"] == 0 for i in known),
                    critical=sum(0 < i["stock"] <= q["critical"] for i in known),
                    unknown=len(inventory) - len(known),
                    tracked=len(known),
                    suggested=sum(i["suggested"] or 0 for i in candidates)
                    if any(i["suggested"] is not None for i in candidates)
                    else None,
                )
            return result
        if current:
            rows = facts(repo, q)
            if name == "replenishment":
                if q["pending"] and not q.get("code"):
                    raise SaleError("Indica una sola variante para descontar pedidos en tránsito.")
                rows = [recommend(i, q) for i in grouped(rows, q["group"])]
                result["warnings"].append(
                    "La disponibilidad es global. Costos indicativos según última base de compra. Verifica pedidos en tránsito."
                )
                if not q["verified"]:
                    result["warnings"].append(
                        "Sin cobertura confirmada se muestran promedios observados, sin sugerir compras."
                    )
                if q["group"] != "code":
                    result["warnings"].append(
                        "Agrupación conservadora. No se suman días de venta coincidentes."
                    )
            else:
                result["warnings"].append(
                    "Edad desde primera entrada registrada. No equivale a edad física de cada pieza."
                )
                if q["idle"]:
                    rows = [
                        r
                        for r in rows
                        if (r["stock"] or 0) > 0 and (r["days_idle"] or 0) >= q["idle"]
                    ]
                from collections import Counter

                from .replenishment import age_band

                result["ages"] = dict(Counter(age_band(i["age"], q["cutoffs"]) for i in rows))
                result["bands"] = dict(Counter(i["band"] for i in rows))
            if q["sort"]:
                key = q["sort"]
                rows.sort(
                    key=lambda r: (
                        r.get(key) is None,
                        -(r.get(key) or 0) if q["desc"] else r.get(key) or 0,
                    )
                )
        elif name == "sales-trend":
            rows = trend(days, q["grain"])
        else:
            dim = {"top-brands": "brand", "categories": "category"}.get(name, q["dimension"])
            rows = ranking(repo.ranking(q, dim), q["metric"], q["a"], q["b"], name == "abc")
            if name == "abc":
                result["warnings"].append(
                    "ABC sobre contribuciones positivas disponibles. Los empates se clasifican juntos."
                )
            if dim in ("supplier", "material") and any(r["label"] == "Sin atribuir" for r in rows):
                result["warnings"].append(
                    "Sin atribuir agrupa líneas sin evidencia de esta dimensión."
                )
        result.update(total=len(rows), page=q["page"])
        offset = (q["page"] - 1) * q["size"]
        result["items"] = rows if export else rows[offset : offset + q["size"]]
        return result
