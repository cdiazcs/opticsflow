from alembic import op
import sqlalchemy as sa
from src.opticsflow.infrastructure.database.sale_removals import table
revision = "0011"
down_revision = "0010"


def upgrade():
    table(sa.MetaData()).create(op.get_bind())


def downgrade():
    if op.get_bind().scalar(sa.text("SELECT count(*) FROM sale_removals")):
        raise RuntimeError("Conserva la auditoría de ventas eliminadas antes de retroceder.")
    op.drop_table("sale_removals")
