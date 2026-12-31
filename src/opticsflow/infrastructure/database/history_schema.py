import sqlalchemy as sa


def entries(meta):
    for table, key in (("sales", "id"), ("product_identities", "product_id")):
        if table not in meta.tables:
            sa.Table(table, meta, sa.Column(key, sa.String(36), primary_key=True))
    entry = sa.Table(
        "history_entries", meta,
        sa.Column("sale_id", sa.String(36), sa.ForeignKey("sales.id"), primary_key=True),
        sa.Column("payload", sa.Text, nullable=False),
        sa.Column("documents", sa.Integer),
        sa.Column("reversed_at", sa.Text),
    )

    products = sa.Table(
        "history_products", meta,
        sa.Column("sale_id", sa.String(36), sa.ForeignKey("history_entries.sale_id"), primary_key=True),
        sa.Column("line_number", sa.Integer, primary_key=True),
        sa.Column("product_id", sa.String(36), sa.ForeignKey("product_identities.product_id"), nullable=False),
    )
    return entry, products


def initialize_history(db):
    from sqlalchemy.dialects.sqlite import dialect
    from sqlalchemy.schema import CreateTable

    for table in entries(sa.MetaData()):
        ddl = CreateTable(table, if_not_exists=True)
        db.execute(str(ddl.compile(dialect=dialect())))
