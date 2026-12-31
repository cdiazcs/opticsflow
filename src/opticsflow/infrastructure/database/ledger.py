"""Consultas comunes a SQLite y PostgreSQL, siempre sobre la transacción del repositorio."""

from datetime import datetime, timezone

from .sales_store import SalesStore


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
            db.execute(
                "ALTER TABLE productos ADD COLUMN print_issue INTEGER CHECK(print_issue IN (0,1))"
            )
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
        from sqlalchemy.schema import CreateIndex, CreateTable

        from .purchase_schema_v1 import migration_tables

        for table in migration_tables():
            db.execute(str(CreateTable(table).compile(dialect=dialect())))
            for idx in table.indexes:
                db.execute(str(CreateIndex(idx).compile(dialect=dialect())))
        db.execute("CREATE INDEX ix_mov_code_id ON movimientos(codigo,id)")
        db.execute(
            "CREATE UNIQUE INDEX uq_initial ON movimientos(codigo) WHERE kind='INITIAL_STOCK'"
        )
        db.execute("INSERT INTO inventory_schema VALUES (2)")


STOCK = """COALESCE((SELECT balance FROM movimientos m WHERE m.codigo=p.codigo
                     ORDER BY m.id DESC LIMIT 1),0)"""


class Ledger(SalesStore):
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
            return dict(
                totals,
                by_brand=distribution("marca"),
                by_category=distribution("categoria"),
                recent=self._query("SELECT * FROM movimientos ORDER BY id DESC LIMIT 5"),
                latest=self._query(
                    "SELECT codigo,marca,modelo FROM productos ORDER BY "
                    + self.insertion_order
                    + " DESC LIMIT 5"
                ),
            )

    def inventory(self, code, page, history):
        sql = (
            "SELECT * FROM movimientos"
            if history
            else f"SELECT codigo,marca,modelo,color,talla,active,{STOCK} AS balance FROM productos p"
        )
        if code:
            sql += " WHERE codigo=:code"
        sql += " ORDER BY " + ("id DESC" if history else "codigo")
        return self._query(
            sql + " LIMIT 25 OFFSET :start",
            start=(page - 1) * 25,
            **({"code": code} if code else {}),
        )

    def movement(self, code, key=""):
        sql = "SELECT * FROM movimientos WHERE codigo=:code"
        if key:
            rows = self._query(sql + " AND request_key=:key", code=code, key=key)
        else:
            rows = self._query(sql + " ORDER BY id DESC LIMIT 1", code=code)
        return rows[0] if rows else None

    def append_movement(self, data):
        return self._query(
            """INSERT INTO movimientos
            (codigo,kind,quantity,reason,request_key,balance,created_at)
            VALUES (:codigo,:kind,:quantity,:reason,:request_key,:balance,:created_at) RETURNING *""",
            **data,
            created_at=datetime.now(timezone.utc).isoformat(),
        )[0]

    def enrich(self, rows):
        if not rows:
            return rows
        codes = {f"c{i}": row["codigo"] for i, row in enumerate(rows)}
        args = ",".join(":" + k for k in codes)
        data = self._query(
            f"""SELECT p.codigo,{STOCK} AS stock, EXISTS(SELECT 1 FROM removed_products d WHERE d.code=p.codigo) AS deleted,
            COALESCE((SELECT ROUND(b.base * 100.0 / b.quantity) FROM purchase_allocations a
             JOIN purchase_items b ON b.id=a.item_id JOIN purchases h ON h.id=b.purchase_id
             WHERE a.code=p.codigo AND h.status='CONFIRMED'
             ORDER BY h.issued DESC,h.registered DESC,b.line_no DESC LIMIT 1),(SELECT l.cost FROM stock_lines l JOIN stock_batches h ON h.id=l.batch WHERE l.code=p.codigo AND l.cost IS NOT NULL AND h.reversal IS NULL ORDER BY h.cutoff DESC,h.created DESC LIMIT 1)) AS cost
            FROM productos p WHERE p.codigo IN ({args})""",
            **codes,
        )
        info = {i["codigo"]: i for i in data}
        return [dict(row, **info.get(row["codigo"], {})) for row in rows]

    def referenced(self, code, skip_batch="", skip_movement=0):

        refs = self._query(
            """SELECT 1 FROM movimientos WHERE codigo=:code AND id<>:skip_movement
            UNION ALL SELECT 1 FROM stock_lines WHERE code=:code AND batch<>:skip_batch
            UNION ALL SELECT 1 FROM physical_counts WHERE code=:code
            UNION ALL SELECT 1 FROM sale_items WHERE code=:code
            UNION ALL SELECT 1 FROM purchase_allocations WHERE code=:code
            UNION ALL SELECT 1 FROM purchases WHERE document LIKE :pattern
            UNION ALL SELECT 1 FROM invoice_imports WHERE snapshot LIKE :pattern
            UNION ALL SELECT 1 FROM sales_imports WHERE rotation LIKE :pattern LIMIT 1""",
            code=code,
            pattern=f"%{code}%",
            skip_batch=skip_batch,
            skip_movement=skip_movement,
        )
        return bool(refs)

    def purge(self, code):
        from ...domain.exceptions import ProductStateError

        if self.referenced(code):
            raise ProductStateError("Existen referencias. Conserva la ficha archivada.")
        self._query("DELETE FROM productos WHERE codigo=:code RETURNING codigo", code=code)

    def opening(self, code):
        return self._one(
            """SELECT b.cutoff,b.branch,b.reversal FROM stock_lines l JOIN stock_batches b ON l.batch=b.id
              WHERE l.code=:code AND l.quantity IS NOT NULL""",
            code=code,
        )

    def operation(self, uid, count=False, lock=False):
        table = "physical_counts" if count else "stock_batches"
        return self._one(
            f"SELECT * FROM {table} WHERE id=:uid" + (self.lock_suffix if lock else ""), uid=uid
        )

    def batches(self, page=1):
        return self._query(
            "SELECT * FROM stock_batches ORDER BY created DESC,id LIMIT 50 OFFSET :skip",
            skip=(page - 1) * 50,
        )

    def batch_lines(self, uid):
        return self._query("SELECT * FROM stock_lines WHERE batch=:uid ORDER BY code", uid=uid)

    def reversed_batch(self, uid, audit):
        self._query(
            "UPDATE stock_batches SET reversal=:audit WHERE id=:uid RETURNING id",
            uid=uid,
            audit=audit,
        )

    def log_operation(self, table, values):
        self._add(table, values)

    def receipt(self, key):
        return self._one("SELECT payload FROM removal_receipts WHERE id=:key", key=key)

    def unmark(self, code):
        self._query("DELETE FROM removed_products WHERE code=:code RETURNING code", code=code)
