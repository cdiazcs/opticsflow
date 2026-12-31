"""Servidor REST local. La importación del módulo no crea ni migra ninguna base."""

import json
import logging
import os
import secrets
import sqlite3
from functools import partial
import time
from contextlib import asynccontextmanager
from pathlib import Path
from uuid import uuid4

from fastapi import APIRouter, Depends, FastAPI, Request

from ...infrastructure.database.api_catalog import initialize, connect
from .dependencies import authorize
from .exception_handlers import RESPONSES, failure, install
from .routers import (
    openings,
    health,
    imports,
    inventory,
    labels,
    products,
    purchases,
    sales,
    analytics,
)

log = logging.getLogger("uvicorn.error")
MAX_BODY = 12_000_000


def create_app(
    database: Path | None = None,
    token: str | None = None,
    *,
    backend: str | None = None,
    database_url: str | None = None,
) -> FastAPI:
    backend = backend or ("sqlite" if database else os.getenv("OPTICSFLOW_DB_BACKEND", "sqlite"))
    if backend not in {"sqlite", "postgresql"}:
        raise ValueError("Motor de persistencia desconocido.")
    db = database or Path(os.getenv("OPTICSFLOW_DATA", "data/api-dev")) / "catalog-api.sqlite"
    configured = token or os.getenv("OPTICSFLOW_TOKEN")

    @asynccontextmanager
    async def lifespan(app):
        if backend == "postgresql":
            from ...infrastructure.database.session import Postgres

            pool = Postgres(database_url)
            app.state.repository = pool.repository
            try:
                yield
            finally:
                pool.close()
        else:
            app.state.repository = partial(connect, db)
            try:
                initialize(db)
            except (sqlite3.Error, OSError):
                log.error(json.dumps({"event": "database_unavailable"}))
            yield

    api = FastAPI(
        title="OpticsFlow",
        version="0.7.0",
        lifespan=lifespan,
        description="Catálogo local de demostración. Usa X-FML en Authorize. "
        "Archivar conserva el historial. Solo se eliminan fichas sin referencias.",
    )
    api.state.database = db
    api.state.token = configured or secrets.token_hex(24)
    install(api)

    @api.middleware("http")
    async def request_context(request: Request, call_next):
        start = time.perf_counter()
        rid = uuid4().hex
        host = request.headers.get("host", "").split(":")[0]
        length = request.headers.get("content-length", "0")
        try:
            if host not in ("localhost", "127.0.0.1"):
                response = failure(403)
            elif (
                "transfer-encoding" in request.headers or not length.isdecimal() or len(length) > 12
            ):
                response = failure(400)
            elif int(length) > MAX_BODY:
                response = failure(413)
            else:
                response = await call_next(request)
        except Exception as exc:
            # Solo el tipo técnico. Las trazas pueden contener valores de la ficha.
            log.error(json.dumps({"request_id": rid, "exception": type(exc).__name__}))
            response = failure(500)
        elapsed = round((time.perf_counter() - start) * 1000, 2)
        response.headers.update(
            {
                "X-Request-ID": rid,
                "Server-Timing": f"app;dur={elapsed}",
                "Cache-Control": "no-store",
                "X-Frame-Options": "DENY",
                "X-Content-Type-Options": "nosniff",
            }
        )
        log.info(
            json.dumps(
                {
                    "request_id": rid,
                    "method": request.method,
                    "status": response.status_code,
                    "route": getattr(request.scope.get("route"), "path", "unknown"),
                    "duration_ms": elapsed,
                }
            )
        )
        return response

    if not configured:

        @api.get("/session", include_in_schema=False)
        def session(request: Request):
            if request.headers.get("sec-fetch-site") in ("cross-site", "same-site"):
                return failure(403)
            return {"token": api.state.token}

    api.include_router(health.router, responses={503: RESPONSES[503]})
    v1 = APIRouter(prefix="/api/v1", dependencies=[Depends(authorize)], responses=RESPONSES)

    @v1.get("/system")
    def system():
        from ...application.ports import RepositoryError

        connected = False
        try:
            with api.state.repository() as repo:
                repo.ready()
                connected = True
        except RepositoryError:
            pass
        env = os.getenv("OPTICSFLOW_ENV", "development")
        return dict(
            engine=backend,
            connected=connected,
            version=api.version,
            environment=env if env in ("development", "test", "production") else "unknown",
            backup=None,
        )

    for router in (
        openings.router,
        products.router,
        imports.router,
        labels.router,
        inventory.router,
        purchases.router,
        sales.router,
        analytics.router,
    ):
        v1.include_router(router)
    api.include_router(v1)
    return api


app = create_app()
