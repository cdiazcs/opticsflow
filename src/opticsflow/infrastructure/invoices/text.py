"""Perfiles por estructura, sin datos de emisores ni correlativos predefinidos."""

import re
from datetime import datetime

from ...domain.purchases import InvoiceError

MONEY = r"(?:S/\.?\s*)?([\d.,]+[.,]\d{2,6})"
ROW = re.compile(r"^(\d+(?:[.,]0+)?)\s+(?:UND?S?\.?|UNIDAD(?:ES)?|NIU|PZA|EA|U)\s+(.+)$", re.I)


def decimal(raw):
    if "," in raw and "." in raw:
        grouping = "," if raw.rfind(".") > raw.rfind(",") else "."
        raw = raw.replace(grouping, "")
    return raw.replace(",", ".")


def date(raw):
    for fmt in ("%d/%m/%Y", "%d-%m-%Y", "%Y-%m-%d"):
        try:
            return datetime.strptime(raw, fmt).date().isoformat()
        except ValueError:
            continue
    return ""


def sku_profile(body):
    row = re.fullmatch(r"([\w./-]+)\s+(.+?)\s+" + MONEY + r"\s+" + MONEY, body)
    if row:
        return dict(
            sku=row[1],
            description=row[2],
            cost=decimal(row[3]),
            base=decimal(row[4]),
            basis="gross",
        )


def optical_profile(body):
    row = re.fullmatch(r"(.+?)\s+(\S+)\s+(\d{2,3})\s+" + MONEY + r"\s+([\d.,]+)\s+" + MONEY, body)
    if not row:
        return
    parts = re.split(r"\s{2,}|\s*\|\s*", row[1], maxsplit=1)
    if len(parts) < 2:
        parts = re.split(r"\s+(?=[A-Z0-9-]+\s+\d[\w-]*$)", row[1], maxsplit=1)
    return dict(
        description=row[1],
        brand=parts[0] if len(parts) == 2 else "",
        model=parts[-1] if len(parts) == 2 else "",
        color=row[2],
        size=row[3],
        cost=decimal(row[4]),
        discount=decimal(row[5]),
        base=decimal(row[6]),
        basis="net",
    )


PROFILES = {"sku": sku_profile, "optical": optical_profile}


def parse_text(pages, source):
    text = "\n".join(t for t, _ in pages)
    if not text.strip():
        raise InvoiceError(
            "No se reconoció texto. Prueba con otra imagen o usa el registro manual."
        )

    def field(pattern):
        m = re.search(pattern, text, re.I | re.M)
        return m[1].strip() if m else ""

    def money(label):
        return decimal(field(r"^\s*(?:" + label + r")\s*[:.]?\s*" + MONEY + r"\s*$"))

    identifier = field(r"\b([A-Z][A-Z0-9]{2,5}\s*-\s*\d{1,16})\b")
    series, _, number = identifier.replace(" ", "").partition("-")
    warnings = []
    if source == "OCR":
        warnings.append(
            "OCR local. Verifica todos los campos y las líneas omitidas antes de confirmar."
        )
    items = []
    profile = "sku"
    for page, (content, confidence) in enumerate(pages, 1):
        pending = None
        for n, raw in enumerate(content.splitlines(), 1):
            if len(raw) > 3000:
                raise InvoiceError("La línea extraída es demasiado larga para el lector de tablas.")
            line = raw.strip()
            if not line:
                continue
            if "CANT" in line.upper() and ("PRECIO" in line.upper() or "UNIDAD" in line.upper()):
                profile = (
                    "optical" if "CALIBRE" in line.upper() or "COLOR" in line.upper() else "sku"
                )
                continue
            if re.match(
                r"^(?:IGV|I\.G\.V|SUB\s*TOTAL|TOTAL|OP\.|BASE |DESCUENTO|P[ÁA]GINA|RUC|FACTURA|FECHA)",
                line,
                re.I,
            ):
                pending = None
                continue
            row = ROW.match(line)
            if row:
                pending = dict(
                    quantity=decimal(row[1]), page=page, line=n, original=raw, confidence=confidence
                )
                items.append(pending)
                body = row[2]
            elif pending and "cost" not in pending:
                if len(pending["original"]) + len(raw) > 3000:
                    pending = None
                    warnings.append("Descripción extensa. Verifica las filas no reconocidas.")
                    continue
                pending["original"] += "\n" + raw
                body = pending.get("description", "") + " " + line
            else:
                if (
                    items
                    and items[-1]["page"] == page
                    and raw.startswith("    ")
                    and not re.search(r"\d[.,]\d{2}", line)
                ):
                    items[-1]["description"] = items[-1].get("description", "") + " " + line
                    items[-1]["original"] += "\n" + raw
                continue
            parsed = PROFILES[profile](body)
            if parsed:
                pending.update(parsed)
                pending = None
            else:
                pending["description"] = body
    if not items or any("cost" not in item for item in items):
        warnings.append("Tabla incompleta. Completa o agrega las líneas que falten.")
    if items:
        warnings.append("Comprueba si el costo unitario incluye impuestos y revisa descuentos.")
    return dict(
        source=source,
        supplier=dict(
            ruc=field(r"R\.?U\.?C\.?\s*(?:N[°º])?\s*:?\s*(\d{11})"),
            name=field(r"^\s*(?:RAZ[ÓO]N SOCIAL|EMISOR)\s*:\s*(.+)$"),
        ),
        series=series,
        number=number,
        issued=date(field(r"(?:EMISI[ÓO]N|FECHA)\s*:?\s*([\d/-]+)")),
        due=date(field(r"VENCIMIENTO\s*:?\s*([\d/-]+)")),
        currency="PEN" if re.search(r"\bPEN\b|S/|\bSOLES\b", text, re.I) else "",
        payment=field(r"(?:CONDICI[ÓO]N|FORMA) DE PAGO\s*:\s*(.+)$"),
        subtotal=money(r"SUB\s*TOTAL|BASE GRAVADA|OP\.? GRAVADA"),
        discount=money("DESCUENTO"),
        tax=money(r"I\.?G\.?V\.?"),
        total=money("TOTAL|IMPORTE TOTAL|TOTAL A PAGAR"),
        items=items,
        warnings=warnings,
        pages=[dict(page=i, text=t[:20000], confidence=c) for i, (t, c) in enumerate(pages, 1)],
    )
