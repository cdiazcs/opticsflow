"""Kardex e indicador de impresión. NULL identifica fichas pendientes."""
from alembic import op
import sqlalchemy as sa

revision = "0002"
down_revision = "0001"


def upgrade():
    op.add_column("productos", sa.Column("print_issue", sa.Boolean()))
    op.create_table("movimientos",
        sa.Column("id", sa.BigInteger(), sa.Identity(), primary_key=True),
        sa.Column("codigo", sa.String(8), sa.ForeignKey("productos.codigo"), nullable=False),
        sa.Column("kind", sa.String(20), nullable=False),
        sa.Column("quantity", sa.Integer(), nullable=False),
        sa.Column("balance", sa.Integer(), nullable=False),
        sa.Column("reason", sa.String(240), nullable=False),
        sa.Column("request_key", sa.String(36), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("codigo", "request_key", name="uq_mov_request"),
        sa.CheckConstraint("quantity BETWEEN 1 AND 999999999", name="ck_quantity"),
        sa.CheckConstraint("balance BETWEEN 0 AND 999999999", name="ck_balance"),
        sa.CheckConstraint("length(trim(reason)) > 0", name="ck_reason"),
        sa.CheckConstraint("kind IN ('INITIAL_STOCK','ADJUSTMENT_IN','ADJUSTMENT_OUT','RETURN_IN','RETURN_OUT')",
                           name="ck_kind"))
    op.create_index("ix_mov_code_id", "movimientos", ["codigo", "id"])
    op.create_index("uq_initial", "movimientos", ["codigo"], unique=True,
                    postgresql_where=sa.text("kind='INITIAL_STOCK'"))


def downgrade():
    op.drop_table("movimientos")
    op.drop_column("productos", "print_issue")
