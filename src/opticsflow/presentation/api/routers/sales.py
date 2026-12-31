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


class SaleReturn(Input):
    key: UUID = Field(strict=False)
    items: list[SaleReturnItem] = Field(min_length=1, max_length=300)


class ImportRow(Input):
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
    mode: Literal["HISTORICAL", "OPERATIONAL", "ROTATION"] = "HISTORICAL"
    layout: Literal["DETAIL", "DOCUMENT"] = "DETAIL"
    authorize_stock: bool = False
    rows: list[ImportRow] = Field(min_length=1, max_length=5000)


@router.get("")
def listing(
    repo: Repo,
    page: Page = 1,
    since: date | None = None,
    until: date | None = None,
    branch: Text = "",
    brand: Text = "",
    model: Text = "",
    category: Text = "",
    status: Text = "",
    source: Text = "",
):
    return repo.sales(
        dict(
            since=str(since or ""),
            until=str(until or ""),
            branch=clean(branch),
            brand=clean(brand),
            model=clean(model),
            category=clean(category),
            status=clean(status),
            source=clean(source),
        ),
        page,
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
    return preview(raw, file.filename or "", sheet, header, fields)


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
def cancel(uid: str, repo: Repo):
    return sales.reverse(repo, uid)
