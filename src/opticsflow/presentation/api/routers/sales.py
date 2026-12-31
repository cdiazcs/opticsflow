import json
from datetime import date
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Form, HTTPException, Query, UploadFile
from pydantic import Field, StringConstraints

from ....application import sales
from ....application.sales_import import review
from ....domain.products import clean
from ....domain.sales import SaleError
from ....infrastructure.excel.sales_reader import preview
from ..dependencies import Repo
from ..schemas import Input

router = APIRouter(prefix="/sales", tags=["Ventas internas"])
Text = Annotated[str, StringConstraints(strip_whitespace=True, max_length=160)]
Page = Annotated[int, Query(ge=1, le=1000000)]


class SaleItem(Input):
    code: str = Field(pattern=r"^[0-9]{8}$")
    quantity: int = Field(gt=0, le=100000)
    price: Text
    discount: Text = "0"
    cost: Text = ""
    material: Text = ""
    supplier: Text = ""


class Sale(Input):
    method: Literal["", "Efectivo", "Yape", "Plin", "Tarjeta", "Transferencia", "Mixto"] = ""
    customer: Text = ""
    branch: Text
    doc_type: Text
    document: Text
    external_ref: Text = ""
    currency: Text = "PEN"
    issued: Text
    tax: Text
    paid: Text = ""
    total: Text = ""
    items: list[SaleItem] = Field(min_length=1, max_length=300)


class SaleReturnItem(Input):
    code: str = Field(pattern=r"^[0-9]{8}$")
    quantity: int = Field(gt=0, le=100000)
    restock: bool


class Reason(Input):
    reason: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=160)]


class SaleReturn(Reason):
    key: UUID = Field(strict=False)
    items: list[SaleReturnItem] = Field(min_length=1, max_length=300)


class ImportRow(Input):
    period: Text = ""
    documents: Text = ""
    series: Text = ""
    customer: Text = ""
    line: Text = ""
    method: Text = ""
    row: int = Field(ge=1, le=5000)
    branch: Text = ""
    doc_type: Text = ""
    document: Text = ""
    external_ref: Text = ""
    issued: Text = ""
    currency: Text = ""
    tax: Text = ""
    total: Text = ""
    paid: Text = ""
    code: Text = ""
    quantity: Text = ""
    price: Text = ""
    discount: Text = ""
    cost: Text = ""
    material: Text = ""
    supplier: Text = ""


class SalesImport(Input):
    on_conflict: Literal["skip","update","reimport"] = "skip"
    decisions: dict[str, Literal["skip","update","reimport"]] = Field(default_factory=dict)
    branch: Text = "La Molina"
    currency: Text = "PEN"
    pricing: Literal["FINAL", "INCLUDED", "EXCLUDED"] = "INCLUDED"
    mode: Literal["HISTORICAL", "OPERATIONAL", "ROTATION", "MONTHLY"] = "HISTORICAL"
    layout: Literal["DETAIL", "DOCUMENT"] = "DETAIL"
    authorize_stock: bool = False
    rows: list[ImportRow] = Field(min_length=1, max_length=5000)


@router.get("")
def listing(
    repo: Repo,
    page: Page = 1,
    export: bool = False,
    since: date | None = None,
    until: date | None = None,
    branch: Text = "",
    brand: Text = "",
    model: Text = "",
    category: Text = "",
    status: Text = "",
    source: Text = "",
):
    filters = dict(
        since=str(since or ""),
        until=str(until or ""),
        branch=clean(branch),
        brand=clean(brand),
        model=clean(model),
        category=clean(category),
        status=clean(status),
        source=clean(source),
    )
    if not export:
        return repo.sales(filters, page)
    from fastapi import Response
    from ....infrastructure.excel.reports import render

    with repo.snapshot():
        rows = repo.sales(filters, None)
    report = dict(
        report="ventas",
        items=rows,
        since=since or "",
        until=until or "",
        source=source or "Todas",
        warnings=["Detalle documental. Verifica estados y reversiones."],
    )
    return Response(
        render(report, filters, "xlsx", {}),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": "attachment; filename=ventas.xlsx"},
    )


