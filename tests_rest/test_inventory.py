import asyncio
import unittest
from uuid import uuid4

from tests_rest import test_rest as contract

ROOT = "/api/v1/inventory"
MOV = ROOT + "/movements"
CODE = contract.P["codigo"]


class InventoryCases:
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
        first, second = await asyncio.gather(*(self.request("POST", MOV, json=data) for _ in range(2)))
        self.assertEqual(first.json(), second.json())
        for kind, expected in (("RETURN_IN", 2), ("RETURN_OUT", 1), ("ADJUSTMENT_IN", 2)):
            result = await self.request("POST", MOV, json=dict(data, kind=kind, key=str(uuid4())))
            self.assertEqual(result.json()["balance"], expected)
        await self.request("DELETE", contract.BASE + "/" + CODE, 204)
        await self.request("POST", MOV, 409, json=dict(data, kind="RETURN_IN", key=str(uuid4())))
        self.assertEqual(len((await self.request("GET", MOV + "?code=" + CODE)).json()), 4)
        self.assertEqual((await self.request("GET", "/api/v1/dashboard/summary")).json()["stock"], 0)
        await self.request("POST", contract.BASE + "/" + CODE + "/restore")
        self.assertEqual((await self.request("GET", ROOT + "/" + CODE)).json()["balance"], 2)

    async def test_concurrent_withdrawals(self):
        data = await self.start()
        await self.request("POST", MOV, json=data)
        results = await asyncio.gather(*(self.client.post(MOV, json=dict(
            data, kind="ADJUSTMENT_OUT", key=str(uuid4()))) for _ in range(2)))
        self.assertEqual(sorted(r.status_code for r in results), [200, 409])
        self.assertEqual((await self.request("GET", ROOT + "/" + CODE)).json()["balance"], 0)
        self.assertEqual(len((await self.request("GET", MOV)).json()), 2)

    async def test_dashboard_and_independent_copies(self):
        data = await self.start()
        await self.request("POST", MOV, json=data)
        await self.request("POST", contract.LABELS+"pdf", json={"copies": {CODE: 3}})
        for _ in range(2):
            await self.request("POST", contract.EXCEL+"confirm", json=contract.batch(contract.P))
        await self.request("POST", contract.BASE, 201, json=dict(contract.Q, modelo="Z"*80))
        await self.request("DELETE", contract.BASE+"/"+contract.Q["codigo"], 204)
        stats = (await self.request("GET", "/api/v1/dashboard/summary")).json()
        self.assertEqual([stats[k] for k in ("active","total","brands","stock","issues")], [1,2,2,1,1])
        self.assertEqual(stats["by_category"], [{"name":"UNISEX","total":2}])
        self.assertEqual(len(stats["recent"]), 1)
        self.assertEqual((await self.request("GET", ROOT)).json()[0]["balance"], 1)

    async def test_rollback_after_insert(self):
        await self.start()
        with self.assertRaisesRegex(RuntimeError, "cancelar"):
            with self.app.state.repository() as repo, repo.transaction():
                repo.append_movement(dict(codigo=CODE, kind="RETURN_IN", quantity=2,
                                          reason="Prueba", request_key=str(uuid4()), balance=2))
                raise RuntimeError("cancelar")
        self.assertEqual((await self.request("GET", MOV)).json(), [])


class SQLiteInventory(InventoryCases, unittest.IsolatedAsyncioTestCase):
    asyncSetUp = contract.Rest.asyncSetUp
    request = contract.Rest.request
