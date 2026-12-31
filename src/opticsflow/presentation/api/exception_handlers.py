from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException

from ...domain.sales import SaleConflict, SaleError
from ...domain.purchases import InvoiceError, PurchaseConflict
from ...application.ports import RepositoryError
from ...domain.exceptions import (DuplicateProductError, InvalidProductError, LabelValidationError,
                                  ProductNotFoundError, ProductStateError, VariantConflictError)
from .schemas import ErrorResponse

ERRORS = {
    400: ("BAD_REQUEST", "Solicitud o documento inválido."),
    403: ("FORBIDDEN", "Acceso rechazado."),
    404: ("NOT_FOUND", "Recurso inexistente."),
    405: ("METHOD_NOT_ALLOWED", "Método no admitido."),
    409: ("CONFLICT", "Conflicto de identidad o estado."),
    413: ("TOO_LARGE", "Carga demasiado grande."),
    422: ("VALIDATION_ERROR", "Revisa los campos de la solicitud."),
    500: ("INTERNAL_ERROR", "Error interno."),
    503: ("UNAVAILABLE", "Catálogo no disponible."),
}
RESPONSES = {status: {"model": ErrorResponse, "description": message}
             for status, (_, message) in ERRORS.items() if status != 405}


def failure(status, code=None, message=None, details=None):
    default_code, default_message = ERRORS.get(status, ERRORS[500])
    return JSONResponse(status_code=status, content={"error": {
        "code": code or default_code, "message": message or default_message, "details": details or {},
    }})


def install(app: FastAPI):
    @app.exception_handler(SaleError)
    async def sale_error(request, exc):
        return failure(422,"INVALID_SALE",str(exc))

    @app.exception_handler(SaleConflict)
    async def sale_conflict(request, exc):
        return failure(409,"SALE_CONFLICT",str(exc))

    @app.exception_handler(InvoiceError)
    async def invalid_invoice(request, exc):
        return failure(422, "INVALID_INVOICE", str(exc))

    @app.exception_handler(PurchaseConflict)
    async def purchase_conflict(request, exc):
        return failure(409, "PURCHASE_CONFLICT", str(exc))

    @app.exception_handler(HTTPException)
    async def http_error(request, exc):
        return failure(exc.status_code)

    @app.exception_handler(RequestValidationError)
    async def validation_error(request, exc):
        # Nunca devolver input, ctx ni ubicaciones que puedan contener valores del usuario.
        errors = exc.errors()
        if any(e["type"] == "json_invalid" for e in errors):
            return failure(400)
        return failure(422, details={"issues": [e["type"] for e in errors[:10]]})

    @app.exception_handler(InvalidProductError)
    async def invalid(request, exc):
        return failure(422, "INVALID_PRODUCT", str(exc))

    @app.exception_handler(LabelValidationError)
    async def label(request, exc):
        return failure(422, "INVALID_LABEL", "El producto no cabe o contiene texto incompatible.")

    @app.exception_handler(ProductNotFoundError)
    async def missing(request, exc):
        return failure(404, "PRODUCT_NOT_FOUND")

    @app.exception_handler(ProductStateError)
    async def state(request, exc):
        return failure(409, "INVALID_PRODUCT_STATE")

    @app.exception_handler(DuplicateProductError)
    async def duplicate(request, exc):
        return failure(409, "PRODUCT_ALREADY_EXISTS")

    @app.exception_handler(VariantConflictError)
    async def conflict(request, exc):
        return failure(409, "VARIANT_CONFLICT")

    @app.exception_handler(RepositoryError)
    async def unavailable(request: Request, exc):
        return failure(503)
