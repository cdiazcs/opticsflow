"""Preserve source rows and the grain of incomplete sales."""
from alembic import op
import sqlalchemy as sa
from src.opticsflow.infrastructure.database.history_schema import entries

revision = "0009"
down_revision = "0008"


def upgrade():
    for table in entries(sa.MetaData()):
        table.create(op.get_bind())


def downgrade():
    if op.get_bind().scalar(sa.text("SELECT count(*) FROM history_entries")):
        raise RuntimeError("Respalda y restaura la versión anterior para conservar la trazabilidad.")
    op.drop_table("history_products")
    op.drop_table("history_entries")
