"""Registro inmutable de revisiones comerciales."""
import sqlalchemy as sa


def table(meta):
    if "sales" not in meta.tables:
        sa.Table("sales", meta, sa.Column("id", sa.String(36), primary_key=True))
    return sa.Table(
        "sale_edits", meta,
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("sale_id", sa.String(36), sa.ForeignKey("sales.id"), nullable=False),
        sa.Column("created", sa.Text, nullable=False),
        sa.Column("reason", sa.Text, nullable=False),
        sa.Column("before_data", sa.Text, nullable=False),
        sa.Column("after_data", sa.Text, nullable=False),
        sa.Column("movements", sa.Text, nullable=False),
        sa.Column("actor", sa.Text),
    )


def initialize(db):
    from sqlalchemy.schema import CreateTable
    from sqlalchemy.dialects.sqlite import dialect
    db.execute(str(CreateTable(table(sa.MetaData()), if_not_exists=True).compile(dialect=dialect())))
