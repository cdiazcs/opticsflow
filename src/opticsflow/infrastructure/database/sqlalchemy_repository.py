"""Persistencia PostgreSQL sin objetos ORM fuera del adaptador."""

import json
from contextlib import contextmanager
from decimal import Decimal

from sqlalchemy import func, insert, or_, select, text, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ...application.ports import RepositoryError
from ...domain.exceptions import (
    DuplicateProductError,
    InvalidProductError,
    VariantConflictError,
)
from ...domain.identity import clave_variante
from ...domain.products import FIELDS, Product, clean
from ..printing.renderer import aviso_impresion
from .ledger import Ledger
from .models import ProductRecord as Row


def values(product: Product) -> dict:
    data = {k: product[k] for k in FIELDS}
    data["precio"] = Decimal(product["precio"])
    data["copias"] = int(product["copias"])
    try:
        data["print_issue"] = bool(aviso_impresion(product))
    except InvalidProductError:
        # La restricción SQL de código sigue siendo la última garantía del lote.
        data["print_issue"] = True
    return data


def product(row: Row) -> Product:
    data = {k: str(getattr(row, k)) for k in FIELDS}
    return dict(data, variante=clave_variante(data), active=row.active)


class SQLAlchemyProductRepository(Ledger):
    movement_day = "(CAST(created_at AT TIME ZONE 'America/Lima' AS date) - DATE '1970-01-01')"
    lock_suffix = " FOR UPDATE"

    def _query(self, sql, **params):
        return [dict(row) for row in self.session.execute(text(sql), params).mappings()]

    def __init__(self, session: Session):
        self.session = session
        self.writing = False

    @contextmanager
    def transaction(self):
        try:
            with self.session.begin():
                self.writing = True
                yield
        except IntegrityError as exc:
            constraint = exc.orig.diag.constraint_name
            if constraint == "uq_purchase":
                from ...domain.purchases import PurchaseConflict

                raise PurchaseConflict("El documento ya existe.") from exc
            if constraint == "uq_producto_codigo":
                raise DuplicateProductError() from exc
            if constraint == "uq_producto_variante":
                raise VariantConflictError() from exc
            raise RepositoryError() from exc
        finally:
            self.writing = False

    @contextmanager
    def snapshot(self):
        with self.session.begin():
            self.session.execute(text("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY"))
            yield

    def ready(self):
        revision = self.session.scalar(text("SELECT version_num FROM alembic_version"))
        if revision != "0006":
            raise RepositoryError()
        self.session.execute(select(Row).limit(0))
        self.session.execute(text("SELECT balance FROM movimientos LIMIT 0"))
        self.session.execute(text("SELECT status FROM purchases LIMIT 0"))
        self.session.execute(text("SELECT status FROM sales LIMIT 0"))

    def get(self, codigo: str) -> Product | None:
        query = select(Row).where(Row.codigo == codigo)
        if self.writing:
            query = query.with_for_update()
        row = self.session.scalar(query)
        return product(row) if row is not None else None

    def matches(self, codigo: str, variante: str) -> list[Product]:
        return self.candidates([codigo], [variante])

    def candidates(self, codes, keys):
        rows = {}
        for i in range(0, max(len(codes), len(keys)), 500):
            terms = [Row.codigo.in_(codes[i : i + 500])]
            if keys:
                terms.append(Row.variante.in_([json.loads(k) for k in keys[i : i + 500]]))
            query = select(Row).where(or_(*terms))
            for row in self.session.scalars(query):
                rows[row.codigo] = product(row)
        return list(rows.values())

    def insert(self, producto: Product, variante: str):
        self.insert_many([producto])

    def insert_many(self, products):
        if products:
            self.session.execute(
                insert(Row), [dict(values(p), active=bool(p.get("active", True))) for p in products]
            )

    def update(self, producto: Product, variante: str):
        self.session.execute(
            update(Row).where(Row.codigo == producto["codigo"]).values(**values(producto))
        )

    def set_active(self, codigo: str, active: bool):
        self.session.execute(update(Row).where(Row.codigo == codigo).values(active=active))

    def list_all(self):
        return [product(r) for r in self.session.scalars(select(Row).order_by(Row.id.desc()))]

    def search(self, *, q, categoria, marca, active, sort, order, limit, offset):
        columns = {k: getattr(Row, k) for k in ("codigo", "marca", "modelo", "categoria", "precio")}
        col = columns[sort]
        filters = []
        if q:
            filters.append(
                or_(
                    *(
                        c.contains(clean(q), autoescape=True)
                        for c in (Row.codigo, Row.marca, Row.modelo)
                    )
                )
            )
        if categoria:
            filters.append(Row.categoria == clean(categoria))
        if marca:
            filters.append(Row.marca == clean(marca))
        if active == "deleted":
            filters.append(text("productos.codigo IN (SELECT code FROM removed_products)"))
        elif active is not None:
            if not active:
                filters.append(text("productos.codigo NOT IN (SELECT code FROM removed_products)"))
            filters.append(Row.active.is_(active))
        query = (
            select(Row).where(*filters).order_by(col.desc() if order == "desc" else col, Row.codigo)
        )
        with self.snapshot():
            total = self.session.scalar(select(func.count()).select_from(Row).where(*filters))
            rows = [product(r) for r in self.session.scalars(query.limit(limit).offset(offset))]
        return rows, total
