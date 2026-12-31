"""Cada caso crea y elimina únicamente un esquema aleatorio en una base *_test."""

import os
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from pathlib import Path
from uuid import uuid4

import httpx
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, text
from sqlalchemy.schema import CreateSchema, DropSchema

from src.opticsflow.application.catalog import guardar_ficha
from src.opticsflow.application.ports import RepositoryError
from src.opticsflow.domain.exceptions import DuplicateProductError, VariantConflictError
from src.opticsflow.domain.identity import clave_variante
from src.opticsflow.domain.products import validar
from src.opticsflow.infrastructure.database.api_catalog import initialize, connect
from src.opticsflow.infrastructure.database.config import postgres_url
from src.opticsflow.infrastructure.database.session import Postgres
from src.opticsflow.presentation.api.main import create_app
from src.opticsflow.tools.migrate_catalog import migrate
from tests_rest import test_rest as contract
from tests_rest.test_inventory import InventoryCases
from tests_rest.test_sales import SalesCases
from tests_rest.test_purchases import PurchaseCases

P, Q = dict(contract.P, copias=1), dict(contract.Q, copias=1)


class Disposable:
    def setUp(self):
        url = postgres_url(os.environ["OPTICSFLOW_TEST_URL"])
        if not url.database.endswith("_test"):
            raise RuntimeError("Solo se admiten bases *_test")
        schema = "trial_" + uuid4().hex
        admin = create_engine(url, hide_parameters=True)
        self.addCleanup(admin.dispose)
        with admin.begin() as conn:
            conn.execute(CreateSchema(schema))

        def cleanup():
            with admin.begin() as conn:
                conn.execute(DropSchema(schema, cascade=True))

        self.addCleanup(cleanup)
        self.url = url.update_query_dict({"options": "-csearch_path=" + schema})
        self.pool = Postgres(self.url.render_as_string(hide_password=False))
        self.addCleanup(self.pool.close)
        self.migration(command.upgrade, "head")

    def migration(self, operation, *args):
        cfg = Config("alembic.ini")
        with self.pool.engine.begin() as conn:
            cfg.attributes["connection"] = conn
            operation(cfg, *args)


