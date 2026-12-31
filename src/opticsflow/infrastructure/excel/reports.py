import csv
from datetime import datetime
from io import BytesIO, StringIO

from openpyxl import Workbook

from ...domain.sales import LIMA


def safe(value):
    if isinstance(value, str) and value.lstrip().startswith(("=", "+", "-", "@", "\t", "\r")):
        return "'" + value
    return value


def render(report, query, fmt, selection):
    rows = report["items"]
    if selection:
        rows = [
            dict(
                r,
                adjusted=selection[r["code"]],
                adjusted_investment=r["unit_cost"] * selection[r["code"]]
                if r.get("unit_cost") is not None
                else None,
            )
            for r in rows
            if r.get("code") in selection
        ]
    names = list(dict.fromkeys(k for r in rows for k in r))
    data = [
        ["OpticsFlow", report["report"]],
        ["Desde", str(report["since"]), "Hasta", str(report["until"])],
        ["Generado", datetime.now(LIMA).isoformat()],
        ["Fuente", report["source"]],
        ["Importes", "Céntimos PEN"],
        ["Filtros", str({k: v for k, v in query.items() if v not in (None, "")})],
        *[["Aviso", w] for w in report["warnings"]],
        ["Registros", len(rows)],
        names,
    ]
    data.extend([[safe(r.get(k)) for k in names] for r in rows])
    additive = {
        "adjusted_investment",
        "units",
        "net",
        "refunds",
        "discounts",
        "documents",
        "stock",
        "investment",
        "suggested",
        "adjusted",
        "potential",
        "revenue",
        "margin",
        "estimated_value",
    }
    data.append(["Totales"])
    data.append(
        [
            sum(r[k] for r in rows)
            if k in additive and all(r.get(k) is not None for r in rows)
            else None
            for k in names
        ]
    )
    if fmt == "csv":
        buf = StringIO()
        writer = csv.writer(buf, delimiter=";", quoting=csv.QUOTE_ALL)
        writer.writerows(data)
        return buf.getvalue().encode("utf-8-sig")
    book = Workbook(write_only=True)
    sheet = book.create_sheet("Informe")
    for row in data:
        sheet.append(row)
    output = BytesIO()
    book.save(output)
    return output.getvalue()
