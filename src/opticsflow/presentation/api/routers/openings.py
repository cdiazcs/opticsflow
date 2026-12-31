import json
from datetime import date
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Form, Query, UploadFile
from pydantic import BaseModel, ConfigDict, Field

from ....application import opening
from ....domain.sales import SaleError
from ....infrastructure.excel.sales_reader import preview
from ..dependencies import Repo

router = APIRouter(prefix="/inventory", tags=["Aperturas"])
ALIASES = dict(
    code="CODIGO|CODIGO COMERCIAL|CODIGO PRODUCTO",
    sku="SKU",
    categoria="CATEGORIA",
    marca="MARCA",
    modelo="MODELO",
    color="COLOR|CARACTERISTICA",
    talla="TALLA|CALIBRE",
    description="DESCRIPCION",
    cost="PRECIO COMPRA|PRECIO DE COMPRA|COSTO|UPCOMPRA",
    precio="PRECIO|PRECIO VENTA|PRECIO DE VENTA|PVENTA|VENTA",
    presentation="PRESENTACION",
    total_cost="TOTAL COSTO",
    copias="COPIAS|CANT|COPIAS DE ETIQUETA",
    quantity="CANTIDAD|STOCK|EXISTENCIAS",
    supplier="PROVEEDOR",
    branch="SUCURSAL|TIENDA",
    cutoff="FECHA DE CORTE|FECHA CORTE",
)


class Row(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True, str_max_length=160)
    code: str = ""
    sku: str = ""
    categoria: str = ""
    marca: str = ""
    modelo: str = ""
    color: str = ""
    talla: str = ""
    description: str = ""
    total_cost: str = ""
    presentation: str = ""
    copias: str = ""
    cost: str = ""
    precio: str = ""
    quantity: str = ""
    supplier: str = ""
    branch: str = ""
    cutoff: str = ""


class Batch(BaseModel):
    rows: list[Row] = Field(min_length=1, max_length=5000)
    mode: Literal["catalog", "stock", "both"]
    branch: str
    cutoff: date


class Reason(BaseModel):
    reason: Annotated[str, Field(min_length=1, max_length=160, pattern=r"\S")]


class Count(Reason):
    code: str
    quantity: Annotated[int, Field(strict=True, ge=0, le=999999999)]
    key: UUID


@router.post("/import/preview")
def read(
    file: UploadFile,
    sheet: str = Form(""),
    mapping: str = Form("{}"),
    header: int = Form(0, ge=0, le=5000),
):
    raw = file.file.read(8500001)
    if len(raw) > 8500000:
        raise SaleError("Archivo demasiado grande")
    try:
        fields = json.loads(mapping)
    except ValueError:
        raise SaleError("Mapeo inválido")
    if not isinstance(fields, dict):
        raise SaleError("Mapeo inválido")
    result = preview(raw, file.filename or "", sheet, header, fields, ALIASES)
    result["numbers"] = [row["row"] for row in result.get("rows", [])]
    for row in result.get("rows", []):
        if not row.get("categoria"):
            words = set(row.get("description", "").upper().split()) & {
                "MUJER",
                "HOMBRE",
                "NIÑA",
                "NIÑO",
                "UNISEX",
            }
            if len(words) == 1:
                row["categoria"] = words.pop()
        row.pop("row")
    return result


@router.post("/import/validate")
def validate(data: Batch, repo: Repo):
    return opening.reconcile(repo, data.model_dump(mode="json"), False)


@router.post("/import/confirm")
def confirm(data: Batch, repo: Repo):
    return opening.reconcile(repo, data.model_dump(mode="json"), True)


@router.get("/import/history")
def history(repo: Repo, page: int = Query(1, ge=1, le=1000000)):
    return repo.batches(page)


@router.get("/import/{uid}/review")
def inspect(uid: UUID, repo: Repo):
    with repo.snapshot():
        batch = repo.operation(str(uid))
        if not batch:
            raise SaleError("Lote inexistente.")
        return opening.inspect_batch(repo, batch)


@router.post("/import/{uid}/reverse")
def reverse(uid: UUID, data: Reason, repo: Repo):
    return opening.reverse(repo, str(uid), data.reason)


@router.post("/counts")
def count(data: Count, repo: Repo):
    return opening.count(repo, **dict(data.model_dump(), key=str(data.key)))


@router.get("/import/template")
def template():
    from io import BytesIO

    from fastapi import Response
    from openpyxl import Workbook

    book = Workbook()
    book.active.append(list(ALIASES))
    book.active.freeze_panes = "A2"
    book.active.column_dimensions["A"].number_format = "@"
    buf = BytesIO()
    book.save(buf)
    book.close()
    return Response(
        buf.getvalue(),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )
