"""Esquema congelado para Alembic 0003 e inventario SQLite 2."""

import sqlalchemy as sa


def tables(metadata):
    def col(name, typ=sa.Text, *args, **opts):
        return sa.Column(name, typ, *args, nullable=False, **opts)

    def money(name, scale=2):
        return col(name, sa.Numeric(16, scale), sa.CheckConstraint(f"{name} >= 0"))

    def pk():
        return col("id", sa.String(36), primary_key=True)

    def ref(name, target):
        return col(name, sa.String(36), sa.ForeignKey(target + ".id"))

    suppliers = sa.Table(
        "suppliers",
        metadata,
        pk(),
        col("ruc", sa.String(11), unique=True),
        col("name"),
        col("trade_name"),
        col("contact"),
        col("active", sa.Boolean),
        sa.CheckConstraint("length(ruc)=11 AND length(trim(name))>0"),
    )
    purchases = sa.Table(
        "purchases",
        metadata,
        pk(),
        ref("supplier_id", "suppliers"),
        col("doc_type"),
        col("series"),
        col("number"),
        col("serial_key"),
        col("issued"),
        col("due"),
        col("currency"),
        col("payment"),
        money("subtotal"),
        money("discount"),
        money("tax"),
        money("total"),
        col("status"),
        col("registered"),
        col("version", sa.Integer),
        col("document"),
        col("units", sa.BigInteger),
        sa.CheckConstraint("status IN ('DRAFT','PENDING_REVIEW','CONFIRMED','CANCELLED')"),
        sa.UniqueConstraint("supplier_id", "doc_type", "series", "serial_key", name="uq_purchase"),
    )
    sa.Index("ix_purchases_date", purchases.c.status, purchases.c.issued)
    imports = sa.Table(
        "invoice_imports",
        metadata,
        ref("purchase_id", "purchases"),
        col("source"),
        col("snapshot"),
        sa.PrimaryKeyConstraint("purchase_id"),
    )
    items = sa.Table(
        "purchase_items",
        metadata,
        pk(),
        ref("purchase_id", "purchases"),
        col("line_no", sa.Integer),
        col("sku"),
        col("brand"),
        col("model"),
        col("color"),
        col("size"),
        col("material"),
        col("description"),
        col("quantity", sa.Integer),
        money("cost", 6),
        money("base"),
        money("discount"),
        sa.Column("tax", sa.Numeric(16, 2)),
        sa.Column("gross", sa.Numeric(16, 2)),
        col("basis"),
        col("match_status"),
        sa.CheckConstraint("quantity>0"),
        sa.UniqueConstraint("purchase_id", "line_no"),
    )
    splits = sa.Table(
        "purchase_allocations",
        metadata,
        ref("item_id", "purchase_items"),
        col("code", sa.String(8), sa.ForeignKey("productos.codigo")),
        col("quantity", sa.Integer),
        col("movement_id", sa.BigInteger, sa.ForeignKey("movimientos.id")),
        sa.Column("reversal_id", sa.BigInteger, sa.ForeignKey("movimientos.id")),
        sa.CheckConstraint("quantity>0"),
        sa.PrimaryKeyConstraint("item_id", "code"),
    )
    return suppliers, purchases, imports, items, splits


def migration_tables():
    metadata = sa.MetaData()
    sa.Table("productos", metadata, sa.Column("codigo", sa.String(8), primary_key=True))
    sa.Table("movimientos", metadata, sa.Column("id", sa.BigInteger, primary_key=True))
    return tables(metadata)
