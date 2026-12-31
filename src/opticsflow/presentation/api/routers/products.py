from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Query, Response
from pydantic import BaseModel, Field

from ....application import removals
from ....application.catalog import cambiar_estado, guardar_ficha, manage, obtener
from ....domain.economics import metrics
from ....domain.exceptions import ProductStateError
from ....infrastructure.printing.renderer import aviso_impresion
from ..dependencies import Repo
from ..exception_handlers import failure
from ..schemas import (
    CatalogQuery,
    Input,
    ProductListResponse,
    ProductResponse,
    ProductUpdate,
    Registration,
)

router = APIRouter(prefix="/products", tags=["Products"])


@router.get("", response_model=ProductListResponse, summary="Buscar y paginar el catálogo")
def listing(repo: Repo, query: Annotated[CatalogQuery, Query()]):
    """Busca una subcadena en código, marca o modelo. Marca y categoría son filtros exactos."""
    page, page_size = query.page, query.page_size
    items, total = repo.search(
        q=query.q,
        categoria=query.categoria,
        marca=query.marca,
        active={"active": True, "inactive": False, "all": None}[query.status],
        sort=query.sort,
        order=query.order,
        limit=page_size,
        offset=(page - 1) * page_size,
    )
    return dict(
        items=[with_warning(p) for p in repo.enrich(items)],
        pagination=dict(
            page=page, page_size=page_size, total=total, pages=(total + page_size - 1) // page_size
        ),
    )


@router.get(
    "/{code}", response_model=ProductResponse, summary="Consultar por código de ocho dígitos"
)
def detail(code: str, repo: Repo):
    """Incluye las fichas inactivas para permitir su revisión antes de restaurarlas."""
    return with_warning(repo.enrich([obtener(repo, code)])[0])


@router.post("", response_model=ProductResponse, status_code=201, summary="Registrar una variante")
def create(data: Registration, repo: Repo, response: Response):
    row = guardar_ficha(repo, data.model_dump(exclude_none=True))
    response.headers["Location"] = "/api/v1/products/" + row["codigo"]
    return with_warning(row)


@router.patch(
    "/{code}", response_model=ProductResponse, summary="Modificar campos de una ficha activa"
)
def patch(code: str, data: ProductUpdate, repo: Repo):
    """El código es inmutable. Omite los campos que deben conservarse."""
    return with_warning(guardar_ficha(repo, data.model_dump(exclude_unset=True), code))


@router.delete("/{code}", status_code=204, summary="Desactivar sin liberar código ni variante")
def remove(code: str, repo: Repo):
    cambiar_estado(repo, code, False)
    return Response(status_code=204)


@router.post("/{code}/restore", response_model=ProductResponse, summary="Restaurar la misma ficha")
def restore(code: str, repo: Repo):
    return with_warning(cambiar_estado(repo, code, True))


def with_warning(row):
    state = "ACTIVE" if row["active"] else "ARCHIVED"
    return dict(
        row,
        state=state,
        **metrics(row["precio"], row.get("cost"), row.get("stock", 0)),
        print_warning=aviso_impresion(row),
    )


class Selection(BaseModel):
    action: Literal["archive", "restore", "purge"]
    codes: list[str] = Field(min_length=1, max_length=500)


@router.post("/manage")
def manage_products(data: Selection, repo: Repo):
    if data.action == "purge" and len(data.codes) != 1:
        return failure(422, "SINGLE_ONLY", "Elimina una sola ficha por vez.")
    try:
        manage(repo, data.codes, data.action)
    except ProductStateError as exc:
        return failure(409, "CATALOG_CONFLICT", str(exc) or "Revisa el estado de la selección.")
    return {"processed": len(set(data.codes))}


class Review(Input):
    codes: list[str] = Field(min_length=1, max_length=500)


class RemovalItem(Input):
    product_id:str
    code: str
    brand: str
    model: str
    active: bool
    stock: int
    cost: int | None
    movement: int | None
    permanent: bool


class Removal(Input):
    key: UUID = Field(strict=False)
    items: list[RemovalItem] = Field(min_length=1, max_length=500)
    reason: str = Field(default="", max_length=160)
    confirmed: bool
    write_off: bool = False
    phrase: str = ""


@router.post("/removals/preview")
def preview_removal(data: Review, repo: Repo):
    try:
        with repo.snapshot():
            return removals.review(repo, data.codes)
    except ProductStateError as exc:
        return failure(409, "REMOVAL_CONFLICT", str(exc))


@router.post("/removals/confirm")
def confirm_removal(data: Removal, repo: Repo):
    try:
        return removals.remove(repo, **data.model_dump(mode="json"))
    except ProductStateError as exc:
        return failure(409, "REMOVAL_CONFLICT", str(exc))
