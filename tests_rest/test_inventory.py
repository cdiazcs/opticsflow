import asyncio
import unittest
from uuid import uuid4

from tests_rest import test_rest as contract

ROOT = "/api/v1/inventory"
MOV = ROOT + "/movements"
CODE = contract.P["codigo"]


class InventoryCases:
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
        self.assertFalse((await self.request("GET", contract.BASE + "/" + CODE)).json()["active"])
        await self.request("POST", contract.BASE + "/" + CODE + "/restore")
        body = dict(code=CODE, quantity=8, key=str(uuid4()), reason="Conteo")
        for _ in range(2):
            await self.request("POST", ROOT + "/counts", json=body)
        self.assertEqual((await self.request("GET", ROOT + "/" + CODE)).json()["balance"], 8)
        self.assertEqual(len((await self.request("GET", MOV)).json()), 3)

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
        self.assertTrue((await self.request("GET", contract.BASE + "/" + CODE)).json()["deleted"])
        for status, total in [("deleted", 1), ("inactive", 0), ("active", 0)]:
            self.assertEqual(
                (await self.request("GET", contract.BASE + "?status=" + status)).json()[
                    "pagination"
                ]["total"],
                total,
            )
        await self.request("POST", contract.BASE + "/" + CODE + "/restore")
        await self.request("POST", url, json=body)
        self.assertEqual((await self.request("GET", ROOT + "/" + CODE)).json()["balance"], 0)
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
            log = repo.log_operation

            def fail(table, row):
                if table == "removed_products":
                    raise RuntimeError("fallo simulado")
                log(table, row)

            with (
                patch.object(repo, "log_operation", side_effect=fail),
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
        self.assertTrue(
            (await self.request("GET", contract.BASE + "/" + contract.Q["codigo"])).json()[
                "deleted"
            ]
        )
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
