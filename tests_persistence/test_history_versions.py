from unittest import TestCase
from tempfile import TemporaryDirectory
from pathlib import Path
from src.opticsflow.infrastructure.database.api_catalog import initialize,connect
from src.opticsflow.presentation.api.routers.sales import SalesImport,store
from src.opticsflow.application.sale_removals import remove
from src.opticsflow.application.analytics.monthly import annual
from src.opticsflow.application.sales import now


class Versions(TestCase):
    def test_five_hundred_reimport(self):
        with TemporaryDirectory() as d:
            path=Path(d)/"test.sqlite"
            initialize(path)
            with connect(path) as repo:
                rows=[dict(row=i,document=str(i).zfill(8),issued="2025-01-01",total="10") for i in range(1,501)]
                store(SalesImport(rows=rows),repo)
                for s in repo.sales({},None):
                    remove(repo,s["id"])
                changed=[dict(r,total="20") for r in rows]
                result=store(SalesImport(rows=changed,on_conflict="reimport"),repo)
                self.assertEqual(len(repo.sales({},None)),500)
                self.assertEqual(annual(repo,2025)["summary"]["net"],1000000)
                self.assertEqual(len(repo._query("SELECT * FROM sale_removals")),500)
                self.assertEqual(repo._query("SELECT * FROM movimientos"),[])
                self.assertEqual(store(SalesImport(rows=changed),repo)["duplicates"],500)
                with repo.transaction():
                    self.assertEqual(repo.reverse_history(result["batch_id"],now())["reversed"],500)

    def test_annual_and_update(self):
        with TemporaryDirectory() as d:
            path=Path(d)/"test.sqlite"
            initialize(path)
            with connect(path) as repo:
                rows=[dict(row=i+1,document=str(i),issued=f"2025-{m:02d}-01",total="300")
                      for i,m in enumerate([1]*100+[2]*150+[3]*120)]
                store(SalesImport(rows=rows),repo)
                stats=annual(repo,2025)
                self.assertEqual((stats["summary"]["net"],stats["summary"]["documents"],stats["summary"]["ticket"],stats["best"]),(11100000,370,30000,2))
                self.assertIsNone(stats["months"][3]["net"])
                store(SalesImport(rows=[dict(rows[0],total="400")],on_conflict="update"),repo)
                self.assertEqual(annual(repo,2025)["summary"]["net"],11110000)
                self.assertEqual(len(repo.sales({},None)),370)
