from typing import Annotated
from fastapi import APIRouter, Depends, Query, Response
from ....infrastructure.printing.templates import Layout, Face, Template

from ....application.catalog import obtener
from ....application.labels import preparar_activos
from ....domain.exceptions import InvalidProductError, ProductStateError
from ....infrastructure.printing.renderer import pdf, svg, zpl
from ..dependencies import Repo
from ..schemas import LabelRequest

router = APIRouter(prefix="/labels", tags=["Labels"])


def settings(
    template: Template = "v1",
    x_mm: float = Query(0, allow_inf_nan=False),
    y_mm: float = Query(0, allow_inf_nan=False),
):
    return Layout(template, x_mm, y_mm)


PrintLayout = Annotated[Layout, Depends(settings)]


def document(mime: str):
    return {200: {"content": {mime: {"schema": {"type": "string", "format": "binary"}}}}}


@router.post(
    "/preview",
    response_class=Response,
    responses=document("image/svg+xml"),
    summary="Vista previa SVG de una variante activa",
)
def preview(code: str, repo: Repo, layout: PrintLayout, face: Face = "full"):
    return Response(
        svg(obtener(repo, code, active_only=True), layout, face), media_type="image/svg+xml"
    )


def batch(repo, request):
    try:
        return preparar_activos(repo, request.copies)
    except (ProductStateError, InvalidProductError):
        raise
    except ValueError as error:
        raise InvalidProductError("Selección o cantidad de copias inválida.") from error


@router.post(
    "/pdf",
    response_class=Response,
    responses=document("application/pdf"),
    summary="Una página de 63,4 × 15,5 mm por copia",
)
def download_pdf(data: LabelRequest, repo: Repo, layout: PrintLayout):
    return Response(
        pdf(batch(repo, data), layout),
        media_type="application/pdf",
        headers={"Content-Disposition": 'attachment; filename="labels.pdf"'},
    )


@router.post(
    "/zpl",
    response_class=Response,
    responses=document("application/octet-stream"),
    summary="Descargar ZPL sin enviar a impresora",
)
def download_zpl(data: LabelRequest, repo: Repo, layout: PrintLayout):
    content = b"".join(zpl(row, n, layout) for row, n in batch(repo, data))
    return Response(
        content,
        media_type="application/octet-stream",
        headers={"Content-Disposition": 'attachment; filename="labels.zpl"'},
    )
