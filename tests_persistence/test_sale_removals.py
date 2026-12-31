from tempfile import TemporaryDirectory
from pathlib import Path
from unittest import TestCase
from src.opticsflow.infrastructure.database.api_catalog import initialize,connect
from src.opticsflow.presentation.api.routers.sales import SalesImport,store
from src.opticsflow.application.sale_removals import remove
from src.opticsflow.application.sale_edits import edit,revision
from src.opticsflow.application.sales import now,create,confirm,reverse
from src.opticsflow.application.catalog import guardar_ficha


class RemovalTests(TestCase):
    def test_individual_history_and_batch(self):
        with TemporaryDirectory() as d:
            path=Path(d)/"test.sqlite"
            initialize(path)
            with connect(path) as repo:
                result=store(SalesImport(rows=[dict(row=i,document=str(i),issued="2025-01-01",total="10") for i in range(1,101)]),repo)
                sale=repo.sale(repo.sales({},None)[0]["id"])
                edited=edit(repo,sale["id"],dict(revision=revision(sale),reason="Fecha",issued="2025-01-02",items=[],total="20",tax="",paid="",customer="Demo",method="Yape"))
                self.assertEqual(edited["total"],2000)
                remove(repo,sale["id"])
                remove(repo,sale["id"])
                self.assertEqual(len(repo.sales({},None)),99)
                self.assertEqual(len(repo.sales({"status":"DELETED"},None)),1)
                self.assertEqual(repo._query("SELECT * FROM movimientos"),[])
                with repo.transaction():
                    self.assertEqual(repo.reverse_history(result["batch_id"],now())["reversed"],99)
            initialize(path)
            with connect(path) as repo:
                self.assertEqual(len(repo.sales({"status":"DELETED"},None)),1)

    def test_partial_return_and_repeated_removal(self):
        with TemporaryDirectory() as d:
            path=Path(d)/"test.sqlite"
            initialize(path)
            with connect(path) as repo:
                code="00000001"
                guardar_ficha(repo,dict(codigo=code,categoria="A",marca="B",modelo="C",precio="10",copias=1,initial_quantity=10))
                body=dict(branch="A",document="1",doc_type="T",issued="2025-01-01",currency="PEN",tax="0",items=[dict(code=code,quantity=3,price="10")])
                sale=confirm(repo,create(repo,body)["id"])
                reverse(repo,sale["id"],dict(key="one",reason="Devolución",items=[dict(code=code,quantity=1,restock=True)]))
                remove(repo,sale["id"])
                self.assertEqual(repo.movement(code)["balance"],10)
                previous=repo.movement(code)
                remove(repo,sale["id"])
                self.assertEqual(repo.movement(code),previous)
