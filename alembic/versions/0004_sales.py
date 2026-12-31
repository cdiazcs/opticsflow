"""Ventas, devoluciones e importaciones históricas."""

from alembic import op
from src.opticsflow.infrastructure.database.sales_schema_v1 import migration_tables

revision = "0004"
down_revision = "0003"
previous = "'INITIAL_STOCK','ADJUSTMENT_IN','ADJUSTMENT_OUT','RETURN_IN','RETURN_OUT','PURCHASE'"


def kinds(allowed):
    op.drop_constraint("ck_kind", "movimientos", type_="check")
    op.create_check_constraint("ck_kind", "movimientos", f"kind IN ({allowed})")


def upgrade():
    kinds(previous + ",'SALE'")
    for table in migration_tables():
        table.create(op.get_bind())


def downgrade():
    kinds(previous)
    for table in reversed(migration_tables()):
        table.drop(op.get_bind())
