"""Contrato síncrono de importaciones sin servidor ni base compartida."""
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Barrier
from unittest import TestCase
from uuid import UUID

from src.opticsflow.application.analytics.reports import report
from src.opticsflow.application.catalog import guardar_ficha
from src.opticsflow.domain.sales import SaleConflict
from src.opticsflow.infrastructure.database.api_catalog import connect, initialize
from src.opticsflow.presentation.api.routers.analytics import Options
from src.opticsflow.presentation.api.routers.sales import (
    SalesImport, original_rows, reverse_import, store,
)


class HistoryContract(TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "sales.sqlite"
        initialize(self.path)

    def test_conflicting_grains_are_serialized(self):
        gate = Barrier(2)

        def submit(batch):
            with connect(self.path) as repo:
                gate.wait(timeout=5)
                try:
                    return store(batch, repo)["documents"]
                except SaleConflict:
                    return 0

        monthly = SalesImport(mode="MONTHLY", rows=[dict(row=2, period="2025-01", total="99")])
        daily = SalesImport(rows=[dict(row=2, issued="2025-01-02", total="99")])
        with ThreadPoolExecutor(max_workers=2) as executor:
            self.assertEqual(sorted(executor.map(submit, [daily, monthly])), [0, 1])
        with connect(self.path) as repo:
            self.assertEqual(len(repo.sales({}, None)), 1)

    def test_reconcile_partial_sale_without_stock_changes(self):
        with connect(self.path) as repo:
            code = "00000127"
            guardar_ficha(repo, dict(codigo=code, categoria="DEMO", marca="A", modelo="X",
                                     precio="20", initial_quantity=10, copias=1))
            movement = repo.movement(code)
            row = dict(row=2, issued="2025-01-02", code=code, document="0001",
                       series="V", total="32")
            batch = SalesImport(rows=[row])
            uid = UUID(store(batch, repo)["batch_id"])
            self.assertEqual(store(batch, repo)["duplicates"], 1)
            with self.assertRaises(SaleConflict):
                store(SalesImport(rows=[dict(row, doc_type="Ticket")]), repo)
            sale = repo.sales(dict(source="LINKED"), None)[0]
            self.assertEqual(sale["document"], "V-0001")
            self.assertEqual(repo.sale(sale["id"])["associations"][0]["product_id"],
                             repo.get(code)["product_id"])
            reverse_import(uid, repo)
            data = original_rows(uid, repo)
            data["rows"][0].update(price="16", quantity="2", tax="0", cost="5")
            store(SalesImport(**data), repo)
            options = Options(period="custom", since=date(2025,1,1), until=date(2025,1,31))
            stats = report(repo, "summary", options.options())["summary"]
            self.assertEqual((stats["net"], stats["margin"]), (3200, 2200))
            self.assertEqual(repo.movement(code), movement)
            self.assertFalse(repo.db.execute("PRAGMA foreign_key_check").fetchall())
