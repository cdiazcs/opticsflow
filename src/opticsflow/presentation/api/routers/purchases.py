from datetime import date, datetime
from typing import Annotated, Literal
from zoneinfo import ZoneInfo

from fastapi import APIRouter, HTTPException, Query, UploadFile
from pydantic import (
    Field,
    StrictBool,
    StringConstraints,
    field_validator,
    model_validator,
)

from ....application import purchase_service as service
from ....application.invoice_matching import match
from ....domain.purchases import InvoiceError, validate
from ....infrastructure.invoices.parsers import preview
from ..dependencies import Repo
from ..schemas import Input

router = APIRouter(tags=["Compras"])
Text = Annotated[str, StringConstraints(strip_whitespace=True, max_length=500)]
Required = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=160)]
Page = Annotated[int, Query(ge=1, le=1000000)]


class SupplierEdit(Input):
    name: Required
    trade_name: Text = ""
    contact: Text = ""
    active: bool = True


class Supplier(SupplierEdit):
    ruc: str = Field(pattern=r"^[0-9]{11}$")


class SupplierPatch(Input):
    name: Required | None = None
    trade_name: Text | None = None
    contact: Text | None = None
    active: bool | None = None

    @model_validator(mode="after")
    def changes(self):
        if not self.model_fields_set or any(
            getattr(self, k) is None for k in self.model_fields_set
        ):
            raise ValueError("Indica campos válidos.")
        return self


class Allocation(Input):
    code: str = Field(pattern=r"^[0-9]{8}$")
    quantity: int = Field(gt=0, le=999999999)


class PurchaseItem(Input):
    sku: Text = ""
    internal: Text = ""
    brand: Text = ""
    model: Text = ""
    color: Text = ""
    size: Text = ""
    material: Text = ""
    description: Text = ""
    quantity: int = Field(gt=0, le=999999999)
    cost: Required
    basis: Literal["net", "gross"]
    discount: Text = "0"
    base: Required
    tax: Text = ""
    gross: Text = ""
    unit_gross: Text = ""
    allocations: list[Allocation] = Field(default_factory=list, max_length=100)

    @field_validator("cost", "base", "discount", "tax", "gross", "unit_gross")
    @classmethod
    def decimal_separator(cls, value):
        return value.replace(",", ".")


class InvoiceImport(Input):
    source: Literal["MANUAL", "PDF", "XML", "OCR"] = "MANUAL"
    trace: str = Field(default="", max_length=750000)
    supplier_id: Required
    doc_type: str = Field(default="01", pattern=r"^[0-9]{2}$")
    series: Required
    number: Required
    issued: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$")
    due: str = Field(default="", pattern=r"^(?:\d{4}-\d{2}-\d{2})?$")
    payment: Text = ""
    currency: Required
    subtotal: Required
    discount: Text = "0"
    tax: Required
    total: Required
    items: list[PurchaseItem] = Field(min_length=1, max_length=300)

    @field_validator("subtotal", "discount", "tax", "total")
    @classmethod
    def decimal_separator(cls, value):
        return value.replace(",", ".")


class Purchase(InvoiceImport):
    status: Literal["DRAFT", "PENDING_REVIEW"] = "DRAFT"
    version: int | None = None


class Review(Input):
    version: int = Field(ge=1)
    reviewed: StrictBool

    @field_validator("reviewed")
    @classmethod
    def require_review(cls, value):
        if not value:
            raise ValueError("Revisión obligatoria.")
        return value


@router.get("/suppliers")
def suppliers(repo: Repo, page: Page = 1, q: Text = ""):
    return repo.suppliers(page, q)


@router.post("/suppliers", status_code=201)
def new_supplier(data: Supplier, repo: Repo):
    with repo.transaction():
        return repo.save_supplier(data.model_dump())


@router.patch("/suppliers/{uid}")
def edit_supplier(uid: str, data: SupplierPatch, repo: Repo):
    with repo.transaction():
        old = service.existing(repo.supplier(uid, lock=True))
        changes = data.model_dump(exclude_unset=True)
        return repo.save_supplier(
            {k: changes.get(k, old[k]) for k in SupplierEdit.model_fields}, uid
        )


@router.post("/invoices/preview")
def extract(file: UploadFile):
    """Hasta 10 MB, 15 páginas de PDF y cinco escaneadas. Requiere revisión humana."""
    raw = file.file.read(10000001)
    if len(raw) > 10000000:
        raise HTTPException(413)
    return preview(file.filename or "", raw)


@router.post("/invoices/validate")
def check(data: Purchase, repo: Repo):
    service.existing(repo.supplier(data.supplier_id))
    return validate(data.model_dump())


@router.post("/invoices/reconcile")
def reconcile(data: Purchase, repo: Repo):
    with repo.snapshot():
        service.existing(repo.supplier(data.supplier_id))
        products, history = repo.matching_data(data.supplier_id)
    return match(products, history, data.model_dump()["items"])


@router.get("/dashboard/purchases")
def indicators(repo: Repo):
    return repo.purchase_metrics(datetime.now(ZoneInfo("America/Lima")).strftime("%Y-%m"))


@router.get("/purchases")
def listing(
    repo: Repo,
    page: Page = 1,
    supplier_id: Text = "",
    status: Text = "",
    since: date | None = None,
    until: date | None = None,
):
    return repo.purchases(page, supplier_id, status, str(since or ""), str(until or ""))


@router.post("/purchases", status_code=201)
def create(data: Purchase, repo: Repo):
    return service.save(repo, data.model_dump())


@router.get("/purchases/{uid}")
def detail(uid: str, repo: Repo):
    with repo.snapshot():
        return service.existing(repo.purchase(uid))


@router.patch("/purchases/{uid}")
def edit(uid: str, data: Purchase, repo: Repo):
    """Reemplazar la revisión completa de un borrador con su versión vigente."""
    return service.save(repo, data.model_dump(), uid)


@router.post("/purchases/{uid}/confirm")
def confirm(uid: str, data: Review, repo: Repo):
    return service.transition(repo, uid, data.version)


@router.post("/purchases/{uid}/cancel")
def cancel(uid: str, data: Review, repo: Repo):
    return service.transition(repo, uid, data.version, True)


@router.post("/purchases/{uid}/labels")
def labels(uid: str, repo: Repo):
    purchase = detail(uid, repo)
    if purchase["status"] != "CONFIRMED":
        raise InvoiceError("Solo se preparan etiquetas de compras confirmadas.")
    return {"copies": validate(purchase)["counts"]}
