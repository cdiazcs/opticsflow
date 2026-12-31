from alembic import op
import sqlalchemy as sa
from src.opticsflow.infrastructure.database.sale_audit import table

revision = "0010"
down_revision = "0009"


def upgrade():
    table(sa.MetaData()).create(op.get_bind())


def downgrade():
    if op.get_bind().scalar(sa.text("SELECT count(*) FROM sale_edits")):
        raise RuntimeError("El historial de modificaciones requiere conservar esta migración.")
    op.drop_table("sale_edits")
