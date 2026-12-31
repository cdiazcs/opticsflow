"""Lectores de reportes sin persistencia de archivos ni columnas de clientes."""

import csv
import io
import unicodedata
import zipfile
from datetime import datetime
from pathlib import Path
from xml.etree.ElementTree import ParseError

import xlrd
from defusedxml.common import DefusedXmlException
from openpyxl import load_workbook

from ...domain.sales import SaleError

ALIASES = {
    "series": "SERIE",
    "line": "LINEA",
    "period": "PERIODO|MES",
    "documents": "DOCUMENTOS|CANTIDAD DOCUMENTOS",

    "document": "DOCUMENTO|NUMERO|COMPROBANTE|NRO DOCUMENTO|NRO COMPROBANTE",
    "external_ref": "REFERENCIA|ID VENTA|ID EXTERNO",
    "doc_type": "TIPO|TIPO DOCUMENTO",
    "branch": "SUCURSAL|SEDE|TIENDA",
    "issued": "FECHA|FECHA EMISION|FECHA DE EMISION",
    "code": "CODIGO|CODIGO PRODUCTO|CODIGO INTERNO|SKU",
    "quantity": "CANTIDAD|UNIDADES|CANT|VENDIDOS",
    "price": "PRECIO|PRECIO UNITARIO|PVENTA",
    "discount": "DESCUENTO|DSCTO",
    "total": "IMPORTE|IMPORTE DE VENTA|TOTAL|IMPORTE TOTAL|TOTAL DOCUMENTO",
    "method":"METODO PAGO|METODO DE PAGO|FORMA DE PAGO",
    "paid": "PAGADO|COBRADO|TOTAL COBRADO|COBROS",
    "tax": "IGV|IMPUESTO|IMPUESTOS",
    "currency": "MONEDA",
    "cost": "COSTO HISTORICO|COSTO UNITARIO HISTORICO",
    "material": "MATERIAL",
    "supplier": "PROVEEDOR",
}


def csv_rows(raw, sheet):
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = raw.decode("cp1252")
    if not sheet:
        return ["CSV"]
    if sheet != "CSV":
        raise SaleError("Hoja inexistente.")
    first = text[:4096]
    sep = max(
        [";", ",", "\t"], key=lambda s: sum(line.count(s) for line in first.splitlines()[:10])
    )
    return limited(csv.reader(io.StringIO(text), delimiter=sep))


def formatted(c):
    fmt = c.number_format or ""
    if isinstance(c.value, int) and fmt and not fmt.strip("0"):
        return str(c.value).zfill(min(160, len(fmt)))
    return c.value


def xlsx_rows(raw, sheet):
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        if sum(x.file_size for x in z.infolist()) > 60000000:
            raise SaleError("Libro demasiado grande.")
    wb = load_workbook(io.BytesIO(raw), read_only=True, data_only=True)
    try:
        return (
            [s for s in wb.sheetnames if norm(s) not in ("GUIA","INSTRUCCIONES","AYUDA")]
            if not sheet
            else limited([formatted(c) for c in row] for row in wb[sheet].iter_rows(max_col=60))
        )
    finally:
        wb.close()


def xls_rows(raw, sheet):
    wb = xlrd.open_workbook(file_contents=raw, on_demand=True)
    try:
        if not sheet:
            return [s for s in wb.sheet_names() if norm(s) not in ("GUIA", "INSTRUCCIONES", "AYUDA")]
        ws = wb.sheet_by_name(sheet)
        return limited(
            (
                [
                    xlrd.xldate_as_datetime(c.value, wb.datemode)
                    if c.ctype == xlrd.XL_CELL_DATE
                    else c.value
                    for c in ws.row(i)[:60]
                ]
                for i in range(ws.nrows)
            )
        )
    finally:
        wb.release_resources()


def limited(rows):
    result = []
    for i, row in enumerate(rows, 1):
        if i > 5000:
            raise SaleError("Máximo 5000 filas por hoja.")
        result.append(row[:60])
    return result


READERS = {".xlsx": xlsx_rows, ".xls": xls_rows, ".csv": csv_rows}


def cell(v):
    if isinstance(v, datetime):
        return v.date().isoformat()
    if isinstance(v, float) and v.is_integer():
        return str(int(v))
    return str(v if v is not None else "").strip()


