from tempfile import TemporaryDirectory
from pathlib import Path
from unittest import TestCase
from src.opticsflow.infrastructure.database.api_catalog import initialize, connect
from src.opticsflow.application.catalog import guardar_ficha
from src.opticsflow.application.sales import create, confirm
from src.opticsflow.application.sale_edits import edit, revision
from src.opticsflow.domain.sales import SaleConflict


class EditTests(TestCase):
    def test_difference_price_and_stale_revision(self):
        with TemporaryDirectory() as directory:
            path=Path(directory)/"test.sqlite"
            initialize(path)
            with connect(path) as repo:
                guardar_ficha(repo,dict(codigo="00000001",categoria="A",marca="B",modelo="C",precio="10",copias=1,initial_quantity=10))
                body=dict(branch="A",doc_type="Ticket",document="1",currency="PEN",issued="2025-01-01",tax="0",items=[dict(code="00000001",quantity=3,price="10",cost="4")])
                sale=confirm(repo,create(repo,body)["id"])
                self.assertEqual(repo.movement("00000001")["balance"],7)
                for quantity, stock in ((2,8),(5,5)):
                    data=dict(body,items=[dict(body["items"][0],quantity=quantity)],revision=revision(sale),reason="Corrección")
                    sale=edit(repo,sale["id"],data)
                    self.assertEqual(repo.movement("00000001")["balance"],stock)
                    with self.assertRaises(SaleConflict):
                        edit(repo,sale["id"],data)
                previous=repo.movement("00000001")
                sale=edit(repo,sale["id"],dict(body,items=[dict(body["items"][0],quantity=5,price="12",cost="9")],revision=revision(sale),reason="Precio"))
                self.assertEqual(repo.movement("00000001"),previous)
                self.assertEqual(sale["items"][0]["cost"],400)
                self.assertEqual(len(repo.edits(sale["id"])),3)
                with self.assertRaises(SaleConflict):
                    edit(repo,sale["id"],dict(body,items=[dict(body["items"][0],quantity=99)],revision=revision(sale),reason="Exceso"))
                self.assertEqual(repo.movement("00000001"),previous)
