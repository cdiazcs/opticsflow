import unittest
import tempfile
import threading
import urllib.request as http
import urllib.error
import json
import base64
import app
from datos_sinteticos import producto

class FlujoWeb(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.addCleanup(setattr, app, 'DATA', app.DATA)
        app.DATA = app.Path(temp.name)
        server = app.ThreadingHTTPServer(('127.0.0.1', 0), app.API)
        self.url = f'http://127.0.0.1:{server.server_port}/'
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)

    def post(self, path, payload):
        req = http.Request(self.url+path, json.dumps(payload).encode(),
                           {'X-FML':app.TOKEN, 'Content-Type':'application/json'})
        with http.urlopen(req, timeout=5) as response:
            return response.read()

    def test_excel_a_pdf(self):
        with http.urlopen(self.url, timeout=5) as res:
            self.assertIn(app.TOKEN.encode(),res.read())
        book = (app.ROOT/'ejemplos/Monturas.xlsx').read_bytes()
        data = {'name':'demo.xlsx','data':base64.b64encode(book).decode()}
        data['sheet'] = json.loads(self.post('excel',data))[0]
        rows = json.loads(self.post('excel',data))
        self.assertEqual(self.post('guardar',rows),b'2')
        self.assertEqual(self.post('guardar',rows),b'0')
        self.assertEqual(len(json.loads(self.post('listar',{}))),2)
        batch = {r['codigo']:int(r['copias']) for r in rows}
        self.assertEqual(self.post('pdf',batch).count(b'/Type /Page '),3)
        self.assertEqual(self.post('zpl',batch).count(b'^XZ'),2)

    def test_rechaza_sin_token(self):
        with self.assertRaises(urllib.error.HTTPError) as err:
            http.urlopen(self.url+'guardar',b'[]',timeout=5)
        with err.exception as response:
            self.assertEqual(response.code, 403)

    def rechazo(self, ruta, cuerpo, estado=400, token=app.TOKEN):
        datos = cuerpo if isinstance(cuerpo, bytes) else json.dumps(cuerpo).encode()
        solicitud = http.Request(self.url + ruta, datos, {
            "X-FML": token, "Content-Type": "application/json",
        })
        with self.assertRaises(urllib.error.HTTPError) as error:
            http.urlopen(solicitud, timeout=5)
        with error.exception as respuesta:
            self.assertEqual(respuesta.code, estado)
            if estado == 400:
                self.assertEqual(respuesta.headers.get_content_type(), "application/json")
                mensaje = json.load(respuesta)
                self.assertIsInstance(mensaje, str)
                self.assertTrue(mensaje)
                return mensaje

    def test_token_incorrecto_no_guarda(self):
        self.rechazo("guardar", [producto()], 403, token="incorrecto")
        self.assertEqual(json.loads(self.post("listar", {})), [])

    def test_json_truncado_y_ruta_desconocida(self):
        self.rechazo("guardar", b'[{"codigo":')
        self.rechazo("desconocida", {}, 404)
        self.assertEqual(json.loads(self.post("listar", {})), [])

    def test_vista_manual_sin_persistencia(self):
        vista = json.loads(self.post("vista", producto()))
        self.assertIn("<svg", vista)
        self.assertIn("00000007", vista)
        self.assertIn("precio", self.rechazo("vista", producto(precio="0")))
        self.assertEqual(json.loads(self.post("listar", {})), [])

    def test_exportar_producto_inexistente(self):
        for ruta in ("pdf", "zpl"):
            with self.subTest(ruta=ruta):
                self.assertIn("Selección inválida", self.rechazo(ruta, {"00000007": 1}))

    def test_limites_del_lote_y_tipos_de_copias(self):
        filas = [producto(), producto(codigo="00000008", talla="54")]
        self.assertEqual(self.post("guardar", filas), b"2")
        lote = {"00000007": 499, "00000008": 1}
        self.assertEqual(self.post("pdf", lote).count(b"/Type /Page "), 500)
        self.assertIn(b"^PQ499^XZ", self.post("zpl", lote))
        for ruta in ("pdf", "zpl"):
            with self.subTest(ruta=ruta):
                self.assertIn("500", self.rechazo(ruta, lote | {"00000008": 2}))
                self.assertIn("500", self.rechazo(ruta, {}))
            for n in (True, "1", 1.5, 0, -1):
                with self.subTest(ruta=ruta, copias=n):
                    mensaje = self.rechazo(ruta, {"00000007": n})
                    self.assertIn("Selección inválida", mensaje)

    def test_preseleccion_usa_reglas_del_catalogo(self):
        a = producto(marca="A|B", modelo="C", precio="12,5")
        b = producto(codigo="00000008", marca="A", modelo="B|C")
        filas = [producto(precio="1.001"), a, b, dict(a, codigo="00000009"), producto(copias=501)]
        self.assertEqual(json.loads(self.post("validar", filas)), [False, True, True, False, False])
        self.assertEqual(json.loads(self.post("listar", {})), [])

    def test_aviso_de_impresion_y_exportacion(self):
        fila = producto(modelo="M" * 60, categoria="C" * 39)
        self.assertEqual(self.post("guardar", [fila]), b"1")
        aviso = json.loads(self.post("listar", {"avisos": True}))[0]["aviso"]
        self.assertRegex(aviso, "categoria.*modelo")
        for formato in ("pdf", "zpl"):
            self.assertRegex(self.rechazo(formato, {"00000007": 1}), "00000007.*categoria.*modelo")

    def test_error_de_apertura_es_infraestructura(self):
        from unittest.mock import patch
        with patch.object(app, "DATA", app.DATA / "ausente"):
            with self.assertLogs(level="ERROR") as registros:
                self.rechazo("listar", {}, 503)
            self.assertIn("SQLite", registros.output[0])
