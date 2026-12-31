"""Inventario previo de fichas en papelera sobre una copia SQLite."""
import argparse
import json
import sqlite3
from contextlib import closing
from pathlib import Path


def summarize(query):
    rows=query("""
        SELECT d.code, p.active,
               (SELECT balance FROM movimientos m WHERE m.codigo=d.code
                ORDER BY id DESC LIMIT 1)
        FROM removed_products d LEFT JOIN productos p ON p.codigo=d.code
        ORDER BY d.code
    """).fetchall()
    archived=query("""
        SELECT COUNT(*) FROM productos p WHERE NOT active AND NOT EXISTS
        (SELECT 1 FROM removed_products d WHERE d.code=p.codigo)
    """).fetchone()[0]
    return {
        "archivados": archived,
        "marcados_para_revision": len(rows),
        "sin_ficha": [code for code, active, _ in rows if active is None],
        "activos_con_marca_de_baja": [code for code, active, _ in rows if active],
        "saldo_pendiente": [
            {"codigo": code, "saldo": balance}
            for code, _, balance in rows if balance
        ],
    }


def review(path: Path) -> dict:
    uri = path.resolve().as_uri() + "?mode=ro"
    with closing(sqlite3.connect(uri, uri=True)) as db:
        db.execute("BEGIN")
        return summarize(db.execute)


def dry_run(path):
    from tempfile import TemporaryDirectory
    from ..infrastructure.database.api_catalog import initialize

    with TemporaryDirectory() as folder:
        copy = Path(folder) / "trial.sqlite"
        with closing(sqlite3.connect(path.resolve().as_uri()+"?mode=ro",uri=True)) as src:
            with closing(sqlite3.connect(copy)) as dst:
                src.backup(dst)
        print(json.dumps(review(copy),ensure_ascii=False))
        initialize(copy)
        with closing(sqlite3.connect(copy)) as db:
            print("Identidades verificadas",db.execute("SELECT count(*) FROM product_identities").fetchone()[0])


def postgres_review():
    from sqlalchemy import create_engine
    from ..infrastructure.database.config import postgres_url

    engine=create_engine(postgres_url())
    try:
        with engine.begin() as conn:
            conn.exec_driver_sql("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
            print(json.dumps(summarize(conn.exec_driver_sql),ensure_ascii=False))
    finally:
        engine.dispose()


if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("copia",type=Path,nargs="?")
    parser.add_argument("--postgres",action="store_true")
    parser.add_argument("--dry-run",action="store_true")
    args=parser.parse_args()
    if args.postgres and not args.copia:
        postgres_review()
    elif args.copia and not args.postgres:
        if args.dry_run:
            dry_run(args.copia)
        else:
            print(json.dumps(review(args.copia),ensure_ascii=False))
    else:
        parser.error("Indica una copia SQLite o --postgres")
