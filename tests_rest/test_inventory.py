import asyncio
from decimal import Decimal
import unittest
from uuid import uuid4

from tests_rest import test_rest as contract

ROOT = "/api/v1/inventory"
MOV = ROOT + "/movements"
CODE = contract.P["codigo"]


class InventoryCases:
    async def test_economics_lifecycle(self):
        path = contract.BASE + "/" + CODE
        product = dict(contract.P, precio="250", unit_cost="100", initial_quantity=10, copias=5)
        r = (await self.request("POST", contract.BASE, 201, json=product)).json()
        self.assertEqual(
            [
                r[k]
                for k in ("stock", "cost", "investment", "potential", "profit", "margin", "state")
            ],
            [10, 10000, "1000.00", "2500.00", "150.00", "60.00", "ACTIVE"],
        )
        pdf = await self.request("POST", contract.LABELS + "pdf", json={"copies": {CODE: 5}})
        self.assertEqual(pdf.content.count(b"/MediaBox"), 5)
        self.assertEqual((Decimal(r["potential"])-Decimal(r["investment"])),1500)
        proposal="/api/v1/replenishment/"+CODE
        row=(await self.request("GET",proposal)).json()["items"][0]
        self.assertEqual((row["estimated_value"],row["potential"]),(100000,250000))
        export="/api/v1/analytics/export"
        options=dict(report="inventory",format="csv")
        self.assertIn(CODE,(await self.request("POST",export,json=options)).text)
        self.assertEqual((await self.request("GET", ROOT + "/" + CODE)).json()["balance"], 10)
        self.assertEqual((await self.request("GET", MOV)).json()[0]["kind"], "INITIAL_STOCK")
        self.assertEqual(
            (await self.request("GET", "/api/v1/dashboard/summary")).json()["stock"], 10
        )
        await self.request(
            "POST", contract.BASE + "/removals/confirm", json=await self.proposal(CODE)
        )
        self.assertEqual((await self.request("GET", ROOT)).json(), [])
        self.assertEqual((await self.request("GET",proposal)).json()["items"],[])
        self.assertNotIn(CODE,(await self.request("POST",export,json=options)).text)
        await self.request("GET", ROOT + "/" + CODE, 404)
        self.assertEqual(
            (await self.request("GET", contract.BASE + "?status=all")).json()["items"], []
        )
        await self.request("POST", contract.LABELS + "preview?code=" + CODE, 404)
        self.assertEqual(len((await self.request("GET", MOV)).json()), 2)
        await self.request("GET",path,404)
        await self.request("POST",path+"/restore",404)

    async def test_reused_sale_identity(self):
        from tests_rest.test_sales import ROW, SALE, SALES
        code="00001271"
        path=contract.BASE+"/"+code
        a=dict(contract.P,codigo=code,marca="RAYBAN",modelo="RB6513",initial_quantity=10)
        first=(await self.request("POST",contract.BASE,201,json=a)).json()
        sale=SALES+"/"+(await self.request("POST",SALES,201,json=dict(SALE,items=[dict(ROW,code=code)]))).json()["id"]
        await self.request("POST",sale+"/confirm")
        self.assertEqual((await self.request("GET",path)).json()["stock"],7)
        await self.request("POST",contract.BASE+"/removals/confirm",json=await self.proposal(code))
        b=dict(a,marca="GUESS",modelo="GU50316",initial_quantity=5)
        second=(await self.request("POST",contract.BASE,201,json=b)).json()
        self.assertNotEqual(first["product_id"],second["product_id"])
        self.assertEqual((await self.request("GET",path)).json()["marca"],"GUESS")
        historical=dict(row=2,issued=SALE["issued"],document="AMB-1",branch="Centro",
                        doc_type="Ticket",code=code,quantity="2",price="20",currency="PEN",tax="0")
        check=await self.request("POST",SALES+"/import/validate",json=dict(rows=[historical]))
        self.assertEqual(check.json()["summary"],{"CONFLICT":1})
        old=(await self.request("GET",MOV+"?product_id="+first["product_id"])).json()
        self.assertEqual([m["balance"] for m in old],[0,7,10])
        report=(await self.request("GET","/api/v1/analytics/top-brands")).json()
        self.assertEqual(report["items"][0]["label"],"RAYBAN")
        line=(await self.request("GET",sale)).json()["items"][0]
        self.assertEqual((line["brand"],line["product_id"]),("RAYBAN",first["product_id"]))
        body=dict(key=str(uuid4()),reason="Cambio",items=[dict(code=code,quantity=1,restock=True)])
        await self.request("POST",sale+"/returns",409,json=body)
        body["items"][0]["restock"]=False
        await self.request("POST",sale+"/returns",json=body)
        self.assertEqual((await self.request("GET",path)).json()["stock"],5)
        self.assertEqual([m["balance"] for m in (await self.request("GET",MOV+"?code="+code)).json()],[5])
        await self.request("POST",contract.BASE+"/removals/confirm",json=await self.proposal(code))
        del b["initial_quantity"]
        await self.request("POST",contract.EXCEL+"confirm",json=contract.batch(b))
        self.assertEqual((await self.request("GET",path)).json()["stock"],0)

    async def test_concurrent_reuse_and_archive(self):
        await self.start()
        await self.request("DELETE",contract.BASE+"/"+CODE,204)
        await self.request("POST",contract.BASE,409,json=contract.P)
        await self.request("POST",contract.BASE+"/removals/confirm",json=await self.proposal(CODE))
        responses=await asyncio.gather(*(self.client.post(contract.BASE,json=contract.P) for _ in range(2)))
        self.assertEqual(sorted(r.status_code for r in responses),[201,409])

    async def test_edit_count_and_cost(self):
        await self.request("POST", contract.BASE, 201, json=dict(contract.P, initial_quantity=5))
        path = contract.BASE + "/" + CODE
        self.assertIsNone((await self.request("GET", path)).json()["investment"])
        changes = dict(physical_quantity=8, expected_stock=5, unit_cost="0.00")
        await self.request("PATCH", path, 422, json=changes)
        changes["reason"] = "Conteo local"
        result = (await self.request("PATCH", path, json=changes)).json()
        self.assertEqual((result["stock"], result["investment"]), (8, "0.00"))
        await self.request("PATCH", path, 409, json=dict(changes, unit_cost="10"))
        self.assertEqual((await self.request("GET", path)).json()["cost"], 0)
        last = (await self.request("GET", MOV)).json()[0]
        self.assertEqual(
            (last["kind"], last["quantity"], last["reason"]), ("ADJUSTMENT_IN", 3, "Conteo local")
        )
        self.assertIsNone(
            (await self.request("PATCH", path, json=dict(unit_cost=None))).json()["margin"]
        )

    async def test_registration_rollback(self):
        from unittest.mock import patch

        from src.opticsflow.application.catalog import guardar_ficha

        with self.app.state.repository() as repo:
            with (
                patch.object(repo, "append_movement", side_effect=RuntimeError("prueba")),
                self.assertRaisesRegex(RuntimeError, "prueba"),
            ):
                guardar_ficha(
                    repo, dict(contract.P, copias=1, unit_cost="100", initial_quantity=10)
                )
        await self.request("GET", contract.BASE + "/" + CODE, 404)
        await self.start()
        self.assertIsNone((await self.request("GET", contract.BASE + "/" + CODE)).json()["cost"])

    async def test_rl_stock_and_cost(self):
        base = ROOT + "/import/"
        headers = (
            "CODIGO",
            "DESCRIPCION",
            "STOCK",
            "PVENTA",
            "MARCA",
            "MODELO",
            "PRESENTACION",
            "UPCOMPRA",
            "TOTAL COSTO",
        )
        book = contract.xlsx(
            *[("Reporte",)] * 9,
            headers,
            (1274, "MONTURA MUJER", 2, 850, "RAYBAN", "RB8908", "UND", 433, 866),
        )
        preview = (
            await self.request(
                "POST",
                base + "preview",
                files={"file": ("RlProductos.xlsx", book)},
                data={"sheet": "Sheet"},
            )
        ).json()
        self.assertEqual(preview["header"], 10)
        row = preview["rows"][0]
        self.assertEqual(
            [row[k] for k in ("code", "quantity", "cost", "precio", "total_cost", "presentation")],
            ["00001274", "2", "433", "850", "866", "UND"],
        )
        data = dict(rows=[row], branch="La Molina", mode="both", cutoff="2025-01-01")
        warning = await self.request(
            "POST", base + "validate", json=dict(data, rows=[dict(row, total_cost="864")])
        )
        self.assertEqual(len(warning.json()["warnings"]), 1)
        for repeated in (False, True):
            r = (await self.request("POST", base + "confirm", json=data)).json()
            self.assertEqual(r["repeated"], repeated)
            self.assertEqual((r["summary"]["profit"], r["summary"]["cost"]), (83400, 86600))
        item = (await self.request("GET", contract.BASE + "/00001274")).json()
        self.assertEqual((item["stock"], item["copias"], item["cost"]), (2, 1, 43300))
        self.assertEqual(len((await self.request("GET", MOV)).json()), 1)

    async def test_inventory_filter_before_pagination(self):
        for i in range(28):
            await self.request(
                "POST",
                contract.BASE,
                201,
                json=dict(
                    contract.P, codigo=f"{i:08}", modelo=str(i), initial_quantity=int(i == 0)
                ),
            )
        await self.request(
            "POST", contract.BASE + "/removals/confirm", json=await self.proposal("00000000")
        )
        await self.request("DELETE", contract.BASE + "/00000001", 204)
        rows = (await self.request("GET", ROOT)).json()
        self.assertEqual((len(rows), rows[0]["codigo"]), (25, "00000002"))
        self.assertEqual(
            [r["codigo"] for r in (await self.request("GET", ROOT + "?page=2")).json()],
            ["00000027"],
        )
        self.assertEqual(
            (await self.request("GET", contract.BASE + "?status=inactive")).json()["items"][0][
                "state"
            ],
            "ARCHIVED",
        )

    async def test_batch_and_counts(self):
        root = ROOT + "/import/"
        row = dict(
            code=CODE,
            categoria="DEMO",
            marca="X",
            modelo="M",
            precio="50",
            quantity="100",
            cost="10",
        )
        data = dict(rows=[row], branch="La Molina", mode="both", cutoff="2025-01-01")
        book = contract.xlsx(("CODIGO", "STOCK"), (7, 100))
        preview = await self.request(
            "POST", root + "preview", files={"file": ("demo.xlsx", book)}, data={"sheet": "Sheet"}
        )
        self.assertEqual(preview.json()["rows"], [dict(code=CODE, quantity="100")])
        await self.request(
            "POST",
            root + "preview",
            422,
            files={"file": ("bad.xlsx", b"invalid")},
            data={"sheet": "Sheet"},
        )
        await self.request("POST", root + "confirm", 409, json=dict(data, rows=[row, row]))
        await self.request("GET", contract.BASE + "/" + CODE, 404)
        result = (await self.request("POST", root + "confirm", json=data)).json()
        self.assertEqual(result["summary"]["cost"], 100000)
        self.assertTrue(
            (await self.request("POST", root + "confirm", json=data)).json()["repeated"]
        )
        await self.request("POST", root + "confirm", 409, json=dict(data, cutoff="2025-01-02"))
        await self.request("POST", root + result["id"] + "/reverse", json={"reason": "Corrección"})
        await self.request("GET",contract.BASE+"/"+CODE,404)
        await self.request("POST",contract.BASE,201,json=dict(contract.P,initial_quantity=1))
        body = dict(code=CODE, quantity=8, key=str(uuid4()), reason="Conteo")
        for _ in range(2):
            await self.request("POST", ROOT + "/counts", json=body)
        self.assertEqual((await self.request("GET", ROOT + "/" + CODE)).json()["balance"], 8)
        self.assertEqual(len((await self.request("GET", MOV)).json()), 4)

    async def test_purge_and_atomic_archive(self):
        data = await self.start()
        await self.request("POST", contract.BASE, 201, json=contract.Q)
        url = contract.BASE + "/manage"
        other = contract.Q["codigo"]
        await self.request("POST", MOV, json=data)
        await self.request("POST", url, 409, json=dict(action="archive", codes=[other, CODE]))
        await self.request("POST", url, 409, json=dict(action="purge", codes=[CODE]))
        self.assertTrue((await self.request("GET", contract.BASE + "/" + other)).json()["active"])
        await self.request("POST", url, json=dict(action="purge", codes=[other]))
        await self.request("GET", contract.BASE + "/" + other, 404)

    async def proposal(self, *codes):
        items = (
            await self.request("POST", contract.BASE + "/removals/preview", json=dict(codes=codes))
        ).json()
        return dict(
            key=str(uuid4()),
            items=items,
            confirmed=True,
            write_off=True,
            reason="Error de carga",
            phrase="ELIMINAR",
        )

    async def test_remove_unreferenced_cancel_retry(self):
        await self.start()
        body = await self.proposal(CODE)
        self.assertTrue(body["items"][0]["permanent"])
        url = contract.BASE + "/removals/confirm"
        await self.request("POST", url, 409, json=dict(body, confirmed=False))
        await self.request("GET", contract.BASE + "/" + CODE)
        await self.request("POST", url, json=body)
        await self.request("GET", contract.BASE + "/" + CODE, 404)
        await self.start()
        self.assertTrue((await self.request("POST", url, json=body)).json()["repeated"])
        await self.request("GET", contract.BASE + "/" + CODE)

    async def test_bulk_writeoff_stale_restore(self):
        data = await self.start()
        await self.request("POST", contract.BASE, 201, json=contract.Q)
        other = contract.Q["codigo"]
        url = contract.BASE + "/removals/confirm"
        old = await self.proposal(other, CODE)
        await self.request("POST", MOV, json=data)
        await self.request("POST", url, 409, json=old)
        body = await self.proposal(other, CODE)
        for change in (dict(reason=" "), dict(write_off=False), dict(phrase="")):
            await self.request("POST", url, 409, json=dict(body, **change))
        self.assertEqual(len((await self.request("GET", MOV)).json()), 1)
        await self.request("POST", url, json=body)
        await self.request("GET", contract.BASE + "/" + other, 404)
        await self.request("GET",contract.BASE+"/"+CODE,404)
        await self.request("POST",contract.BASE+"/"+CODE+"/restore",404)
        await self.start()
        await self.request("POST",url,json=body)
        moves = (await self.request("GET", MOV)).json()
        self.assertEqual(len(moves), 2)
        self.assertIn("ADJUSTMENT_OUT", [m["kind"] for m in moves])
        self.assertTrue((await self.request("GET", contract.BASE + "/" + CODE)).json()["active"])

    async def test_writeoff_rollback(self):
        from unittest.mock import patch

        from src.opticsflow.application.removals import remove

        await self.request("POST", MOV, json=await self.start())
        body = await self.proposal(CODE)
        with self.app.state.repository() as repo:
            with (
                patch.object(repo,"retire",side_effect=RuntimeError("fallo simulado")),
                self.assertRaisesRegex(RuntimeError, "fallo simulado"),
            ):
                remove(repo, **body)
        self.assertEqual((await self.proposal(CODE))["items"], body["items"])
        await self.request("POST", contract.BASE + "/removals/confirm", json=body)

    async def test_excel_reversal_only_new_products(self):
        await self.start()
        for _ in range(2):
            await self.request(
                "POST", contract.EXCEL + "confirm", json=contract.batch(contract.P, contract.Q)
            )
        root = ROOT + "/import/"
        batches = (await self.request("GET", root + "history")).json()
        self.assertEqual(len(batches), 1)
        path = root + batches[0]["id"]
        rows = (await self.request("GET", path + "/review")).json()
        self.assertEqual([r["code"] for r in rows], [contract.Q["codigo"]])
        for _ in range(2):
            await self.request("POST", path + "/reverse", json=dict(reason="Archivo incorrecto"))
        self.assertTrue((await self.request("GET", contract.BASE + "/" + CODE)).json()["active"])
        await self.request("GET",contract.BASE+"/"+contract.Q["codigo"],404)
        self.assertEqual((await self.request("GET", MOV)).json(), [])

    async def test_batch_review_blocks_later_movement(self):
        root = ROOT + "/import/"
        row = dict(code=CODE, categoria="DEMO", marca="X", modelo="M", precio="50", quantity="4")
        data = dict(rows=[row], branch="La Molina", mode="both", cutoff="2025-01-01")
        uid = (await self.request("POST", root + "confirm", json=data)).json()["id"]
        await self.request(
            "POST",
            ROOT + "/counts",
            json=dict(code=CODE, quantity=3, key=str(uuid4()), reason="Conteo"),
        )
        review = (await self.request("GET", root + uid + "/review")).json()
        self.assertEqual(review[0]["issue"], "Movimientos posteriores")
        await self.request("POST", root + uid + "/reverse", 409, json=dict(reason="Error"))
        self.assertEqual((await self.request("GET", ROOT + "/" + CODE)).json()["balance"], 3)

    async def start(self):
        await self.request("POST", contract.BASE, 201, json=contract.P)
        return dict(code=CODE, quantity=1, reason="Conteo", kind="INITIAL_STOCK", key=str(uuid4()))

    async def test_stock_retry_and_conflict(self):
        data = await self.start()
        first = await self.request("POST", MOV, json=data)
        retry = await self.request("POST", MOV, json=data)
        self.assertEqual(first.json(), retry.json())
        await self.request("POST", MOV, 409, json=dict(data, quantity=2))
        await self.request("POST", MOV, 409, json=dict(data, key=str(uuid4())))
        await self.request("POST", MOV, 422, json=dict(data, key=str(uuid4()), kind="SALE"))
        self.assertEqual(len((await self.request("GET", MOV)).json()), 1)

    async def test_concurrent_retries_and_returns(self):
        data = await self.start()
        first, second = await asyncio.gather(
            *(self.request("POST", MOV, json=data) for _ in range(2))
        )
        self.assertEqual(first.json(), second.json())
        for kind, expected in (("RETURN_IN", 2), ("RETURN_OUT", 1), ("ADJUSTMENT_IN", 2)):
            result = await self.request("POST", MOV, json=dict(data, kind=kind, key=str(uuid4())))
            self.assertEqual(result.json()["balance"], expected)
        await self.request("DELETE", contract.BASE + "/" + CODE, 409)
        self.assertEqual((await self.request("GET", ROOT + "/" + CODE)).json()["balance"], 2)
        await self.request(
            "POST", MOV, json=dict(data, kind="ADJUSTMENT_OUT", quantity=2, key=str(uuid4()))
        )
        await self.request("DELETE", contract.BASE + "/" + CODE, 204)
        await self.request(
            "POST", contract.BASE + "/manage", 409, json=dict(codes=[CODE], action="purge")
        )
        await self.request("POST", MOV, 409, json=dict(data, kind="RETURN_IN", key=str(uuid4())))
        self.assertEqual(len((await self.request("GET", MOV + "?code=" + CODE)).json()), 5)
        self.assertEqual(
            (await self.request("GET", "/api/v1/dashboard/summary")).json()["stock"], 0
        )
        await self.request("POST", contract.BASE + "/" + CODE + "/restore")
        self.assertEqual((await self.request("GET", ROOT + "/" + CODE)).json()["balance"], 0)

    async def test_concurrent_withdrawals(self):
        data = await self.start()
        await self.request("POST", MOV, json=data)
        results = await asyncio.gather(
            *(
                self.client.post(MOV, json=dict(data, kind="ADJUSTMENT_OUT", key=str(uuid4())))
                for _ in range(2)
            )
        )
        self.assertEqual(sorted(r.status_code for r in results), [200, 409])
        self.assertEqual((await self.request("GET", ROOT + "/" + CODE)).json()["balance"], 0)
        self.assertEqual(len((await self.request("GET", MOV)).json()), 2)

    async def test_dashboard_and_independent_copies(self):
        data = await self.start()
        await self.request("POST", MOV, json=data)
        await self.request("POST", contract.LABELS + "pdf", json={"copies": {CODE: 3}})
        for _ in range(2):
            await self.request("POST", contract.EXCEL + "confirm", json=contract.batch(contract.P))
        await self.request("POST", contract.BASE, 201, json=dict(contract.Q, modelo="Z" * 80))
        await self.request("DELETE", contract.BASE + "/" + contract.Q["codigo"], 204)
        stats = (await self.request("GET", "/api/v1/dashboard/summary")).json()
        self.assertEqual(
            [stats[k] for k in ("active", "total", "brands", "stock", "issues")], [1, 2, 2, 1, 1]
        )
        self.assertEqual(stats["by_category"], [{"name": "UNISEX", "total": 2}])
        self.assertEqual(len(stats["recent"]), 1)
        self.assertEqual((await self.request("GET", ROOT)).json()[0]["balance"], 1)

    async def test_rollback_after_insert(self):
        await self.start()
        with self.assertRaisesRegex(RuntimeError, "cancelar"):
            with self.app.state.repository() as repo, repo.transaction():
                repo.append_movement(
                    dict(
                        codigo=CODE,
                        kind="RETURN_IN",
                        quantity=2,
                        reason="Prueba",
                        request_key=str(uuid4()),
                        balance=2,
                    )
                )
                raise RuntimeError("cancelar")
        self.assertEqual((await self.request("GET", MOV)).json(), [])


class SQLiteInventory(InventoryCases, unittest.IsolatedAsyncioTestCase):
    asyncSetUp = contract.Rest.asyncSetUp
    request = contract.Rest.request
