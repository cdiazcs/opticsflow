"""Benchmark sintético en esquemas desechables de una base exclusiva *_bench."""
import argparse
import json
import os
from time import perf_counter
from uuid import uuid4

from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, text
from sqlalchemy.schema import CreateSchema, DropSchema

from ..application.imports import analizar
from ..infrastructure.database.config import postgres_url
from ..infrastructure.database.session import Postgres


def synthetic(i):
    return {"sheet": "Demo", "row": i % 5000 + 2, "product": {
        "codigo": f"{i:08}", "categoria": "DEMO", "marca": f"M{i % 100:02}",
        "modelo": f"MODELO{i:06}", "precio": "10.25", "copias": 1}}


QUERIES = {
    "code": "WHERE codigo='00000007'",
    "brand": "WHERE marca='M07' ORDER BY codigo LIMIT 25",
    "model": "WHERE modelo LIKE '%000007%'",
    "active": "WHERE active ORDER BY codigo LIMIT 25",
    "page": "ORDER BY codigo LIMIT 25 OFFSET :offset",
}


def benchmark(url, size):
    schema = "bench_" + uuid4().hex
    admin = create_engine(url, hide_parameters=True)
    with admin.begin() as conn:
        conn.execute(CreateSchema(schema))
    db = Postgres(url.update_query_dict({"options": "-csearch_path=" + schema}).render_as_string(hide_password=False))
    try:
        with db.engine.begin() as conn:
            cfg = Config("alembic.ini")
            cfg.attributes["connection"] = conn
            command.upgrade(cfg, "head")
        start = perf_counter()
        for first in range(0, size, 5000):
            rows = [synthetic(i) for i in range(first, min(size, first+5000))]
            with db.repository() as repo:
                analizar(repo, rows, confirmar=True)
        report = {"size": size, "import_s": round(perf_counter() - start, 3)}
        with db.engine.begin() as conn:
            conn.execute(text("ANALYZE productos"))
            assert conn.scalar(text("SELECT count(*) FROM productos")) == size
            report["index_bytes"] = conn.scalar(text("SELECT pg_indexes_size('productos')"))
            for key, sql in QUERIES.items():
                plan = conn.scalar(text("EXPLAIN (ANALYZE, FORMAT JSON) SELECT * FROM productos " + sql),
                                   {"offset": size // 2})[0]
                node = plan["Plan"]
                while node.get("Plans"):
                    node = node["Plans"][0]
                report[key] = [plan["Execution Time"], node["Node Type"], node.get("Index Name")]
        print(json.dumps(report), flush=True)
    finally:
        db.close()
        with admin.begin() as conn:
            conn.execute(DropSchema(schema, cascade=True))
        admin.dispose()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sizes", nargs="+", type=int, choices=[1000, 10000, 100000])
    url = postgres_url(os.environ["OPTICSFLOW_BENCH_URL"])
    if not url.database.endswith("_bench"):
        parser.error("Utiliza una base desechable *_bench")
    for n in parser.parse_args().sizes:
        benchmark(url, n)
