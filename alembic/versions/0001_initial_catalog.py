"""initial_catalog

Revision ID: 0001
Revises:
Create Date: 2026-12-30 12:19:27.961979

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = '0001'
down_revision: Union[str, Sequence[str], None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table('productos',
        sa.Column('id', sa.BigInteger(), sa.Identity(always=False), nullable=False),
        sa.Column('codigo', sa.String(length=8), nullable=False),
        sa.Column('categoria', sa.String(length=160), nullable=False),
        sa.Column('marca', sa.String(length=160), nullable=False),
        sa.Column('modelo', sa.String(length=160), nullable=False),
        sa.Column('color', sa.String(length=160), server_default='', nullable=False),
        sa.Column('talla', sa.String(length=160), server_default='', nullable=False),
        sa.Column('precio', sa.Numeric(precision=8, scale=2), nullable=False),
        sa.Column('copias', sa.SmallInteger(), server_default='1', nullable=False),
        sa.Column('active', sa.Boolean(), server_default=sa.text('true'), nullable=False),
        sa.Column('variante', postgresql.ARRAY(sa.Text()), sa.Computed("ARRAY[replace(marca,' ',''),replace(modelo,' ',''),replace(color,' ',''),replace(talla,' ','')]", persisted=True), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.CheckConstraint("btrim(categoria) <> '' AND btrim(marca) <> '' AND btrim(modelo) <> ''", name='ck_ficha'),
        sa.CheckConstraint("codigo ~ '^[0-9]{8}$'", name='ck_codigo'),
        sa.CheckConstraint('copias BETWEEN 1 AND 500', name='ck_copias'),
        sa.CheckConstraint('precio > 0 AND precio < 1000000', name='ck_precio'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('codigo', name='uq_producto_codigo'),
        sa.UniqueConstraint('variante', name='uq_producto_variante')
    )
    op.create_index('ix_productos_active_codigo', 'productos', ['active', 'codigo'], unique=False)
    op.create_index('ix_productos_marca_codigo', 'productos', ['marca', 'codigo'], unique=False)


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index('ix_productos_marca_codigo', table_name='productos')
    op.drop_index('ix_productos_active_codigo', table_name='productos')
    op.drop_table('productos')
