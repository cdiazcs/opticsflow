import asyncio
import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path

import httpx

from src.opticsflow.infrastructure.database.api_catalog import initialize, connect
from src.opticsflow.infrastructure.database.connection import abrir
from src.opticsflow.infrastructure.printing.renderer import svg
from src.opticsflow.presentation.api.dependencies import repository
from src.opticsflow.presentation.api.main import create_app
from tests.test_excel import xlsx, xls, FILA, COLUMNAS

BASE = "/api/v1/products"
EXCEL = "/api/v1/imports/excel/"
LABELS = "/api/v1/labels/"
P = dict(codigo="00000007", categoria="UNISEX", marca="DEMO", modelo="M1", precio="12,50")
Q = dict(P, codigo="00000008", modelo="M2", precio="2.50", marca="OTRA")
SAMPLES = Path(__file__).resolve().parents[1] / "ejemplos"


def batch(*rows):
    return {"rows": [{"sheet": "Demo", "row": i, "product": p} for i, p in enumerate(rows, 2)]}


class Migration(unittest.TestCase):
    def test_upgrade_legacy_copy_and_reopen(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "copy.sqlite"
            with closing(abrir(path)) as db, db:
                db.execute("INSERT INTO productos(codigo,variante) VALUES('00000007','v')")
            initialize(path)
            initialize(path)
            with closing(sqlite3.connect(path)) as db:
                self.assertEqual(db.execute("PRAGMA user_version").fetchone()[0], 2)
                self.assertEqual(db.execute("SELECT codigo, variante, active FROM productos").fetchall(),
                                 [("00000007", "v", 1)])

    def test_failed_migration_keeps_version(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "copy.sqlite"
            with closing(abrir(path)) as db:
                db.execute("ALTER TABLE productos ADD COLUMN active TEXT")
            with self.assertRaises(sqlite3.DatabaseError):
                initialize(path)
            with closing(sqlite3.connect(path)) as db:
                self.assertEqual(db.execute("PRAGMA user_version").fetchone()[0], 1)


class Rest(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "test.sqlite"
        self.app = create_app(self.path, token="demo")
        await self.enterAsyncContext(self.app.router.lifespan_context(self.app))
        self.client = await self.enterAsyncContext(httpx.AsyncClient(
            transport=httpx.ASGITransport(app=self.app), base_url="http://127.0.0.1",
            headers={"X-FML": "demo"}))

    async def request(self, method, path, status=200, **kwargs):
        r = await self.client.request(method, path, **kwargs)
        self.assertEqual(r.status_code, status, r.text[:220])
        if status >= 400:
            self.assertEqual(set(r.json()["error"]), {"code", "message", "details"})
        return r

    async def test_crud_and_reserved_keys(self):
        r = await self.request("POST", BASE, 201, json=P)
        location = r.headers["location"]
        self.assertEqual(location, BASE + "/00000007")
        self.assertEqual(r.json()["precio"], "12.50")
        self.assertNotIn("variante", r.json())
        r = await self.request("PATCH", location, json={"color": " azul "})
        self.assertEqual((r.json()["color"], r.json()["modelo"]), ("AZUL", "M1"))
        self.assertFalse((await self.request("DELETE", location, 204)).content)
        self.assertFalse((await self.request("GET", location)).json()["active"])
        self.assertEqual((await self.request("GET", BASE)).json()["items"], [])
        await self.request("POST", BASE, 409, json=P)
        await self.request("POST", BASE, 409, json=dict(P, color="AZUL", codigo="00000009"))
        await self.request("PATCH", location, 409, json={"marca": "X"})
        self.assertTrue((await self.request("POST", location + "/restore")).json()["active"])
        await self.request("POST", location + "/restore", 409)
        self.assertEqual((await self.request("GET", BASE)).json()["pagination"]["total"], 1)

    async def test_filters_sort_and_pages(self):
        for p in (P, Q, dict(Q, codigo="00000009", modelo="M3", categoria="NIÑO")):
            await self.request("POST", BASE, 201, json=p)
        r = await self.request("GET", BASE + "?sort=precio&page_size=1&page=2")
        self.assertEqual(r.json()["items"][0]["codigo"], "00000009")
        self.assertEqual(r.json()["pagination"]["pages"], 3)
        for query in ("q=00000008", "q=m2", "q=otr&categoria=unisex&marca=otra"):
            r = await self.request("GET", BASE + "?" + query)
            self.assertEqual([x["codigo"] for x in r.json()["items"]], ["00000008"])
        await self.request("DELETE", BASE + "/00000008", 204)
        r = await self.request("GET", BASE + "?status=inactive")
        self.assertEqual(r.json()["pagination"]["total"], 1)
        for query in ("page=0", "page_size=101", "sort=variante", "order=random"):
            await self.request("GET", BASE + "?" + query, 422)

    async def test_schema_and_patch(self):
        for change in ({"codigo": 12345678}, {"codigo": "0000000X"}, {"modelo": " "},
                       {"color": None}, {"extra": True}, {"precio": "0.001"},
                       {"precio": -1}, {"copias": True}, {"modelo": "X" * 161}):
            await self.request("POST", BASE, 422, json=P | change)
        await self.request("POST", BASE, 201, json=P)
        await self.request("POST", BASE, 201, json=Q)
        for change in ({}, {"codigo": "00000009"}, {"marca": None}, {"precio": "NaN"}):
            await self.request("PATCH", BASE + "/00000007", 422, json=change)
        await self.request("PATCH", BASE + "/00000007", 409, json={"marca": "OTRA", "modelo": "M2"})
        self.assertEqual((await self.request("GET", BASE + "/00000007")).json()["marca"], "DEMO")
        await self.request("GET", BASE + "/123", 422)
        await self.request("GET", BASE + "/00000001", 404)

    async def test_concurrent_variant(self):
        results = await asyncio.gather(*(self.client.post(BASE, json=dict(P, codigo=f"{i:08}"))
                                         for i in (1, 2)))
        self.assertCountEqual([r.status_code for r in results], [201, 409])
        self.assertEqual((await self.client.get(BASE)).json()["pagination"]["total"], 1)

    async def test_preview_source_coordinates_and_corrections(self):
        data = xlsx(("Inicio",), COLUMNAS, (), FILA, (8, "Demo", "Demo", None, 1))
        files = {"file": ("demo.xlsx", data)}
        before = self.path.read_bytes()
        r = await self.request("POST", EXCEL + "preview", files=files)
        self.assertEqual(r.json()["sheets"], ["Sheet"])
        r = await self.request("POST", EXCEL + "preview", files=files, data={"sheet": "Sheet"})
        rows = r.json()["rows"]
        self.assertEqual([(x["row"], x["status"]) for x in rows], [(4, "new"), (5, "incomplete")])
        for x in rows:
            self.assertEqual(x["sheet"], "Sheet")
        rows[1]["product"]["modelo"] = "M2"
        r = await self.request("POST", EXCEL + "validate", json={"rows": rows})
        self.assertEqual(r.json()["summary"]["new"], 2)
        self.assertEqual(self.path.read_bytes(), before)
        for key in ("new", "existing"):
            r = await self.request("POST", EXCEL + "confirm", json={"rows": rows})
            self.assertEqual(r.json()["summary"][key], 2)

    async def test_xls_and_bad_files(self):
        r = await self.request("POST", EXCEL + "preview", files={"file": ("test.xls", xls())},
                               data={"sheet": "Demo"})
        self.assertEqual(r.json()["rows"][0]["product"]["codigo"], "00000007")
        for name in ("bad.xlsx", "bad.xls", "bad.txt"):
            await self.request("POST", EXCEL + "preview", 400, files={"file": (name, b"bad file")})
        await self.request("POST", EXCEL + "preview", 413, files={"file": ("big.xlsx", b"x"*8500001)})

    async def test_import_rechecks_and_rolls_back(self):
        r = await self.request("POST", EXCEL + "validate", json=batch(P, P, dict(P, precio=2)))
        self.assertEqual(r.json()["summary"], dict(total=3, new=1, existing=1, incomplete=0, conflict=1))
        await self.request("POST", EXCEL + "validate", json=batch(P, Q))
        await self.request("POST", BASE, 201, json=dict(Q, precio="15"))
        await self.request("POST", EXCEL + "confirm", 409, json=batch(P, Q))
        await self.request("POST", EXCEL + "confirm", 422, json=batch(P, dict(Q, marca="")))
        await self.request("GET", BASE + "/00000007", 404)

    async def test_reference_files(self):
        data = (SAMPLES / "Monturas.xlsx").read_bytes()
        r = await self.request("POST", EXCEL + "preview", files={"file": ("demo.xlsx", data)},
                               data={"sheet": "Monturas"})
        row = r.json()["rows"][0]["product"]
        product = (await self.request("POST", BASE, 201, json=row)).json()
        code = product["codigo"]
        r = await self.request("POST", LABELS + "preview?code=" + code)
        self.assertEqual(r.text, svg(product))
        for fmt in ("pdf", "zpl"):
            r = await self.request("POST", LABELS + fmt, json={"copies": {code: 1}})
            self.assertEqual(r.content, (SAMPLES / ("Prueba." + fmt)).read_bytes())
        self.assertEqual((await self.client.get(BASE + "/" + code)).json(), product)

    async def test_label_errors(self):
        payload = {"copies": {"00000007": 1}}
        await self.request("POST", LABELS + "pdf", 404, json=payload)
        await self.request("POST", BASE, 201, json=dict(P, modelo="X"*40))
        await self.request("POST", LABELS + "pdf", 422, json=payload)
        for n in (True, 0, 501, 1.1):
            await self.request("POST", LABELS + "zpl", 422, json={"copies": {"00000007": n}})
        await self.request("DELETE", BASE + "/00000007", 204)
        await self.request("POST", LABELS + "zpl", 409, json=payload)
        await self.request("POST", LABELS + "preview?code=00000007", 409)

    async def test_http_and_redaction(self):
        await self.request("GET", BASE, 403, headers={"X-FML": "wrong"})
        await self.request("GET", BASE, 403, headers={"Host": "bad.invalid"})
        await self.request("POST", BASE, 400, content=b"{", headers={"Content-Type": "application/json"})
        r = await self.request("POST", BASE, 422, json={"private": "sensitive"})
        self.assertNotIn("sensitive", r.text)
        self.assertEqual(len(r.headers["x-request-id"]), 32)
        self.assertIn("dur=", r.headers["server-timing"])

        def broken():
            raise RuntimeError("private/path")
        self.app.dependency_overrides[repository] = broken
        r = await self.request("GET", BASE, 500)
        self.assertNotIn("private", r.text)

    async def test_health_and_openapi(self):
        for path in ("/health", "/health/live", "/health/ready", "/docs", "/redoc"):
            await self.request("GET", path)
        schema = (await self.request("GET", "/openapi.json")).json()
        self.assertIn("409", schema["paths"][BASE]["post"]["responses"])
        self.assertIn("X-FML", str(schema["components"]["securitySchemes"]))
        self.path.rename(self.path.with_suffix(".bak"))
        await self.request("GET", "/health/ready", 503)
        await self.request("GET", "/health/live")
        await self.request("GET", BASE, 503)

    async def test_import_cannot_trust_previous_status(self):
        data = batch({"codigo": "00000007"})
        data["rows"][0]["status"] = "new"
        r = await self.request("POST", EXCEL + "validate", json=data)
        self.assertEqual(r.json()["rows"][0]["status"], "incomplete")
        await self.request("POST", EXCEL + "confirm", 422, json=data)
        await self.request("POST", BASE, 201, json=P)
        await self.request("DELETE", BASE + "/00000007", 204)
        await self.request("POST", EXCEL + "confirm", 409, json=batch(P))

    async def test_dependency_override_uses_an_independent_repository(self):
        other = self.path.with_name("other.sqlite")
        initialize(other)

        def alternate():
            with connect(other) as repo:
                yield repo

        self.app.dependency_overrides[repository] = alternate
        await self.request("POST", BASE, 201, json=P)
        self.app.dependency_overrides.clear()
        await self.request("GET", BASE + "/00000007", 404)
        with connect(other) as repo:
            self.assertEqual(repo.get("00000007")["modelo"], "M1")
