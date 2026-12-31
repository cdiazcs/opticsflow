"""Compras e inventario de entradas trazables."""

from alembic import op
from src.opticsflow.infrastructure.database.purchase_schema_v1 import migration_tables

revision = "0003"
down_revision = "0002"
original = "'INITIAL_STOCK','ADJUSTMENT_IN','ADJUSTMENT_OUT','RETURN_IN','RETURN_OUT'"


def kinds(allowed):
    op.drop_constraint("ck_kind", "movimientos", type_="check")
    op.create_check_constraint("ck_kind", "movimientos", f"kind IN ({allowed})")


def upgrade():
    kinds(original + ",'PURCHASE'")
    for table in migration_tables():
        table.create(op.get_bind())


def downgrade():
    kinds(original)
    for table in reversed(migration_tables()):
        table.drop(op.get_bind())
