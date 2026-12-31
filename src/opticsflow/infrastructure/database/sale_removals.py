import sqlalchemy as sa


def table(meta):
    if "sales" not in meta.tables:
        sa.Table("sales", meta, sa.Column("id", sa.String(36), primary_key=True))
    return sa.Table("sale_removals", meta,
        sa.Column("sale_id", sa.String(36), sa.ForeignKey("sales.id"), primary_key=True),
        sa.Column("created", sa.Text, nullable=False),
        sa.Column("reason", sa.Text, nullable=False),
        sa.Column("snapshot", sa.Text, nullable=False),
        sa.Column("movements", sa.Text, nullable=False))


def initialize(db):
    from sqlalchemy.schema import CreateTable
    from sqlalchemy.dialects.sqlite import dialect
    db.execute(str(CreateTable(table(sa.MetaData()),if_not_exists=True).compile(dialect=dialect())))
