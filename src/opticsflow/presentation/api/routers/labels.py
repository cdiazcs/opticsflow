from fastapi import APIRouter, Response

from ....application.catalog import obtener
from ....application.labels import preparar_activos
from ....domain.exceptions import InvalidProductError, ProductStateError
from ....infrastructure.printing.renderer import pdf, svg, zpl
from ..dependencies import Repo
from ..schemas import LabelRequest

router = APIRouter(prefix="/labels", tags=["Labels"])


def document(mime: str):
    return {200: {"content": {mime: {"schema": {"type": "string", "format": "binary"}}}}}


@router.post("/preview", response_class=Response, responses=document("image/svg+xml"),
             summary="Vista previa SVG de una variante activa")
def preview(code: str, repo: Repo):
    return Response(svg(obtener(repo, code, active_only=True)), media_type="image/svg+xml")


def batch(repo, request):
    try:
        return preparar_activos(repo, request.copies)
    except (ProductStateError, InvalidProductError):
        raise
    except ValueError as error:
        raise InvalidProductError("Selección o cantidad de copias inválida.") from error


@router.post("/pdf", response_class=Response, responses=document("application/pdf"),
             summary="Una página de 63,4 × 15,5 mm por copia")
def download_pdf(data: LabelRequest, repo: Repo):
    return Response(pdf(batch(repo, data)), media_type="application/pdf",
                    headers={"Content-Disposition": 'attachment; filename="labels.pdf"'})


@router.post("/zpl", response_class=Response, responses=document("application/octet-stream"),
             summary="Descargar ZPL sin enviar a impresora")
def download_zpl(data: LabelRequest, repo: Repo):
    content = b"".join(zpl(row, n) for row, n in batch(repo, data))
    return Response(content, media_type="application/octet-stream",
                    headers={"Content-Disposition": 'attachment; filename="labels.zpl"'})
