from datetime import datetime
from decimal import Decimal

import sqlalchemy as sa
from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    Computed,
    DateTime,
    ForeignKey,
    Identity,
    Index,
    Integer,
    Numeric,
    SmallInteger,
    String,
    Text,
    UniqueConstraint,
    func,
    text,
    true,
)
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

from .operations_schema import tables as operations_tables
from .purchase_schema_v1 import tables
from .removal_schema import tables as removal_tables
from .sales_schema_v1 import tables as sales_tables


class Base(DeclarativeBase):
    pass


class ProductRecord(Base):
    __tablename__ = "productos"
    __table_args__ = (
        UniqueConstraint("codigo", name="uq_producto_codigo"),
        UniqueConstraint("variante", name="uq_producto_variante"),
        CheckConstraint("codigo ~ '^[0-9]{8}$'", name="ck_codigo"),
        CheckConstraint("precio > 0 AND precio < 1000000", name="ck_precio"),
        CheckConstraint("copias BETWEEN 1 AND 500", name="ck_copias"),
        CheckConstraint(
            "btrim(categoria) <> '' AND btrim(marca) <> '' AND btrim(modelo) <> ''", name="ck_ficha"
        ),
        Index("ix_productos_marca_codigo", "marca", "codigo"),
        Index("ix_productos_active_codigo", "active", "codigo"),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    product_id: Mapped[str] = mapped_column(String(36),ForeignKey("product_identities.product_id"),unique=True)
    codigo: Mapped[str] = mapped_column(String(8))
    categoria: Mapped[str] = mapped_column(String(160))
    marca: Mapped[str] = mapped_column(String(160))
    modelo: Mapped[str] = mapped_column(String(160))
    color: Mapped[str] = mapped_column(String(160), server_default="")
    talla: Mapped[str] = mapped_column(String(160), server_default="")
    precio: Mapped[Decimal] = mapped_column(Numeric(8, 2))
    copias: Mapped[int] = mapped_column(SmallInteger, server_default="1")
    active: Mapped[bool] = mapped_column(Boolean, server_default=true())
    # El dominio ya convirtió a mayúsculas y compactó los espacios.
    variante: Mapped[list[str]] = mapped_column(
        ARRAY(Text),
        Computed(
            "ARRAY[replace(marca,' ',''),replace(modelo,' ',''),"
            "replace(color,' ',''),replace(talla,' ','')]",
            persisted=True,
        ),
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )
    print_issue: Mapped[bool | None]


class MovementRecord(Base):
    __tablename__ = "movimientos"
    __table_args__ = (
        UniqueConstraint("product_id", "request_key", name="uq_mov_request"),
        CheckConstraint("quantity BETWEEN 1 AND 999999999", name="ck_quantity"),
        CheckConstraint("balance BETWEEN 0 AND 999999999", name="ck_balance"),
        CheckConstraint("length(trim(reason)) > 0", name="ck_reason"),
        CheckConstraint(
            "kind IN ('INITIAL_STOCK','ADJUSTMENT_IN','ADJUSTMENT_OUT','RETURN_IN','RETURN_OUT','PURCHASE','SALE')",
            name="ck_kind",
        ),
        Index("ix_mov_code_id", "product_id", "id"),
        Index("uq_initial", "product_id", unique=True, postgresql_where=text("kind='INITIAL_STOCK'")),
    )
    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    codigo: Mapped[str] = mapped_column(String(8))
    product_id: Mapped[str] = mapped_column(String(36),ForeignKey("product_identities.product_id"))
    kind: Mapped[str] = mapped_column(String(20))
    quantity: Mapped[int] = mapped_column(Integer)
    balance: Mapped[int] = mapped_column(Integer)
    reason: Mapped[str] = mapped_column(String(240))
    request_key: Mapped[str] = mapped_column(String(36))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


purchase_tables = tables(Base.metadata)
sales_metadata = sales_tables(Base.metadata)


operations_tables(Base.metadata)


removal_metadata = removal_tables(Base.metadata)

reference_costs = sa.Table(
    "reference_costs",
    Base.metadata,
    sa.Column("code", sa.String(8), sa.ForeignKey("productos.codigo"), primary_key=True),
    sa.Column("cost", sa.BigInteger, nullable=True),
    sa.CheckConstraint("cost >= 0", name="ck_reference_cost"),
)

from .identity_schema import configure
configure(Base.metadata)

from .history_schema import entries
entries(Base.metadata)

from .sale_audit import table as audit_table
audit_table(Base.metadata)

from .sale_removals import table as removal_sale_table
removal_sale_table(Base.metadata)
