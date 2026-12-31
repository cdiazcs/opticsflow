from collections import defaultdict
from datetime import date, datetime, timedelta
from decimal import ROUND_CEILING, Decimal

from ...domain.sales import LIMA, today
from .metrics import ratio


def local(value):
    if not value:
        return None
    dt = datetime.fromisoformat(value) if isinstance(value, str) else value
    return dt.astimezone(LIMA).date()


def age_band(n, cutoffs):
    if n is None:
        return "Sin fecha"
    low = 0
    for high in cutoffs:
        if n <= high:
            return f"{low}–{high}"
        low = high + 1
    return f">{cutoffs[-1]}"


def facts(repo, q):
    end = today()
    start = end - timedelta(days=q["window"] - 1)
    epoch = date(1970, 1, 1)
    rows = repo.stock_facts(
        dict(
            q,
            lo=(start - epoch).days,
            hi=(end - epoch).days + 1,
            start=start.isoformat(),
            end=end.isoformat(),
            **{"d" + str(n): (end - timedelta(days=n - 1)).isoformat() for n in (30, 60, 90)},
        )
    )
    for r in rows:
        first = local(r.pop("first_in"))
        last = local(r.pop("last_move"))
        zero = local(r.pop("last_zero"))
        sale = date.fromisoformat(r["last_sale"]) if r["last_sale"] else None
        r["age"] = (end - first).days if first else None
        r["days_idle"] = (end - last).days if last else None
        r["days_since_sale"] = (end - sale).days if sale else None
        r["band"] = age_band(r["days_since_sale"], q["cutoffs"])
        r["stockout"] = r["stock"] == 0 or bool(zero and zero >= start)
        r["new"] = first is None or first > start
        for k in ("units", "selling_days", "u30", "u60", "u90"):
            r[k] = int(r[k] or 0)
        stock_days = r.pop("stock_days")
        r["turnover"] = (
            ratio(r["units"] * q["window"], stock_days)
            if q["verified"] and not (r["new"] or r["stockout"])
            else None
        )
        price = Decimal(str(r.pop("price")))
        r["price_band"] = (
            "<100"
            if price < 100
            else "100–299"
            if price < 300
            else "300–599"
            if price < 600
            else "600+"
        )
        r["potential"] = int(price * 100) * r["stock"] if r["stock"] is not None else None
        base = r.pop("base")
        qty = r.pop("quantity")
        fallback=r.pop("opening_cost")
        r["unit_cost"] = int(round(Decimal(str(base)) * 100 / qty)) if qty else fallback
        override=r.pop("override_cost",None)
        if r.pop("override_code",None):
            r["unit_cost"]=override
        r["estimated_value"] = (
            r["unit_cost"] * r["stock"]
            if r["unit_cost"] is not None and r["stock"] is not None
            else None
        )
    return rows


def recommend(row, q):
    days = q["window"]
    stock = row["stock"]
    units = row["units"]
    rate = Decimal(units) / days
    position = stock + q["pending"] if stock is not None else None
    reorder = rate * q["lead"] + q["safety"]
    target = rate * (q["lead"] + q["review"]) + q["safety"]
    qty = None
    observable = stock is not None and not row["stockout"] and not row["new"]
    if row.get("label") == "Sin atribuir":
        why = "Grupo sin trazabilidad"
    elif stock is None:
        why = "Saldo físico sin verificar"
    elif row["stockout"]:
        why = "Hubo quiebre de stock. Demanda censurada"
    elif row["new"]:
        why = "Historial de existencias insuficiente"
    elif not q["verified"]:
        why = "Confirma la cobertura diaria del período"
    elif not units:
        why = "Sin demanda observada. Revisar disponibilidad"
    elif row["selling_days"] < 2:
        why = "Demanda concentrada en un solo día. Revisar grupo"
    else:
        qty = (
            int(
                (max(Decimal(0), target - position) / q["pack"]).to_integral_value(
                    rounding=ROUND_CEILING
                )
            )
            * q["pack"]
        )
        why = "Objetivo de cobertura menos posición" if qty else "Posición suficiente"
    return dict(
        row,
        target=round(float(target),3) if observable else None,window=days,
        position=position,
        daily=round(float(rate), 5) if observable else None,
        coverage=ratio(stock * days, units) if observable else None,
        reorder=round(float(reorder), 3) if observable else None,
        suggested=qty,
        priority="Lenta" if observable and q["verified"] and not units and stock else "Revisar"
        if qty is None
        else "Alta"
        if qty and position <= reorder
        else "Media"
        if qty
        else "Baja",
        investment=qty * row["unit_cost"]
        if qty is not None and row["unit_cost"] is not None
        else None,
        reason=why,
    )


def grouped(rows, dimension):
    if dimension == "code":
        return rows
    groups = defaultdict(list)
    for row in rows:
        groups[row[dimension] or "Sin atribuir"].append(row)
    output = []
    for label, items in groups.items():
        data = dict(
            label=label,
            brand=label,
            model=f"{len(items)} variantes",
            code=label,
            new=any(i["new"] for i in items),
            stockout=any(i["stockout"] for i in items),
            selling_days=max(i["selling_days"] for i in items),
            unit_cost=None,
        )
        for k in ("stock", "units", "u30", "u60", "u90"):
            data[k] = sum(i[k] for i in items) if all(i[k] is not None for i in items) else None
        output.append(data)
    return output
