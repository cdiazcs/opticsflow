"""Agregados por fecha de emisión. Importes internos en céntimos."""

from calendar import monthrange
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal
from itertools import groupby

from ...domain.sales import SaleError, today


def period(name, start=None, end=None):
    day = today()
    if name == "custom":
        if not start or not end:
            raise SaleError("Elige ambas fechas.")
    elif name == "previous":
        end = day.replace(day=1) - timedelta(days=1)
        start = end.replace(day=1)
    else:
        end = day
        if name in ("today", "7", "30", "60", "90"):
            start = end - timedelta(days=0 if name == "today" else int(name) - 1)
        else:
            length = {"month": 1, "bimester": 2, "quarter": 3, "semester": 6, "year": 12}[name]
            start = date(day.year, 1 + (day.month - 1) // length * length, 1)
    if end < start or end > day or (end - start).days > 3660 or start.year < 1900:
        raise SaleError("Elige un rango pasado de hasta diez años.")
    return start, end


def bucket(day, grain):
    if grain == "day":
        return day.isoformat()
    if grain == "week":
        return day.strftime("%G-W%V")
    if grain == "month":
        return day.strftime("%Y-%m")
    if grain == "bimester":
        return f"{day.year}-B{1 + (day.month - 1) // 2}"
    return str(day.year)


def ratio(n, d):
    return (
        float((Decimal(n) / Decimal(d)).quantize(Decimal(".01"), rounding=ROUND_HALF_UP))
        if d and n is not None
        else None
    )


def totals(rows):
    def add(k):
        return sum(int(r.get(k) or 0) for r in rows)

    n = len(rows)
    documents = None if add("unidentified") else add("documents")
    missing = add("aggregated")
    known = n and not missing and not add("missing_cost") and not add("missing_tax")
    margin = add("line_net") - add("costs") if known else None
    paid = n and not add("missing_payment") and rows[0]["paid"] is not None
    return dict(
        documents=documents,
        covered=add("covered"),
        unidentified=add("unidentified"),
        net=add("net") if n else None,
        gross=add("gross") if n and not add("missing_tax") else None,
        discounts=add("discount") if n and not missing else None,
        refunds=add("refunds") if n else None,
        units=add("units") if n and not missing else None,
        known_units=add("units") if add("covered") or (documents or 0) > missing else None,
        returned=add("returned") if n and not missing else None,
        ticket=ratio(add("net"), documents),
        paid=add("paid") if paid else None,
        due=add("due") if paid else None,
        aggregated=missing,
        costs=add("costs") if known else None,
        margin=margin,
        margin_pct=ratio(100 * margin, add("line_net")) if known else None,
        missing_cost=add("missing_cost"),
        missing_tax=add("missing_tax"),
        missing_payment=add("missing_payment"),
    )


def summary(repo, q, start, end):
    days = (end - start).days + 1
    previous = start - timedelta(days=days)
    data = repo.daily(dict(q, since=previous.isoformat()[:7], until=end.isoformat()))

    def within(start_day, end_day):
        selected = []
        for row in data:
            monthly = len(row["issued"]) == 7
            first = date.fromisoformat(row["issued"] + ("-01" if monthly else ""))
            last = first.replace(day=monthrange(first.year, first.month)[1]) if monthly else first
            if start_day <= first and last <= end_day:
                selected.append(dict(row, issued=first.isoformat(), monthly=monthly))
        return selected

    prior = totals(within(previous, start - timedelta(days=1)))
    rows = within(start, end)
    result = totals(rows)
    change = (
        ratio((result["net"] - prior["net"]) * 100, prior["net"])
        if result["net"] is not None and prior["net"]
        else None
    )
    warnings = []
    if any(len(r["issued"]) == 7 for r in data):
        warnings.append("Los resúmenes solo cuentan en meses completos y no se distribuyen por día o semana.")
    if result["unidentified"]:
        warnings.append("Falta identificación documental. Ticket promedio no disponible.")
    if end == today():
        warnings.append("Incluye el día en curso.")
    if len(rows) < days:
        warnings.append("Hay días sin documentos. La cobertura temporal no está verificada.")
    if result["aggregated"]:
        warnings.append("Hay comprobantes sin detalle. Los rankings solo cubren líneas conocidas.")
    if result["missing_cost"] or result["missing_tax"]:
        warnings.append("Faltan costos o impuestos comparables.")
    if result["missing_payment"]:
        warnings.append("Faltan datos de cobro.")
    if any(q.get(k) for k in ("brand", "category", "model", "code")):
        warnings.append(
            "Filtro de producto. Importes netos de línea sin impuestos. Cobros no atribuibles."
        )
    return dict(
        result,
        previous=prior["net"],
        previous_since=previous,
        previous_until=start - timedelta(days=1),
        variation=change,
        days_with_sales=sum(not r["monthly"] for r in rows),
        warnings=warnings,
    ), rows


def trend(rows, grain):
    if grain in ("day","week"):
        rows = [r for r in rows if not r.get("monthly")]
    return [
        dict(period=k, **totals(list(g)))
        for k, g in groupby(rows, lambda r: bucket(date.fromisoformat(r["issued"]), grain))
    ]


def ranking(rows, metric, a, b, abc=False):
    if not 0 < a < b < 100:
        raise SaleError("Se requiere 0 < A < B < 100.")
    for row in rows:
        row["label"] = row["label"] or "Sin atribuir"
        row["margin"] = None if row["missing"] else int(row["revenue"]) - int(row["costs"] or 0)
        row["costs"] = None if row["missing"] else int(row["costs"] or 0)
        row["revenue"] = int(row["revenue"])
        row["units"] = int(row["units"])
        row["margin_pct"] = (
            ratio(100 * row["margin"], row["revenue"]) if row["margin"] is not None else None
        )
    rows.sort(key=lambda r: (r[metric] is None, -(r[metric] or 0), r["label"]))
    if abc:
        total = sum(max(0, r[metric] or 0) for r in rows)
        acc = 0
        for value, group in groupby(rows, lambda r: r[metric]):
            label = "A" if acc * 100 < a * total else "B" if acc * 100 < b * total else "C"
            for row in group:
                acc += max(0, value or 0)
                row.update(
                    abc=label if value and value > 0 else None, cumulative=ratio(acc * 100, total)
                )
    return rows
