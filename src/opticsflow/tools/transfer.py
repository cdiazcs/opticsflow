"""Transferencia integral REST a un esquema PostgreSQL vacío. Ensayo por defecto."""

import argparse
import sqlite3
from contextlib import closing
from datetime import datetime
from decimal import Decimal
from pathlib import Path

import sqlalchemy as sa

from ..infrastructure.database.config import postgres_url
from ..infrastructure.database.models import Base


def verify(conn):
    invalid = conn.execute(
        sa.text("""WITH chain AS (
      SELECT balance,kind,quantity,lag(balance,1,0) OVER (PARTITION BY product_id ORDER BY id) prev
      FROM movimientos)
      SELECT count(*) FROM chain WHERE balance<>prev+CASE WHEN kind IN ('SALE','ADJUSTMENT_OUT','RETURN_OUT')
      THEN -quantity ELSE quantity END""")
    ).scalar_one()
    if invalid:
        raise ValueError("Saldos inconsistentes")
    return dict(
        conn.execute(
            sa.text("""SELECT product_id,balance FROM movimientos
      WHERE id IN (SELECT max(id) FROM movimientos GROUP BY product_id)""")
        ).all()
    )


def transfer(path, engine, apply=False):
    tables = Base.metadata.sorted_tables
    report = {}
    with (
        closing(sqlite3.connect(Path(path).resolve().as_uri() + "?mode=ro", uri=True)) as db,
        engine.connect() as dst,
    ):
        db.row_factory = sqlite3.Row
        db.execute("BEGIN")
        if (
            db.execute("PRAGMA integrity_check").fetchone()[0] != "ok"
            or db.execute("PRAGMA foreign_key_check").fetchone()
        ):
            raise ValueError("Integridad SQLite inválida")
        actual = {r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        unknown = (
            actual
            - set(Base.metadata.tables)
            - {"inventory_schema", "sales_schema", "sqlite_sequence"}
        )
        if unknown:
            raise ValueError("Hay tablas sin correspondencia")
        if dst.scalar(sa.text("SELECT version_num FROM alembic_version")) != "0011":
            raise ValueError("Comprueba Alembic")
        dst.execute(sa.text("SET LOCAL lock_timeout='5s'"))
        dst.execute(
            sa.text("LOCK TABLE " + ",".join(t.name for t in tables) + " IN ACCESS EXCLUSIVE MODE")
        )
        for t in tables:
            if dst.scalar(sa.select(sa.func.count()).select_from(t)):
                raise ValueError("Destino no vacío")
        for table in tables:
            name = table.name
            if name not in actual:
                if name in {
                    "stock_lines",
                    "sale_removals", "sale_edits", "history_entries", "history_products",
                    "stock_batches",
                    "physical_counts",
                    "sale_notes",
                    "return_reasons","removal_receipts","removed_products","reference_costs",
                }:
                    continue
                raise ValueError("Falta tabla de origen")
            cursor = db.execute(f"SELECT * FROM {name} ORDER BY rowid")
            fields = {c[0] for c in cursor.description}
            if fields - set(table.c.keys()):
                raise ValueError("Columnas sin correspondencia")
            n = 0
            while rows := cursor.fetchmany(500):
                values = []
                for row in rows:
                    data = dict(row)
                    n += 1
                    if name == "productos":
                        del data["variante"]
                        data.update(id=n, copias=int(data["copias"]))
                    for k, v in data.items():
                        if v is None:
                            continue
                        typ = table.c[k].type
                        if isinstance(typ, sa.Boolean):
                            if v not in (0, 1):
                                raise ValueError("Booleano inválido")
                            data[k] = bool(v)
                        elif isinstance(typ, sa.Numeric):
                            data[k] = Decimal(str(v))
                        elif isinstance(typ, sa.DateTime):
                            data[k] = datetime.fromisoformat(v)
                    values.append(data)
                dst.execute(table.insert(), values)
            if dst.scalar(sa.select(sa.func.count()).select_from(table)) != n:
                raise ValueError("Conteo diferente")
            report[name] = n
            if name in ("productos", "movimientos"):
                next_id = (dst.scalar(sa.select(sa.func.max(table.c.id))) or 0) + 1
                dst.execute(sa.text(f"ALTER TABLE {name} ALTER COLUMN id RESTART WITH {next_id}"))
        source = dict(
            db.execute(
                "SELECT product_id,balance FROM movimientos WHERE id IN (SELECT max(id) FROM movimientos GROUP BY product_id)"
            )
        )
        if verify(dst) != source:
            raise ValueError("Saldos finales distintos")
        if apply:
            dst.commit()
        else:
            dst.rollback()
    return report


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("sqlite", type=Path)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--apply", action="store_true")
    mode.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    engine = sa.create_engine(postgres_url(), hide_parameters=True)
    try:
        print("Aplicado" if args.apply else "Ensayo", transfer(args.sqlite, engine, args.apply))
    except (sa.exc.SQLAlchemyError, sqlite3.Error):
        raise SystemExit(
            "Transferencia abortada. Comprueba esquema, integridad y permisos."
        ) from None
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
