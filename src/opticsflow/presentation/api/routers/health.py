from fastapi import APIRouter

from ..dependencies import Repo

router = APIRouter(tags=["Health"])


@router.get("/health", summary="Estado del proceso")
@router.get("/health/live", summary="Comprobar que el proceso responde")
def live() -> dict[str, str]:
    return {"status": "ok"}


@router.get("/health/ready", summary="Verificar conexión y esquema del catálogo")
def ready(repo: Repo) -> dict[str, str]:
    repo.ready()
    return {"status": "ready"}