@router.post("", status_code=201)
def create(data: Sale, repo: Repo):
    return sales.create(repo, data.model_dump())


@router.post("/import/preview")
def read(
    file: UploadFile,
    sheet: str = Form(""),
    header: int = Form(0, ge=0, le=5000),
    mapping: str = Form("{}"),
    customers: bool = Form(False),
):
    raw = file.file.read(8500001)
    if len(raw) > 8500000:
        raise HTTPException(413)
    try:
        fields = json.loads(mapping)
    except ValueError as exc:
        raise SaleError("Mapeo inválido.") from exc
    if not isinstance(fields, dict):
        raise SaleError("Mapeo inválido.")
    return preview(raw, file.filename or "", sheet, header, fields, customers=customers)


@router.post("/import/validate")
def check(data: SalesImport, repo: Repo):
    with repo.snapshot():
        return review(repo, data.model_dump())


@router.post("/import/confirm")
def store(data: SalesImport, repo: Repo):
    with repo.transaction():
        return review(repo, data.model_dump(), True)


@router.get("/import/history")
def history(repo: Repo, page: Page = 1):
    return repo.import_history(page)


@router.get("/{uid}")
def detail(uid: str, repo: Repo):
    with repo.snapshot():
        return sales.get(repo, uid)


@router.post("/{uid}/confirm")
def confirm(uid: str, repo: Repo):
    return sales.confirm(repo, uid)


@router.post("/{uid}/returns")
def returns(uid: str, data: SaleReturn, repo: Repo):
    return sales.reverse(repo, uid, data.model_dump(mode="json"))


@router.post("/{uid}/cancel")
def cancel(uid: str, repo: Repo, data: Reason):
    return sales.reverse(repo, uid, reason=data.reason)


@router.post("/import/{uid}/reverse")
def reverse_import(uid: UUID, repo: Repo):
    with repo.transaction():
        return repo.reverse_history(str(uid), sales.now())


@router.get("/import/{uid}/rows")
def original_rows(uid: UUID, repo: Repo):
    entries = repo.historical_batch(str(uid))
    if not entries:
        raise SaleError("No se encontró el lote.")
    parts = [json.loads(e["payload"] or "{}") for e in entries]
    return dict(pricing=parts[0].get("pricing"), rows=sorted(
        [{k:v if v is not None else "" for k,v in row.items()}
         for part in parts for row in part.get("rows", [])], key=lambda row:row["row"]))


@router.get("/import/template/{mode}")
def template(mode: Literal["HISTORICAL","OPERATIONAL","MONTHLY"]):
    from fastapi import Response
    from ....infrastructure.excel.sales_reader import template_bytes

    return Response(template_bytes(mode), media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")


class EditSale(Sale):
    items: list[SaleItem] = Field(default_factory=list, max_length=300)
    revision: str = Field(max_length=300000)
    reason: Text


@router.get("/{uid}/edit")
def edit_data(uid: UUID, repo: Repo):
    from ....application.sale_edits import revision
    sale = sales.get(repo, str(uid))
    return dict(sale=sale, revision=revision(sale), history=repo.edits(str(uid)), stock_impact=sum(repo.sale_stock(str(uid)).values()) if not repo.sale_removed(str(uid)) else 0)


@router.put("/{uid}")
def edit_sale(uid: UUID, data: EditSale, repo: Repo):
    from ....application.sale_edits import edit
    return edit(repo, str(uid), data.model_dump())


class RemoveSale(Input):
    reason: Text = ""


@router.post("/{uid}/remove")
def remove_sale(uid: UUID, data: RemoveSale, repo: Repo):
    from ....application.sale_removals import remove
    return remove(repo, str(uid), data.reason)
