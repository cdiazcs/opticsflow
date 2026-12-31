import asyncio
import unittest
from datetime import timedelta
from io import BytesIO
from uuid import uuid4

from openpyxl import load_workbook

from src.opticsflow.application.analytics.metrics import period, ranking
from src.opticsflow.application.analytics.replenishment import recommend
from src.opticsflow.domain.sales import today
from src.opticsflow.infrastructure.excel.reports import safe
from tests_rest import test_rest as contract

ROOT = "/api/v1/"
SALES = ROOT + "sales"
BI = ROOT + "analytics/"
CODE = contract.P["codigo"]
SECOND = contract.Q["codigo"]
ROW = dict(code=CODE, quantity=3, price="10.01", cost="6.00")
SALE = dict(
    branch="Centro",
    doc_type="Ticket",
    document="D-0001",
    issued=today().isoformat(),
    items=[ROW],
    tax="0",
    paid="10.00",
)


class SalesCases:
    async def seed(self, n=10):
        await self.request("POST", contract.BASE, 201, json=contract.P)
        await self.request(
            "POST",
            ROOT + "inventory/movements",
            json=dict(code=CODE, quantity=n, kind="INITIAL_STOCK", reason="demo", key=str(uuid4())),
        )

    async def draft(self, data=SALE):
        return SALES + "/" + (await self.request("POST", SALES, 201, json=data)).json()["id"]

    async def stock(self):
        return (await self.request("GET", ROOT + "inventory/" + CODE)).json()["balance"]

    async def test_sale_to_return_and_history(self):
        await self.seed()
        path = await self.draft()
        self.assertEqual(await self.stock(), 10)
        for _ in range(2):
            await self.request("POST", path + "/confirm")
            self.assertEqual(await self.stock(), 7)
        body = dict(
            reason="Cambio", key=str(uuid4()), items=[dict(code=CODE, quantity=1, restock=True)]
        )
        for _ in range(2):
            await self.request("POST", path + "/returns", json=body)
        self.assertEqual(await self.stock(), 8)
        metrics = (await self.request("GET", BI + "summary")).json()["summary"]
        self.assertEqual(
            [metrics[k] for k in ("units", "net", "paid", "margin", "due")],
            [2, 2002, 1000, 802, 2003],
        )
        await self.request("POST", contract.LABELS + "pdf", json={"copies": {CODE: 3}})
        self.assertEqual(await self.stock(), 8)
        prior = dict(
            row=2,
            issued=(today() - timedelta(days=2)).isoformat(),
            document="X-1",
            branch="Centro",
            doc_type="Ticket",
            code=CODE,
            quantity="2",
            price="20",
            currency="PEN",
            tax="0",
        )
        for name, state in [("validate", "VALID"), ("confirm", "VALID"), ("confirm", "DUPLICATE")]:
            response = await self.request(
                "POST", SALES + "/import/" + name, json=dict(rows=[prior])
            )
            self.assertEqual(response.json()["summary"], {state: 1})
        self.assertEqual(await self.stock(), 8)
        self.assertEqual(len((await self.request("GET", SALES + "/import/history")).json()), 1)
        for route in [
            "summary",
            "sales-trend?grain=bimester",
            "top-brands",
            "top-products",
            "profitability",
            "categories",
            "abc",
            "inventory-aging",
            "data-quality",
        ]:
            await self.request("GET", BI + route)
        self.assertIsNone((await self.request("GET", BI + "summary")).json()["summary"]["margin"])
        self.assertIsNone(
            (await self.request("GET", ROOT + "replenishment/" + CODE)).json()["items"][0][
                "suggested"
            ]
        )

    async def test_last_unit_race(self):
        await self.seed(1)
        paths = [
            await self.draft(dict(SALE, document=f"UNIT-{i}", items=[dict(ROW, quantity=1)]))
            for i in (1, 2)
        ]
        replies = await asyncio.gather(*(self.client.post(p + "/confirm") for p in paths))
        self.assertEqual(sorted(r.status_code for r in replies), [200, 409])
        self.assertEqual(await self.stock(), 0)

    async def test_concurrent_sales_and_rollback(self):
        await self.seed(4)
        a, b = await self.draft(), await self.draft(dict(SALE, document="D-2"))
        responses = await asyncio.gather(*(self.client.post(path + "/confirm") for path in (a, b)))
        self.assertEqual(sorted(r.status_code for r in responses), [200, 409])
        self.assertEqual(await self.stock(), 1)
        winner = (a, b)[responses[0].status_code != 200]
        for _ in range(2):
            await self.request("POST", winner + "/cancel", json=dict(reason="Error"))
        self.assertEqual(await self.stock(), 4)
        await self.request("POST", contract.BASE, 201, json=contract.Q)
        path = await self.draft(dict(SALE, document="D-3", items=[ROW, dict(ROW, code=SECOND)]))
        await self.request("POST", path + "/confirm", 409)
        self.assertEqual(await self.stock(), 4)
        self.assertEqual((await self.request("GET", path)).json()["status"], "DRAFT")

    async def test_irreparable_and_over_return(self):
        await self.seed()
        path = await self.draft(dict(SALE, items=[dict(ROW, discount="0.01")]))
        await asyncio.gather(*(self.request("POST", path + "/confirm") for _ in range(2)))
        for n, status in [(2, 200), (2, 409), (1, 200)]:
            await self.request(
                "POST",
                path + "/returns",
                status,
                json=dict(
                    reason="Cambio",
                    key=str(uuid4()),
                    items=[dict(code=CODE, quantity=n, restock=False)],
                ),
            )
        await self.request("POST", path + "/cancel", 409, json=dict(reason="Error"))
        self.assertEqual(await self.stock(), 7)
        detail = (await self.request("GET", path)).json()
        self.assertEqual((detail["refunded"], detail["status"]), (3002, "RETURNED"))

    async def test_csv_and_document_only(self):
        csv = "Título\nFecha;Sucursal;Tipo;Documento;Moneda;Total;Cliente\n2025-02-01;A;Ticket;R1;PEN;70,12;privado"
        file = await self.request(
            "POST",
            SALES + "/import/preview",
            files={"file": ("demo.csv", csv.encode())},
            data={"sheet": "CSV"},
        )
        self.assertNotIn("privado", file.text)
        payload = dict(rows=file.json()["rows"], layout="DOCUMENT")
        await self.request("POST", SALES + "/import/confirm", json=payload)
        result = (
            await self.request(
                "GET",
                BI + "sales-trend?grain=bimester&period=custom&since=2025-01-01&until=2025-02-28",
            )
        ).json()
        self.assertEqual(result["items"][0]["period"], "2025-B1")
        self.assertEqual(result["summary"]["net"], 7012)
        self.assertIsNone(result["summary"]["units"])
        rotation = dict(mode="ROTATION", rows=[dict(row=1, code="00000001", quantity="16")])
        for _ in range(2):
            await self.request("POST", SALES + "/import/confirm", json=rotation)
        self.assertEqual(len((await self.request("GET", SALES)).json()), 1)
        self.assertEqual(len((await self.request("GET", SALES + "/import/history")).json()), 2)

    async def test_operational_import_and_export(self):
        await self.seed()
        row = dict(
            row=2,
            issued=today().isoformat(),
            document="R1",
            branch="Centro",
            external_ref="REF-7",
            doc_type="Ticket",
            code=CODE,
            quantity="1",
            price="12",
            currency="PEN",
            tax="0",
        )
        data = dict(mode="OPERATIONAL", rows=[row])
        await self.request("POST", SALES + "/import/confirm", 422, json=data)
        for mode in ("OPERATIONAL", "HISTORICAL"):
            await self.request(
                "POST", SALES + "/import/confirm", json=dict(data, mode=mode, authorize_stock=True)
            )
        self.assertEqual(await self.stock(), 9)
        await self.request(
            "POST", SALES + "/import/confirm", 409, json=dict(rows=[dict(row, document="R2")])
        )
        for fmt in ("csv", "xlsx"):
            res = await self.request(
                "POST", BI + "export", json=dict(report="top-products", format=fmt)
            )
            if fmt == "xlsx":
                wb = load_workbook(BytesIO(res.content))
                self.assertIn(CODE, [r[0] for r in wb.active.values])
                wb.close()
            else:
                self.assertIn(CODE, res.text)


