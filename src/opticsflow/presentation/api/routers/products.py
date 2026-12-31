from typing import Annotated

from fastapi import APIRouter, Query, Response

from ....application.catalog import cambiar_estado, guardar_ficha, obtener
from ....infrastructure.printing.renderer import aviso_impresion
from ..dependencies import Repo
from ..schemas import CatalogQuery, ProductCreate, ProductListResponse, ProductResponse, ProductUpdate

router = APIRouter(prefix="/products", tags=["Products"])


@router.get("", response_model=ProductListResponse, summary="Buscar y paginar el catálogo")
def listing(repo: Repo, query: Annotated[CatalogQuery, Query()]):
    """Busca una subcadena en código, marca o modelo. Marca y categoría son filtros exactos."""
    page, page_size = query.page, query.page_size
    items, total = repo.search(q=query.q, categoria=query.categoria, marca=query.marca,
                               active={"active": True, "inactive": False, "all": None}[query.status],
                               sort=query.sort, order=query.order, limit=page_size, offset=(page - 1) * page_size)
    return dict(items=[with_warning(p) for p in items], pagination=dict(page=page, page_size=page_size, total=total,
                                            pages=(total + page_size - 1) // page_size))


@router.get("/{code}", response_model=ProductResponse, summary="Consultar por código de ocho dígitos")
def detail(code: str, repo: Repo):
    """Incluye las fichas inactivas para permitir su revisión antes de restaurarlas."""
    return with_warning(obtener(repo, code))


@router.post("", response_model=ProductResponse, status_code=201, summary="Registrar una variante")
def create(data: ProductCreate, repo: Repo, response: Response):
    row = guardar_ficha(repo, data.model_dump())
    response.headers["Location"] = "/api/v1/products/" + row["codigo"]
    return with_warning(row)


@router.patch("/{code}", response_model=ProductResponse, summary="Modificar campos de una ficha activa")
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
    return dict(row, print_warning=aviso_impresion(row))
