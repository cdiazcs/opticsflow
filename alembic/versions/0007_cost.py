"""Costo de referencia editable, independiente de los documentos."""

import sqlalchemy as sa

from alembic import op

revision = "0007"
down_revision = "0006"


def upgrade():
    op.create_table(
        "reference_costs",
        sa.Column("code", sa.String(8), sa.ForeignKey("productos.codigo"), primary_key=True),
        sa.Column("cost", sa.BigInteger, nullable=True),
        sa.CheckConstraint("cost >= 0", name="ck_reference_cost"),
    )


def downgrade():
    op.drop_table("reference_costs")
