import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass

from ...domain.products import Product


@dataclass
class SQLiteProductRepository:
    db: sqlite3.Connection

    @contextmanager
    def transaction(self) -> Iterator[None]:
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            yield

    def matches(self, codigo: str, variante: str) -> list[Product]:
        rows = self.db.execute("SELECT * FROM productos WHERE codigo=? OR variante=?",
                               (codigo, variante))
        return [dict(row) for row in rows]

    def insert(self, producto: Product, variante: str) -> None:
        self.db.execute("""INSERT INTO productos
            (codigo,categoria,marca,modelo,color,talla,precio,copias,variante)
            VALUES (:codigo,:categoria,:marca,:modelo,:color,:talla,:precio,:copias,:variante)""",
            dict(producto, variante=variante))

    def get(self, codigo: str) -> Product | None:
        row = self.db.execute("SELECT * FROM productos WHERE codigo=?", (codigo,)).fetchone()
        return dict(row) if row is not None else None

    def list_all(self) -> list[Product]:
        return [dict(row) for row in self.db.execute("SELECT * FROM productos ORDER BY rowid DESC")]
