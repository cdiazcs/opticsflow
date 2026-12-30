from typing import Annotated

from fastapi import APIRouter, File, Form, HTTPException, UploadFile

from ....application.imports import analizar
from ....infrastructure.excel.reader import leer_libro
from ..dependencies import Repo
from ..schemas import ImportBatch, ImportValidationResponse

router = APIRouter(prefix="/imports/excel", tags=["Imports"])
LIMIT = 8_500_000


@router.post("/preview", response_model=ImportValidationResponse, summary="Listar hojas o revisar filas")
def preview(repo: Repo, file: Annotated[UploadFile, File()], sheet: Annotated[str | None, Form()] = None):
    """Envía XLS o XLSX. Sin sheet devuelve los nombres de hoja. La revisión conserva la fila original."""
    name = file.filename or ""
    if not name.lower().endswith((".xls", ".xlsx")):
        raise HTTPException(400)
    raw = file.file.read(LIMIT + 1)
    if len(raw) > LIMIT:
        raise HTTPException(413)
    try:
        parsed = leer_libro(raw, name, sheet, metadata=True)
    except (ValueError, OSError, IndexError, EOFError, OverflowError) as error:
        raise HTTPException(400) from error
    if sheet is None:
        return {"sheets": parsed}
    return analizar(repo, parsed)


@router.post("/validate", response_model=ImportValidationResponse, summary="Revisar correcciones sin guardar")
def validate(data: ImportBatch, repo: Repo):
    return analizar(repo, data.model_dump()["rows"])


@router.post("/confirm", response_model=ImportValidationResponse, summary="Revalidar y guardar un lote atómico")
def confirm(data: ImportBatch, repo: Repo):
    """Hasta 5000 filas. Una ficha inválida o conflictiva revierte todo el lote."""
    if len(data.rows) > 5000:
        raise HTTPException(422)
    return analizar(repo, data.model_dump()["rows"], confirmar=True)
