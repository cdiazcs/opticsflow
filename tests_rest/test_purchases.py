import asyncio
import unittest
from uuid import uuid4

from tests_rest import test_rest as contract

ROOT = "/api/v1/"
ORDERS = ROOT + "purchases"
CODE = contract.P["codigo"]
SECOND = contract.Q["codigo"]
REVIEW = dict(version=1, reviewed=True)
XML = b"""<Invoice xmlns="urn:oasis:names:specification:ubl:schema:xsd:Invoice-2"
 xmlns:b="urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2">
<b:ID>ZZ01-000015</b:ID><IssueDate>2026-01-02</IssueDate><DocumentCurrencyCode>PEN</DocumentCurrencyCode>
<AccountingSupplierParty><Party><PartyIdentification><ID>00000000001</ID></PartyIdentification>
<PartyLegalEntity><RegistrationName>DEMO</RegistrationName></PartyLegalEntity></Party></AccountingSupplierParty>
<TaxTotal><TaxAmount>12.00</TaxAmount></TaxTotal>
<LegalMonetaryTotal><LineExtensionAmount>120.00</LineExtensionAmount><PayableAmount>132.00</PayableAmount></LegalMonetaryTotal>
<InvoiceLine><InvoicedQuantity unitCode="NIU">12</InvoicedQuantity><LineExtensionAmount>120.00</LineExtensionAmount>
<TaxTotal><TaxAmount>12</TaxAmount></TaxTotal><Price><PriceAmount>10</PriceAmount></Price>
<Item><SellersItemIdentification><ID>M1</ID></SellersItemIdentification><Description>Demo</Description></Item></InvoiceLine></Invoice>"""


