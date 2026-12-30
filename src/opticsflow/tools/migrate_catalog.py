"""Migración explícita de un catálogo SQLite a PostgreSQL. La simulación es el valor inicial."""
import argparse
import json
import os
import sqlite3
from contextlib import closing
from pathlib import Path

from ..application.ports import RepositoryError
from ..domain.exceptions import DuplicateProductError, InvalidProductError, VariantConflictError
from ..domain.identity import clave_variante
from ..domain.products import FIELDS, validar
from ..infrastructure.database.session import Postgres


def read_source(path: Path):
    records, codes, variants = [], set(), set()
    invalid = conflicts = 0
    with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)) as db:
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA query_only=ON")
        db.execute("BEGIN")
        version = db.execute("PRAGMA user_version").fetchone()[0]
        if version not in (0, 1, 2):
            raise ValueError("Versión SQLite desconocida")
        columns = ",".join(FIELDS) + (",active" if version == 2 else "")
        for row in db.execute(f"SELECT {columns} FROM productos"):
            try:
                item = validar(dict(row))
                state = row["active"] if version == 2 else 1
                if state not in (0, 1) or row["codigo"] != item["codigo"]:
                    raise InvalidProductError()
                item["active"] = bool(state)
            except InvalidProductError:
                invalid += 1
                continue
            key = clave_variante(item)
            if item["codigo"] in codes or key in variants:
                conflicts += 1
            codes.add(item["codigo"])
            variants.add(key)
            records.append(item)
    return records, dict(version=version, total=len(records)+invalid, invalid=invalid,
                         conflicts=conflicts, existing=0, inserted=0, verified=0)


def compare(repo, records):
    codes = [r["codigo"] for r in records]
    keys = [clave_variante(r) for r in records]
    found = repo.candidates(codes, keys)
    by_code = {p["codigo"]: p for p in found}
    by_variant = {p["variante"]: p for p in found}
    missing = []
    conflicts = existing = 0
    for item, key in zip(records, keys):
        dest = by_code.get(item["codigo"]) or by_variant.get(key)
        if not dest:
            missing.append(item)
        elif all(item[k] == dest[k] for k in (*FIELDS, "active")):
            existing += 1
        else:
            conflicts += 1
    return missing, existing, conflicts


def migrate(source: Path, target: Postgres | None = None, *, apply=False):
    records, report = read_source(source)
    report.update(dry_run=not apply, destination_checked=False)
    if target is None:
        if apply:
            raise ValueError("Se requiere destino")
        return report
    with target.repository() as repo:
        with (repo.transaction() if apply else repo.snapshot()):
            repo.ready()
            missing, existing, conflicts = compare(repo, records)
            report.update(existing=existing, pending=len(missing), destination_checked=True)
            report["conflicts"] += conflicts
            if apply and not (report["invalid"] or report["conflicts"]):
                repo.insert_many(missing)
                absent, verified, errors = compare(repo, records)
                if absent or errors or verified != len(records):
                    raise RepositoryError("Verificación fallida")
                report.update(inserted=len(missing), verified=verified, pending=0)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--dry-run", action="store_true")
    mode.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    target = None
    try:
        if os.getenv("OPTICSFLOW_DATABASE_URL") or os.getenv("OPTICSFLOW_PG_HOST"):
            target = Postgres()
        report = migrate(args.source, target, apply=args.apply)
        print(json.dumps(report))
        return int(bool(report["invalid"] or report["conflicts"]))
    except (sqlite3.Error, RepositoryError, DuplicateProductError, VariantConflictError,
            ValueError, OSError, KeyError):
        print(json.dumps({"error": "No se pudo validar o completar la migración."}))
        return 2
    finally:
        if target:
            target.close()


if __name__ == "__main__":
    raise SystemExit(main())
