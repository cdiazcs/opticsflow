"""Esquema exclusivo del catálogo REST. El servidor anterior sigue en v1."""

import sqlite3
from contextlib import closing, contextmanager
from pathlib import Path

from ...application.ports import RepositoryError
from ...domain.products import Product, clean
from ..printing.renderer import aviso_impresion
from .ledger import Ledger, initialize_ledger
from .migrations import migrar
from .sqlite_repository import SQLiteProductRepository


def migrate_api(db: sqlite3.Connection) -> None:
    version = db.execute("PRAGMA user_version").fetchone()[0]
    if version == 0:
        migrar(db)
    if version == 2:
        return
    with db:
        db.execute("BEGIN IMMEDIATE")
        version = db.execute("PRAGMA user_version").fetchone()[0]
        if version == 2:
            return
        if version != 1:
            raise sqlite3.DatabaseError("Versión desconocida")
        db.execute(
            "ALTER TABLE productos ADD COLUMN active INTEGER NOT NULL DEFAULT 1 CHECK(active IN (0,1))"
        )
        db.execute("PRAGMA user_version = 2")


def initialize(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(path)) as db:
        db.row_factory = sqlite3.Row
        migrate_api(db)
        initialize_ledger(db)
        from .sales_schema_v1 import initialize_sales

        initialize_sales(db)
        from .operations_schema import initialize_operations

        initialize_operations(db)
        from .removal_schema import initialize_removals

        initialize_removals(db)
        with db:
            db.execute("""CREATE TABLE IF NOT EXISTS reference_costs(
                 code TEXT PRIMARY KEY REFERENCES productos(codigo),
                 cost INTEGER CHECK(cost >= 0))""")

        from .identity_schema import migrate_sqlite
        migrate_sqlite(db)
        from .history_schema import initialize_history
        initialize_history(db)
        from .sale_audit import initialize as initialize_audit
        initialize_audit(db)
        from .sale_removals import initialize as initialize_removals_sales
        initialize_removals_sales(db)

@contextmanager
def connect(path: Path):
    # Una conexión por petición. FastAPI puede cambiar de hilo entre dependencia y ruta.
    try:
        with closing(
            sqlite3.connect(path.resolve().as_uri() + "?mode=rw", uri=True, check_same_thread=False)
        ) as db:
            db.execute("PRAGMA foreign_keys=ON")
            db.row_factory = sqlite3.Row
            if db.execute("PRAGMA user_version").fetchone()[0] != 2:
                raise RepositoryError()
            db.execute("SELECT active FROM productos LIMIT 0")
            yield ApiCatalog(db)
    except sqlite3.Error as exc:
        raise RepositoryError() from exc


class ApiCatalog(SQLiteProductRepository, Ledger):
    movement_day = "CAST(julianday(date(created_at,'-5 hours')) - 2440587.5 AS INTEGER)"
    insertion_order = "rowid"

    def _query(self, sql, **params):
        return [dict(row) for row in self.db.execute(sql, params)]

    def insert(self, producto, variante):
        self.db.execute("""INSERT INTO productos(product_id,codigo,categoria,marca,modelo,color,talla,precio,copias,variante)
            VALUES (:product_id,:codigo,:categoria,:marca,:modelo,:color,:talla,:precio,:copias,:variante)""",
            dict(producto,product_id=self.register_identity(producto),variante=variante))
        self.db.execute(
            "UPDATE productos SET print_issue=? WHERE codigo=?",
            (bool(aviso_impresion(producto)), producto["codigo"]),
        )

    @contextmanager
    def snapshot(self):
        with self.db:
            self.db.execute("BEGIN")
            yield

    def update(self, producto: Product, variante: str) -> None:
        self.db.execute(
            """UPDATE productos SET
            categoria=:categoria, marca=:marca, modelo=:modelo, color=:color,
            talla=:talla, precio=:precio, copias=:copias, variante=:variante, print_issue=:issue
            WHERE codigo=:codigo""",
            dict(producto, variante=variante, issue=bool(aviso_impresion(producto))),
        )

    def set_active(self, codigo: str, active: bool) -> None:
        self.db.execute("UPDATE productos SET active=? WHERE codigo=?", (active, codigo))

    def search(self, *, q, categoria, marca, active, sort, order, limit, offset):
        columns = {
            "codigo": "codigo",
            "marca": "marca",
            "modelo": "modelo",
            "categoria": "categoria",
            "precio": "CAST(precio AS NUMERIC)",
        }
        direction = {"asc": "ASC", "desc": "DESC"}[order]
        filters, params = [], []
        if q:
            filters.append("(instr(codigo, ?) OR instr(marca, ?) OR instr(modelo, ?))")
            params.extend([clean(q)] * 3)
        for name, value in (("categoria", categoria), ("marca", marca)):
            if value:
                filters.append(name + "=?")
                params.append(clean(value))
        if active is not None:
            filters.append("active=?")
            params.append(active)

        where = " WHERE " + " AND ".join(filters) if filters else ""
        with self.snapshot():
            total = self.db.execute("SELECT count(*) FROM productos" + where, params).fetchone()[0]
            rows = self.db.execute(
                "SELECT * FROM productos"
                + where
                + f" ORDER BY {columns[sort]} {direction}, codigo LIMIT ? OFFSET ?",
                [*params, limit, offset],
            ).fetchall()
        return [dict(row) for row in rows], total

    def ready(self):
        self.db.execute("SELECT balance FROM movimientos LIMIT 0")
        self.db.execute("SELECT status FROM purchases LIMIT 0")
        self.db.execute("SELECT status FROM sales LIMIT 0")
        self.db.execute("SELECT cutoff FROM stock_batches LIMIT 0")
        self.db.execute("SELECT cost FROM reference_costs LIMIT 0")
        self.db.execute("SELECT code FROM removed_products LIMIT 0")
        self.db.execute("""SELECT codigo,categoria,marca,modelo,color,talla,precio,
                           copias,variante,active,print_issue FROM productos LIMIT 0""")

    def candidates(self, codes, keys):
        result = {}
        for i in range(0, max(len(codes), len(keys)), 400):
            c, v = codes[i : i + 400], keys[i : i + 400]
            sql = "SELECT * FROM productos WHERE codigo IN (" + ",".join("?" for _ in c) + ")"
            if v:
                sql += " OR variante IN (" + ",".join("?" for _ in v) + ")"
            for row in self.db.execute(sql, [*c, *v]):
                result[row["codigo"]] = dict(row)
        return list(result.values())

    def insert_many(self, products):
        from ...domain.identity import clave_variante

        for ficha in products:
            self.insert(ficha, clave_variante(ficha))