def norm(v):
    text = unicodedata.normalize("NFKD", cell(v)).encode("ascii", "ignore").decode()
    return " ".join(text.upper().replace("_", " ").replace(".", "").split())


def preview(raw, name, sheet, header, mapping, aliases=ALIASES, customers=False):
    if customers:
        aliases = dict(aliases, customer="CLIENTE")
    lookup={v:k for k, values in aliases.items() for v in [*values.split("|"), k.upper()]}
    reader = READERS.get(Path(name).suffix.lower())
    if not reader:
        raise SaleError("Elige un XLS, XLSX o CSV.")
    try:
        rows = reader(raw, sheet)
    except (
        ValueError,
        KeyError,
        IndexError,
        OSError,
        zipfile.BadZipFile,
        ParseError,
        DefusedXmlException,
        xlrd.XLRDError,
        csv.Error,
    ) as exc:
        raise SaleError("Revisa el archivo y la hoja.") from exc
    if not sheet:
        return dict(sheets=rows)
    if not rows or header > len(rows):
        raise SaleError("No se encontró el encabezado.")
    header = header or 1 + max(
        range(min(25, len(rows))), key=lambda i: sum(norm(v) in lookup for v in rows[i])
    )
    fields = [norm(v) for v in rows[header - 1]]
    while fields and not fields[-1]:
        fields.pop()
    if not mapping:
        for i, v in enumerate(fields):
            if v in lookup:
                mapping.setdefault(lookup[v], i)
    if len(set(mapping.values())) != len(mapping) or any(
        k not in aliases or type(i) != int or not 0 <= i < len(fields) for k, i in mapping.items()
    ):
        raise SaleError("Cada campo necesita una columna diferente.")
    output = []
    for i, row in enumerate(rows[header:], header + 1):
        data = {k: cell(row[j]) if j < len(row) else "" for k, j in mapping.items()}
        if not any(data.values()):
            continue
        if data.get("code", "").isdigit():
            data["code"] = data["code"].zfill(8)
        for fmt in ("%d/%m/%Y", "%d-%m-%Y"):
            try:
                data["issued"] = datetime.strptime(data.get("issued", ""), fmt).date().isoformat()
            except ValueError:
                pass
        output.append(dict(row=i, **data))
    return dict(header=header, columns=[x[:60] for x in fields], mapping=mapping, rows=output)


def template_bytes(mode):
    from openpyxl import Workbook
    from openpyxl.utils import get_column_letter

    headings, guide = {
        "HISTORICAL": ("FECHA IMPORTE TIPO_DOCUMENTO SERIE NUMERO CLIENTE LINEA CODIGO CANTIDAD PRECIO_UNITARIO DESCUENTO METODO_PAGO SUCURSAL IMPUESTO COBRADO REFERENCIA COSTO_HISTORICO MATERIAL PROVEEDOR",
                       "Solo fecha e importe final. Si usas PRECIO_UNITARIO en su lugar, elige su interpretación. No dupliques el impuesto."),
        "OPERATIONAL": ("FECHA SUCURSAL TIPO_DOCUMENTO NUMERO MONEDA CODIGO CANTIDAD PRECIO_UNITARIO IMPUESTO DESCUENTO TOTAL COBRADO METODO_PAGO REFERENCIA COSTO_HISTORICO",
                        "Completa hasta IMPUESTO inclusive. Precio sin impuestos, moneda PEN, impuesto total explícito. Requiere stock."),
        "MONTHLY": ("PERIODO TOTAL DOCUMENTOS SUCURSAL",
                    "Usa AAAA-MM e importe total. Documentos es opcional. No combines con documentos del mismo mes y sede."),
    }[mode]
    book = Workbook()
    page = book.active
    page.title = "Ventas"
    page.append(headings.split())
    page.freeze_panes = "A2"
    for i, name in enumerate(headings.split(), 1):
        col = page.column_dimensions[get_column_letter(i)]
        col.width = max(17, len(name)+3)
        if name in ("NUMERO","SERIE","CODIGO","PERIODO"):
            col.number_format = "@"
    help_page = book.create_sheet("Instrucciones")
    help_page.column_dimensions["A"].width = 140
    for line in (guide, "Fecha AAAA-MM-DD. Conserva números y códigos como texto. Importes en soles sin separador de miles.",
                 "Deja vacíos los datos desconocidos. Un método de pago no acredita un cobro."):
        help_page.append([line])
    output = io.BytesIO()
    book.save(output)
    return output.getvalue()