class SQLiteSales(SalesCases, unittest.IsolatedAsyncioTestCase):
    asyncSetUp = contract.Rest.asyncSetUp
    request = contract.Rest.request


class Metrics(unittest.TestCase):
    def test_abc_ties(self):
        rows = [
            dict(label=k, units=n, revenue=n, missing=0, costs=0)
            for k, n in zip("abcd", [79, 10, 10, 1])
        ]
        self.assertEqual(
            [r["abc"] for r in ranking(rows, "units", 80, 95, True)], ["A", "A", "A", "C"]
        )

    def test_demand_guardrails(self):
        q = dict(window=30, lead=5, review=7, safety=2, pending=1, pack=2, verified=True)
        r = dict(stock=2, units=15, stockout=False, new=False, selling_days=4, unit_cost=100)
        self.assertEqual(recommend(r, q)["suggested"], 6)
        self.assertEqual(recommend(r, q)["coverage"], 4)
        for change in [dict(stockout=True), dict(new=True), dict(selling_days=1), dict(units=0)]:
            self.assertIsNone(recommend(dict(r, **change), q)["suggested"])
        self.assertIsNone(recommend(dict(r, units=0), q)["coverage"])
        self.assertIsNone(recommend(dict(r, stockout=True), q)["daily"])
        self.assertIsNone(recommend(dict(r, new=True), q)["coverage"])

    def test_period_and_escaping(self):
        self.assertEqual((period("30")[1] - period("30")[0]).days, 29)
        for raw in ("=SUM(A1)", " +CMD", "@demo", "-12"):
            self.assertTrue(safe(raw).startswith("'"))

    def test_sales_workbook_strategies(self):
        from src.opticsflow.infrastructure.excel.sales_reader import preview

        workbook = contract.xlsx(("Reporte",), ("SKU", "Vendidos", "Fecha"), (7, 2, "01/02/2026"))
        for raw, name, sheet in [(contract.xls(), "a.xls", "Demo"), (workbook, "b.xlsx", "Sheet")]:
            self.assertEqual(preview(raw, name, "", 0, {})["sheets"], [sheet])
            data = preview(raw, name, sheet, 0, {})
            self.assertEqual(data["rows"][0]["code"], "00000007")
        self.assertEqual(data["header"], 2)
        self.assertEqual(data["rows"][0]["issued"], "2026-02-01")
        self.assertEqual(data["rows"][0]["quantity"], "2")

class AssortmentTest(unittest.TestCase):
    def test_group_by_model_requires_continuous_availability(self):
        from src.opticsflow.application.analytics.replenishment import grouped

        item = dict(model="DEMO", stock=1, stockout=False, new=False,
                    selling_days=2, units=3, u30=3, u60=4, u90=6)
        plan = dict(window=30, lead=5, review=10, safety=1, pending=0, pack=1, verified=True)
        group = grouped([item, item], "model")[0]
        self.assertEqual((group["stock"], group["units"]), (2, 6))
        result = recommend(group, plan)
        self.assertEqual((result["target"], result["suggested"]), (4, 2))
        self.assertIsNone(result["investment"])
        censored = grouped([item, dict(item, stockout=True)], "model")[0]
        self.assertIsNone(recommend(censored, plan)["suggested"])

    def test_no_demand_requires_verified_window(self):
        row = dict(stock=3, units=0, stockout=False, new=False, selling_days=0, unit_cost=None)
        plan = dict(window=30, lead=5, review=10, safety=1, pending=0, pack=1, verified=False)
        self.assertEqual(recommend(row, plan)["priority"], "Revisar")
        self.assertEqual(recommend(row, dict(plan,verified=True))["priority"], "Lenta")
