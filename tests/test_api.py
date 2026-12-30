import unittest
import tempfile
import threading
import urllib.request as http
import urllib.error
import json
import base64
import app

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
