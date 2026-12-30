import secrets
from typing import Annotated

from fastapi import Depends, HTTPException, Request, Security
from fastapi.security import APIKeyHeader

from ...application.ports import ManagedRepository

header = APIKeyHeader(name="X-FML", auto_error=False)


def authorize(request: Request, key: str | None = Security(header)):
    if not key or not secrets.compare_digest(key.encode(), request.app.state.token.encode()):
        raise HTTPException(403)


def repository(request: Request):
    with request.app.state.repository() as repo:
        yield repo


Repo = Annotated[ManagedRepository, Depends(repository)]