class Storage(Disposable, unittest.TestCase):
    def test_retired_upgrade(self):
        self.migration(command.downgrade,"0007")
        with self.pool.engine.begin() as conn:
            conn.execute(text("""INSERT INTO productos(codigo,categoria,marca,modelo,precio,active)
                VALUES ('00001271','DEMO','A','M',50,false),('00001272','DEMO','B','M',50,false)"""))
            conn.execute(text("INSERT INTO removal_receipts VALUES ('old','2025-01-01','{}')"))
            conn.execute(text("INSERT INTO removed_products VALUES ('00001271','old')"))
        self.migration(command.upgrade,"head")
        with self.pool.repository() as repo:
            self.assertIsNone(repo.get("00001271"))
            self.assertFalse(repo.get("00001272")["active"])
            self.assertEqual(repo.historical("00001271","2024-01-01")["marca"],"A")

    def test_alembic_roundtrip(self):
        self.migration(command.downgrade, "base")
        with self.assertRaises(RepositoryError), self.pool.repository() as repo:
            repo.ready()
        self.migration(command.upgrade, "head")
        self.migration(command.check)
        with self.pool.repository() as repo:
            repo.ready()

    def test_constraints_and_rollback(self):
        for bad in (dict(codigo="0000000X"), dict(precio="0"), dict(copias=501)):
            with self.subTest(case=bad), self.assertRaises(RepositoryError):
                with self.pool.repository() as repo, repo.transaction():
                    repo.insert_many([validar(P), validar(Q) | bad])
        with self.pool.repository() as repo:
            self.assertEqual(repo.list_all(), [])

    def test_real_unique_races(self):
        for same_code in (True, False):
            gate = Barrier(2, timeout=10)

            def write(n):
                code = "00000001" if same_code else f"{n + 2:08}"
                item = validar(P | {"codigo": code, "modelo": "A" if same_code else "B"})
                try:
                    with self.pool.repository() as repo, repo.transaction():
                        pid = repo.session.scalar(text("SELECT pg_backend_pid()"))
                        gate.wait()
                        repo.insert(item, clave_variante(item))
                    return pid, "ok"
                except (DuplicateProductError, VariantConflictError) as exc:
                    return pid, type(exc)

            with ThreadPoolExecutor(max_workers=2) as pool:
                results = list(pool.map(write, (0, 1)))
            self.assertNotEqual(results[0][0], results[1][0])
            self.assertCountEqual(
                [x[1] for x in results],
                ["ok", DuplicateProductError if same_code else VariantConflictError],
            )

    def test_concurrent_partial_updates(self):
        with self.pool.repository() as repo:
            guardar_ficha(repo, P)
        gate = Barrier(2, timeout=10)

        def patch(changes):
            with self.pool.repository() as repo:
                gate.wait()
                guardar_ficha(repo, changes, P["codigo"])

        with ThreadPoolExecutor(max_workers=2) as pool:
            list(pool.map(patch, [{"precio": "99.20"}, {"color": "VERDE"}]))
        with self.pool.repository() as repo:
            row = repo.get(P["codigo"])
            self.assertEqual((row["precio"], row["color"]), ("99.20", "VERDE"))

    def test_sqlite_migration(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "synthetic.sqlite"
            initialize(source)
            with connect(source) as repo:
                guardar_ficha(repo, P)
                with repo.transaction():
                    repo.set_active(P["codigo"], False)
            before = source.read_bytes()
            self.assertEqual(migrate(source, self.pool)["pending"], 1)
            self.assertEqual(migrate(source, self.pool, apply=True)["verified"], 1)
            report = migrate(source, self.pool, apply=True)
            self.assertEqual((report["existing"], report["inserted"]), (1, 0))
            self.assertEqual(before, source.read_bytes())
            with self.pool.repository() as repo:
                result = repo.get("00000007")
                self.assertFalse(result["active"])
                self.assertEqual(result["precio"], "12.50")
            with connect(source) as repo, repo.transaction():
                repo.set_active(P["codigo"], True)
                repo.insert_many([validar(Q)])
            self.assertEqual(migrate(source, self.pool, apply=True)["conflicts"], 1)
            with self.pool.repository() as repo:
                self.assertIsNone(repo.get(Q["codigo"]))


class PostgresRest(
    SalesCases, PurchaseCases, InventoryCases, Disposable, unittest.IsolatedAsyncioTestCase
):
    # El mismo contrato HTTP que SQLite, incluyendo los archivos de referencia.
    request = contract.Rest.request
    test_crud = contract.Rest.test_crud_and_reserved_keys
    test_search = contract.Rest.test_filters_sort_and_pages
    test_patch = contract.Rest.test_schema_and_patch
    test_import = contract.Rest.test_import_rechecks_and_rolls_back
    test_inactive = contract.Rest.test_import_cannot_trust_previous_status
    test_excel_labels = contract.Rest.test_reference_files
    test_label_errors = contract.Rest.test_label_errors
    test_race = contract.Rest.test_concurrent_variant
    test_bad_files = contract.Rest.test_xls_and_bad_files

    async def asyncSetUp(self):
        self.app = create_app(
            backend="postgresql",
            token="demo",
            database_url=self.url.render_as_string(hide_password=False),
        )
        await self.enterAsyncContext(self.app.router.lifespan_context(self.app))
        self.client = await self.enterAsyncContext(
            httpx.AsyncClient(
                transport=httpx.ASGITransport(app=self.app),
                base_url="http://127.0.0.1",
                headers={"X-FML": "demo"},
            )
        )

    async def test_readiness(self):
        for path in ("/health/ready", "/docs", "/redoc", "/openapi.json"):
            await self.request("GET", path)
        self.migration(command.downgrade, "base")
        await self.request("GET", "/health/ready", 503)
        await self.request("GET", "/health/live")


class TransferCheck(Disposable, unittest.TestCase):
    def test_transfer(self):
        from src.opticsflow.tools.transfer import transfer
        from src.opticsflow.application.inventory import record
        from src.opticsflow.domain.inventory import Kind

        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder) / "test.sqlite"
            initialize(source)
            with connect(source) as repo:
                guardar_ficha(repo, P)
                record(repo, P["codigo"], Kind.INITIAL_STOCK, 100, "Demo", str(uuid4()))
            for apply in (False, True):
                self.assertEqual(transfer(source, self.pool.engine, apply)["movimientos"], 1)
            with self.assertRaises(ValueError):
                transfer(source, self.pool.engine, True)


class TransferFlow(Disposable, unittest.IsolatedAsyncioTestCase):
    asyncSetUp = contract.Rest.asyncSetUp
    request = contract.Rest.request
    fixture = PurchaseCases.fixture
    order = PurchaseCases.order
    stock = PurchaseCases.stock

    async def test_transfer_commercial_history(self):
        from src.opticsflow.tools.transfer import transfer

        await PurchaseCases.test_integrated_flow(self)
        report = transfer(self.path, self.pool.engine, apply=True)
        self.assertEqual(report["movimientos"], 6)
        for name in (
            "stock_batches",
            "stock_lines",
            "suppliers",
            "purchases",
            "purchase_items",
            "purchase_allocations",
            "sales",
            "sale_items",
            "sale_notes",
            "sale_returns",
            "sale_return_items",
            "return_reasons",
        ):
            self.assertGreater(report[name], 0, name)
        with self.pool.repository() as repo:
            self.assertEqual(repo.movement(P["codigo"])["balance"], 117)
