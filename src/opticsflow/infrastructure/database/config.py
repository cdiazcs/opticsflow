import os

from sqlalchemy import URL, make_url
from sqlalchemy.exc import ArgumentError


def postgres_url(value: str | None = None) -> URL:
    raw = value or os.getenv("OPTICSFLOW_DATABASE_URL")
    if not raw and os.getenv("OPTICSFLOW_PG_HOST"):
        return URL.create("postgresql+psycopg", host=os.environ["OPTICSFLOW_PG_HOST"],
                          database="opticsflow", username=os.environ["OPTICSFLOW_PG_USER"],
                          password=os.environ["OPTICSFLOW_PG_PASSWORD"])
    try:
        url = make_url(raw or "")
        if url.get_backend_name() == "postgresql" and url.database:
            return url.set(drivername="postgresql+psycopg")
    except (ArgumentError, ValueError):
        pass
    raise ValueError("Configura una URL PostgreSQL válida.") from None
