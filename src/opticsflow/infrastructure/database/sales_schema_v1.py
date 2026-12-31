"""Revisión congelada. Importes en céntimos enteros en ambos motores."""

import sqlalchemy as sa


def tables(meta):
    def field(key, kind=sa.Text, *args, **kw):
        return sa.Column(key, kind, *args, nullable=False, **kw)

    def pk():
        return field("id", sa.String(36), primary_key=True)

    def ref(key, table):
        return field(key, sa.String(36), sa.ForeignKey(table + ".id"))

    def number(key):
        return field(key, sa.BigInteger, sa.CheckConstraint(key + ">=0"))

    batches = sa.Table(
        "sales_imports",
        meta,
        pk(),
        field("created"),
        field("mode"),
        field("summary"),
        field("rotation"),
    )
    sales = sa.Table(
        "sales",
        meta,
        pk(),
        field("branch"),
        field("doc_type"),
        field("document"),
        field("doc_key"),
        sa.Column("external_ref", sa.Text, unique=True),
        field("issued"),
        field("currency"),
        field("source"),
        field("status"),
        field("payment_status"),
        field("fingerprint"),
        field("created"),
        sa.Column("batch_id", sa.String(36), sa.ForeignKey("sales_imports.id")),
        number("subtotal"),
        number("discount"),
        sa.Column("tax", sa.BigInteger),
        number("total"),
        sa.Column("paid", sa.BigInteger),
        number("refunded"),
        field("detail", sa.Boolean),
        sa.UniqueConstraint("branch", "doc_type", "doc_key", name="uq_sale_document"),
        sa.CheckConstraint("refunded<=total AND (paid IS NULL OR paid BETWEEN 0 AND total)"),
        sa.CheckConstraint(
            "status IN ('DRAFT','CONFIRMED','CANCELLED','PARTIALLY_RETURNED','RETURNED')"
        ),
    )
    sa.Index("ix_sales_issued", sales.c.issued, sales.c.status)
    items = sa.Table(
        "sale_items",
        meta,
        ref("sale_id", "sales"),
        field("code", sa.String(8), sa.ForeignKey("productos.codigo")),
        *[
            field(k)
            for k in ("brand", "model", "category", "color", "size", "material", "supplier")
        ],
        number("quantity"),
        number("price"),
        number("discount"),
        number("net"),
        number("returned"),
        number("refund"),
        sa.Column("cost", sa.BigInteger),
        sa.Column("movement_id", sa.BigInteger, sa.ForeignKey("movimientos.id")),
        sa.PrimaryKeyConstraint("sale_id", "code"),
        sa.CheckConstraint("quantity>0 AND returned<=quantity AND refund<=net"),
    )
    sa.Index("ix_sales_item_code", items.c.code, items.c.sale_id)
    returns = sa.Table(
        "sale_returns",
        meta,
        pk(),
        ref("sale_id", "sales"),
        field("request_key"),
        field("fingerprint"),
        field("created"),
        field("kind"),
        number("amount"),
        sa.UniqueConstraint("sale_id", "request_key"),
    )
    parts = sa.Table(
        "sale_return_items",
        meta,
        ref("return_id", "sale_returns"),
        field("code", sa.String(8), sa.ForeignKey("productos.codigo")),
        number("quantity"),
        number("amount"),
        field("restock", sa.Boolean),
        sa.Column("movement_id", sa.BigInteger, sa.ForeignKey("movimientos.id")),
        sa.PrimaryKeyConstraint("return_id", "code"),
    )
    return batches, sales, items, returns, parts


def migration_tables():
    meta = sa.MetaData()
    sa.Table("productos", meta, sa.Column("codigo", sa.String(8), primary_key=True))
    sa.Table("movimientos", meta, sa.Column("id", sa.BigInteger, primary_key=True))
    return tables(meta)


def initialize_sales(db):
    from sqlalchemy.dialects.sqlite import dialect
    from sqlalchemy.schema import CreateIndex, CreateTable

    # Nueva tabla con CHECK ampliado. Los identificadores y las referencias de compras se conservan.
    db.execute("PRAGMA foreign_keys=OFF")
    with db:
        db.execute("BEGIN IMMEDIATE")
        db.execute("CREATE TABLE IF NOT EXISTS sales_schema(version INTEGER PRIMARY KEY)")
        current = db.execute("SELECT max(version) FROM sales_schema").fetchone()[0]
        if current == 1:
            return
        if current is not None:
            raise ValueError("Versión de ventas desconocida.")
        ddl = db.execute(
            "SELECT sql FROM sqlite_master WHERE name='movimientos' AND type='table'"
        ).fetchone()[0]
        if "'PURCHASE'" not in ddl:
            raise ValueError("Se requiere inventario versión 2.")
        indices = db.execute(
            "SELECT sql FROM sqlite_master WHERE type='index' AND tbl_name='movimientos' AND sql IS NOT NULL"
        ).fetchall()
        db.execute(
            ddl.replace("movimientos", "movimientos_new", 1).replace(
                "'PURCHASE'", "'PURCHASE','SALE'"
            )
        )
        db.execute("INSERT INTO movimientos_new SELECT * FROM movimientos")
        db.execute("DROP TABLE movimientos")
        db.execute("ALTER TABLE movimientos_new RENAME TO movimientos")
        for idx in indices:
            db.execute(idx[0])
        for table in migration_tables():
            db.execute(str(CreateTable(table).compile(dialect=dialect())))
            for idx in table.indexes:
                db.execute(str(CreateIndex(idx).compile(dialect=dialect())))
        if db.execute("PRAGMA foreign_key_check").fetchone():
            raise ValueError("Referencias inconsistentes al migrar ventas.")
        db.execute("INSERT INTO sales_schema VALUES(1)")