class PurchaseCases:
    async def fixture(self):
        await self.request("POST", contract.BASE, 201, json=contract.P)
        file = await self.request(
            "POST", ROOT + "invoices/preview", files={"file": ("demo.xml", XML)}
        )
        data = file.json()
        supplier = (
            await self.request("POST", ROOT + "suppliers", 201, json=data["supplier"])
        ).json()
        item = data["items"][0]
        self.assertEqual(item["quantity"], "12")
        return dict(
            supplier_id=supplier["id"],
            source="XML",
            series=data["series"],
            number=data["number"],
            issued=data["issued"],
            currency=data["currency"],
            subtotal=data["subtotal"],
            tax=data["tax"],
            total=data["total"],
            items=[
                dict(
                    sku=item["sku"],
                    cost=item["cost"],
                    basis="net",
                    quantity=12,
                    base=item["base"],
                    tax=item["tax"],
                    allocations=[dict(code=CODE, quantity=12)],
                )
            ],
        )

    async def order(self, data):
        return ORDERS + "/" + (await self.request("POST", ORDERS, 201, json=data)).json()["id"]

    async def stock(self):
        return (await self.request("GET", ROOT + "inventory/" + CODE)).json()["balance"]

    async def test_integrated_flow(self):
        from tests_rest.test_sales import ROW, SALE, SALES

        data = await self.fixture()
        book = contract.xlsx(("CODIGO", "STOCK"), (7, 100))
        url = ROOT + "inventory/import/"
        preview = await self.request(
            "POST", url + "preview", files={"file": ("demo.xlsx", book)}, data={"sheet": "Sheet"}
        )
        batch = dict(
            rows=preview.json()["rows"], mode="stock", branch="La Molina", cutoff="2025-01-01"
        )
        for _ in range(2):
            await self.request("POST", url + "confirm", json=batch)
            self.assertEqual(await self.stock(), 100)
        data.update(subtotal="200", tax="20", total="220")
        data["items"][0].update(
            base="200", tax="20", quantity=20, allocations=[dict(code=CODE, quantity=20)]
        )
        purchase = await self.order(data)
        await self.request("POST", purchase + "/confirm", json=REVIEW)
        self.assertEqual(await self.stock(), 120)
        await self.request(
            "POST", contract.LABELS + "pdf?template=fml-v2", json={"copies": {CODE: 3}}
        )
        self.assertEqual(await self.stock(), 120)
        sale = dict(SALE, branch="La Molina", method="Yape", items=[dict(ROW, quantity=5)])

        async def create(**changes):
            return (
                SALES
                + "/"
                + (await self.request("POST", SALES, 201, json=dict(sale, **changes))).json()["id"]
            )

        before = await create(document="OLD", issued="2025-01-01")
        await self.request("POST", before + "/confirm", 409)
        path = await create()
        for _ in range(2):
            await self.request("POST", path + "/confirm")
            self.assertEqual(await self.stock(), 115)
        body = dict(key=str(uuid4()), items=[dict(code=CODE, quantity=2, restock=True)])
        await self.request("POST", path + "/returns", 422, json=body)
        await self.request("POST", path + "/returns", json=dict(body, reason="Cambio"))
        self.assertEqual(await self.stock(), 117)
        other = await create(document="D-2")
        await self.request("POST", other + "/confirm")
        await self.request("POST", other + "/cancel", 422, json={})
        for _ in range(2):
            await self.request("POST", other + "/cancel", json={"reason": "Error"})
        self.assertEqual(await self.stock(), 117)
        self.assertEqual(len((await self.request("GET", ROOT + "inventory/movements")).json()), 6)
        report = (await self.request("GET", ROOT + "analytics/summary?branch=La%20Molina")).json()
        self.assertEqual(report["summary"]["units"], 3)
        self.assertEqual(
            (await self.request("GET", ROOT + "replenishment/" + CODE)).json()["items"][0]["stock"],
            117,
        )
        self.assertTrue(
            (await self.request("GET", SALES + "?export=true")).content.startswith(b"PK")
        )
        await self.request(
            "POST",
            url + (await self.request("GET", url + "history")).json()[0]["id"] + "/reverse",
            409,
            json=dict(reason="Error"),
        )

    async def test_removal_preserves_documents(self):
        from tests_rest.test_sales import SALE, SALES

        path = await self.order(await self.fixture())
        await self.request("POST", path + "/confirm", json=REVIEW)
        sale = SALES + "/" + (await self.request("POST", SALES, 201, json=SALE)).json()["id"]
        await self.request("POST", sale + "/confirm")
        before = [(await self.request("GET", url)).json() for url in (path, sale)]
        await self.request("PATCH", contract.BASE + "/" + CODE, json=dict(unit_cost="16.55", precio="25"))
        self.assertEqual(before, [(await self.request("GET", url)).json() for url in (path, sale)])
        base = contract.BASE + "/removals/"
        items = (await self.request("POST", base + "preview", json=dict(codes=[CODE]))).json()
        self.assertEqual(items[0]["stock"], 9)
        await self.request(
            "POST",
            base + "confirm",
            json=dict(
                items=items, key=str(uuid4()), confirmed=True, write_off=True, reason="Retiro"
            ),
        )
        self.assertEqual(before, [(await self.request("GET", url)).json() for url in (path, sale)])
        await self.request("POST", SALES, 404, json=dict(SALE, document="OTHER"))

    async def test_purchase_end_to_end(self):
        data = await self.fixture()
        checked = await self.request("POST", ROOT + "invoices/validate", json=data)
        self.assertEqual(checked.json()["counts"], {CODE: 12})
        path = await self.order(data)
        await self.request("POST", ORDERS, 409, json=dict(data, number="15", series="zz01"))
        await self.request("POST", path + "/confirm", 422, json={"version": 1, "reviewed": False})
        await asyncio.gather(
            *(self.request("POST", path + "/confirm", json=REVIEW) for _ in range(2))
        )
        self.assertEqual(await self.stock(), 12)
        for _ in range(2):
            labels = (await self.request("POST", path + "/labels")).json()
            self.assertEqual(labels, {"copies": {CODE: 12}})
            result = await self.request("POST", contract.LABELS + "pdf", json=labels)
            self.assertTrue(result.content.startswith(b"%PDF"))
        await self.request("POST", path + "/confirm", json=REVIEW)
        self.assertEqual(await self.stock(), 12)
        self.assertEqual(len((await self.request("GET", ROOT + "inventory/movements")).json()), 1)
        await self.request("PATCH", path, 409, json=dict(data, version=2))
        metrics = (await self.request("GET", ROOT + "dashboard/purchases")).json()
        self.assertEqual(metrics["states"], {"CONFIRMED": 1})
        for _ in range(2):
            await self.request("POST", path + "/cancel", json=dict(REVIEW, version=2))
        self.assertEqual(await self.stock(), 0)
        await self.request("POST", path + "/confirm", 409, json=REVIEW)

    async def test_split_rollback_and_cancel(self):
        data = await self.fixture()
        parts = data["items"][0]["allocations"]
        parts[0]["quantity"] = 5
        path = await self.order(data)
        await self.request("POST", path + "/confirm", 422, json=REVIEW)
        parts.append(dict(code=SECOND, quantity=7))
        await self.request("PATCH", path, json=dict(data, version=1))
        await self.request("POST", path + "/confirm", 409, json=REVIEW)
        await self.request("POST", path + "/confirm", 404, json=dict(REVIEW, version=2))
        self.assertEqual(await self.stock(), 0)
        await self.request(
            "POST", contract.BASE, 201, json=dict(contract.Q, marca="DEMO", modelo="M1", color="C2")
        )
        suggestions = (await self.request("POST", ROOT + "invoices/reconcile", json=data)).json()
        self.assertEqual(suggestions[0]["status"], "AMBIGUOUS")
        await self.request("POST", path + "/confirm", json=dict(REVIEW, version=2))
        self.assertEqual(await self.stock(), 5)
        await self.request(
            "POST",
            ROOT + "inventory/movements",
            json=dict(
                code=SECOND, quantity=1, kind="ADJUSTMENT_OUT", reason="Demo", key=str(uuid4())
            ),
        )
        await self.request("POST", path + "/cancel", 409, json=dict(REVIEW, version=3))
        self.assertEqual(await self.stock(), 5)

    async def test_gross_basis_and_supplier_patch(self):
        data = await self.fixture()
        item = data["items"][0]
        item.update(basis="gross", cost="11.50", discount="6", gross="132")
        await self.request("POST", ROOT + "invoices/validate", json=data)
        item.update(discount="0")
        await self.request("POST", ROOT + "invoices/validate", 422, json=data)
        path = ROOT + "suppliers/" + data["supplier_id"]
        await self.request("PATCH", path, json={"active": False})
        await self.request("POST", ORDERS, 409, json=data)
        await self.request("PATCH", path, 422, json={"ruc": "00000000002"})

    async def test_amounts_and_unknown_supplier(self):
        data = await self.fixture()
        for change in (
            dict(total="131.98"),
            dict(tax="13"),
            dict(currency="USD"),
            dict(discount="-1"),
            dict(subtotal=""),
            dict(items=[]),
        ):
            await self.request("POST", ORDERS, 422, json=dict(data, **change))
        result = await self.request(
            "POST", ROOT + "invoices/validate", json=dict(data, total="132.01")
        )
        self.assertTrue(result.json()["warnings"])
        await self.request("POST", ORDERS, 404, json=dict(data, supplier_id="missing"))
        suppliers = (await self.request("GET", ROOT + "suppliers?q=DEMO")).json()
        self.assertEqual(len(suppliers), 1)


class SQLitePurchases(PurchaseCases, unittest.IsolatedAsyncioTestCase):
    asyncSetUp = contract.Rest.asyncSetUp
    request = contract.Rest.request
