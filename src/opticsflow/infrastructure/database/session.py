from contextlib import contextmanager

from sqlalchemy import create_engine
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import sessionmaker

from ...application.ports import RepositoryError
from .config import postgres_url
from .sqlalchemy_repository import SQLAlchemyProductRepository


class Postgres:
    """Un pool por proceso y una sesión privada por petición."""
    def __init__(self, url: str | None = None):
        self.engine = create_engine(
            postgres_url(url), isolation_level="READ COMMITTED", hide_parameters=True,
            pool_pre_ping=True, pool_size=5, max_overflow=5, pool_timeout=5,
            connect_args={"connect_timeout": 5},
        )
        self.sessions = sessionmaker(self.engine, expire_on_commit=False)

    @contextmanager
    def repository(self):
        try:
            with self.sessions() as session:
                yield SQLAlchemyProductRepository(session)
        except SQLAlchemyError as exc:
            raise RepositoryError() from exc

    def close(self):
        self.engine.dispose()
