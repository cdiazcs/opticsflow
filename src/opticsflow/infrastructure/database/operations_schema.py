"""Revisión 0005. Las tablas auxiliares no cambian el kardex histórico."""

import sqlalchemy as sa


def tables(meta):
    def field(name, kind=sa.Text, *args, **kwargs):
        return sa.Column(name, kind, *args, nullable=False, **kwargs)

    def key():
        return field("id", sa.String(36), primary_key=True)

    def code():
        return field("code", sa.String(8), sa.ForeignKey("productos.codigo"))

    batches = sa.Table(
        "stock_batches",
        meta,
        key(),
        field("branch"),
        field("cutoff"),
        field("mode"),
        field("created"),
        field("summary"),
        sa.Column("reversal", sa.Text),
    )
    lines = sa.Table(
        "stock_lines",
        meta,
        field("batch", sa.String(36), sa.ForeignKey("stock_batches.id")),
        code(),
        sa.Column("quantity", sa.Integer),
        sa.Column("cost", sa.BigInteger),
        field("details"),
        sa.Column("movement", sa.BigInteger, sa.ForeignKey("movimientos.id")),
        sa.PrimaryKeyConstraint("batch", "code"),
        sa.CheckConstraint("quantity>=0 AND cost>=0"),
    )
    cond = sa.text("quantity IS NOT NULL")
    sa.Index("one_opening", lines.c.code, unique=True, sqlite_where=cond, postgresql_where=cond)
    counts = sa.Table(
        "physical_counts",
        meta,
        key(),
        code(),
        field("previous", sa.Integer),
        field("actual", sa.Integer),
        field("reason"),
        field("created"),
        sa.Column("movement", sa.BigInteger, sa.ForeignKey("movimientos.id")),
    )
    notes = sa.Table(
        "sale_notes",
        meta,
        field("sale_id", sa.String(36), sa.ForeignKey("sales.id"), primary_key=True),
        field("method"),
        field("customer"),
        field("cancel_reason"),
    )
    reasons = sa.Table(
        "return_reasons",
        meta,
        field("return_id", sa.String(36), sa.ForeignKey("sale_returns.id"), primary_key=True),
        field("reason"),
    )
    return batches, lines, counts, notes, reasons


def revision():
    meta = sa.MetaData()
    for name, key, kind in [
        ("productos", "codigo", sa.String(8)),
        ("movimientos", "id", sa.BigInteger),
        ("sales", "id", sa.String(36)),
        ("sale_returns", "id", sa.String(36)),
    ]:
        sa.Table(name, meta, sa.Column(key, kind, primary_key=True))
    return tables(meta)


def initialize_operations(db):
    from sqlalchemy.dialects.sqlite import dialect
    from sqlalchemy.schema import CreateIndex, CreateTable

    with db:
        db.execute("BEGIN IMMEDIATE")
        for table in revision():
            db.execute(str(CreateTable(table, if_not_exists=True).compile(dialect=dialect())))
            for idx in table.indexes:
                db.execute(str(CreateIndex(idx, if_not_exists=True).compile(dialect=dialect())))
