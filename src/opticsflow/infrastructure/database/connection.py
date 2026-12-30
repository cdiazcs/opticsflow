import sqlite3
from collections.abc import Iterator
from contextlib import closing, contextmanager
from pathlib import Path

from ...application.ports import RepositoryError
from .migrations import migrar
from .sqlite_repository import SQLiteProductRepository


def abrir(path: str | Path) -> sqlite3.Connection:
    db = sqlite3.connect(path)
    db.row_factory = sqlite3.Row
    try:
        migrar(db)
    except sqlite3.Error:
        db.close()
        raise
    return db


@contextmanager
def repositorio(path: Path) -> Iterator[SQLiteProductRepository]:
    try:
        with closing(abrir(path)) as db:
            yield SQLiteProductRepository(db)
    except sqlite3.Error as error:
        raise RepositoryError(f"SQLite: {error}") from error
