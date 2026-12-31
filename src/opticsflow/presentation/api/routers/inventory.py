from datetime import datetime
from uuid import UUID

from fastapi import APIRouter, Query
from pydantic import BaseModel, ConfigDict, Field, StrictInt

from ....application.inventory import record
from ....domain.economics import metrics
from ....domain.exceptions import ProductNotFoundError, ProductStateError
from ....domain.inventory import Kind
from ....domain.products import validar_codigo
from ..dependencies import Repo
from ..exception_handlers import failure

router = APIRouter(tags=["Inventario"])


class Movement(BaseModel):
    model_config = ConfigDict(extra="forbid")
    code: str
    kind: Kind
    quantity: StrictInt = Field(gt=0, le=999999999)
    reason: str = Field(min_length=1, max_length=240)
    key: UUID


class Entry(BaseModel):
    codigo: str
    marca: str
    modelo: str


class Stock(Entry):
    color: str
    talla: str
    active: bool
    balance: int
    cost: int | None
    investment: str | None = None
    potential: str


def valued(row):
    return dict(row, **metrics(row["precio"], row["cost"], row["balance"]))


class MovementView(BaseModel):
    product_id:str
    id: int
    codigo: str
    kind: Kind
    quantity: int
    reason: str
    balance: int
    created_at: datetime


class Group(BaseModel):
    name: str
    total: int


class Summary(BaseModel):
    total: int
    brands: int
    active: int
    issues: int
    pending: int
    stock: int
    by_brand: list[Group]
    by_category: list[Group]
    latest: list[Entry]
    recent: list[MovementView]


@router.get("/dashboard/summary", response_model=Summary)
def summary(repo: Repo):
    return repo.dashboard()


@router.get("/inventory", response_model=list[Stock])
def inventory(repo: Repo, page: int = Query(1, ge=1, le=1000000)):
    return [valued(row) for row in repo.inventory("", page, False)]


@router.get("/inventory/movements", response_model=list[MovementView])
def history(repo: Repo, code: str = "", product_id:UUID|None=None, page: int = Query(1, ge=1, le=1000000)):
    if product_id:
        return repo.historical_movements(str(product_id),page)
    if code:
        validar_codigo(code)
    return repo.inventory(code, page, True)


@router.post("/inventory/movements", response_model=MovementView)
def move(data: Movement, repo: Repo):
    try:
        return record(repo, **dict(data.model_dump(), key=str(data.key)))
    except ProductStateError as exc:
        return failure(409, "INVENTORY_CONFLICT", str(exc))


@router.get("/inventory/{code}", response_model=Stock)
def stock(code: str, repo: Repo):
    validar_codigo(code)
    result = repo.inventory(code, 1, False)
    if not result:
        raise ProductNotFoundError()
    return valued(result[0])
