"""Consultas comunes a SQLite y PostgreSQL, siempre sobre la transacción del repositorio."""
from .purchase_store import PurchaseStore
from datetime import datetime, timezone


def initialize_ledger(db):
    # La versión del catálogo SQLite sigue siendo 2 para la herramienta de transferencia.
    with db:
        db.execute("BEGIN IMMEDIATE")
        db.execute("CREATE TABLE IF NOT EXISTS inventory_schema(version INTEGER PRIMARY KEY)")
        current = db.execute("SELECT MAX(version) FROM inventory_schema").fetchone()[0]
        if current == 2:
            return
        if current not in (None, 1):
            raise ValueError("Versión de inventario desconocida")
        if current == 1:
            db.execute("ALTER TABLE movimientos RENAME TO old_movimientos")
        else:
            db.execute("ALTER TABLE productos ADD COLUMN print_issue INTEGER CHECK(print_issue IN (0,1))")
        db.execute("""CREATE TABLE movimientos(
            id INTEGER PRIMARY KEY, codigo TEXT NOT NULL REFERENCES productos(codigo),
            kind TEXT NOT NULL CHECK(kind IN ('INITIAL_STOCK','ADJUSTMENT_IN','ADJUSTMENT_OUT','RETURN_IN','RETURN_OUT','PURCHASE')),
            quantity INTEGER NOT NULL CHECK(typeof(quantity)='integer' AND quantity BETWEEN 1 AND 999999999),
            balance INTEGER NOT NULL CHECK(typeof(balance)='integer' AND balance BETWEEN 0 AND 999999999),
            reason TEXT NOT NULL CHECK(length(trim(reason)) BETWEEN 1 AND 240),
            request_key TEXT NOT NULL, created_at TEXT NOT NULL, UNIQUE(codigo,request_key))""")
        if current == 1:
            db.execute("INSERT INTO movimientos SELECT * FROM old_movimientos")
            db.execute("DROP TABLE old_movimientos")
        from sqlalchemy.dialects.sqlite import dialect
        from sqlalchemy.schema import CreateTable, CreateIndex
        from .purchase_schema_v1 import migration_tables
        for table in migration_tables():
            db.execute(str(CreateTable(table).compile(dialect=dialect())))
            for idx in table.indexes:
                db.execute(str(CreateIndex(idx).compile(dialect=dialect())))
        db.execute("CREATE INDEX ix_mov_code_id ON movimientos(codigo,id)")
        db.execute("CREATE UNIQUE INDEX uq_initial ON movimientos(codigo) WHERE kind='INITIAL_STOCK'")
        db.execute("INSERT INTO inventory_schema VALUES (2)")


STOCK = """COALESCE((SELECT balance FROM movimientos m WHERE m.codigo=p.codigo
                     ORDER BY m.id DESC LIMIT 1),0)"""


class Ledger(PurchaseStore):
    insertion_order = "id"

    def _query(self, sql, **params):
        raise NotImplementedError

    def dashboard(self):
        def distribution(field):
            return self._query(f"""SELECT {field} AS name, COUNT(*) AS total FROM productos
                                   GROUP BY {field} ORDER BY total DESC, {field} LIMIT 8""")

        with self.snapshot():
            totals = self._query(f"""SELECT COUNT(*) AS total, COUNT(DISTINCT marca) AS brands,
                COUNT(CASE WHEN active THEN 1 END) AS active,
                COUNT(CASE WHEN print_issue THEN 1 END) AS issues,
                COUNT(*)-COUNT(print_issue) AS pending,
                COALESCE(SUM(CASE WHEN active THEN {STOCK} ELSE 0 END),0) AS stock
                FROM productos p""")[0]
            return dict(totals, by_brand=distribution("marca"), by_category=distribution("categoria"),
                        recent=self._query("SELECT * FROM movimientos ORDER BY id DESC LIMIT 5"),
                        latest=self._query("SELECT codigo,marca,modelo FROM productos ORDER BY "
                                           + self.insertion_order + " DESC LIMIT 5"))

    def inventory(self, code, page, history):
        sql = ("SELECT * FROM movimientos" if history else
               f"SELECT codigo,marca,modelo,color,talla,active,{STOCK} AS balance FROM productos p")
        if code:
            sql += " WHERE codigo=:code"
        sql += " ORDER BY " + ("id DESC" if history else "codigo")
        return self._query(sql + " LIMIT 25 OFFSET :start", start=(page-1)*25,
                           **({"code": code} if code else {}))

    def movement(self, code, key=""):
        sql = "SELECT * FROM movimientos WHERE codigo=:code"
        if key:
            rows = self._query(sql + " AND request_key=:key", code=code, key=key)
        else:
            rows = self._query(sql + " ORDER BY id DESC LIMIT 1", code=code)
        return rows[0] if rows else None

    def append_movement(self, data):
        return self._query("""INSERT INTO movimientos
            (codigo,kind,quantity,reason,request_key,balance,created_at)
            VALUES (:codigo,:kind,:quantity,:reason,:request_key,:balance,:created_at) RETURNING *""",
            **data, created_at=datetime.now(timezone.utc).isoformat())[0]
