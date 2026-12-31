"""Revisión 0006. El comprobante de baja sobrevive a la restauración."""

import sqlalchemy as sa


def tables(meta):
    receipts = sa.Table(
        "removal_receipts",
        meta,
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("created", sa.Text, nullable=False),
        sa.Column("payload", sa.Text, nullable=False),
    )
    removed = sa.Table(
        "removed_products",
        meta,
        sa.Column("code", sa.String(8), sa.ForeignKey("productos.codigo"), primary_key=True),
        sa.Column("receipt", sa.String(36), sa.ForeignKey("removal_receipts.id"), nullable=False),
    )
    return receipts, removed


def revision():
    meta = sa.MetaData()
    sa.Table("productos", meta, sa.Column("codigo", sa.String(8), primary_key=True))
    return tables(meta)


def initialize_removals(db):
    from sqlalchemy.dialects.sqlite import dialect
    from sqlalchemy.schema import CreateTable

    with db:
        db.execute("BEGIN IMMEDIATE")
        for table in revision():
            db.execute(str(CreateTable(table, if_not_exists=True).compile(dialect=dialect())))
