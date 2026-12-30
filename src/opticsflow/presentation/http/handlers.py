import base64
import json
import logging
from collections.abc import Callable
from dataclasses import dataclass
from http.server import BaseHTTPRequestHandler
from pathlib import Path
from typing import ContextManager

from ...application.imports import preseleccionar
from ...application.labels import preparar
from ...application.ports import ProductRepository, RepositoryError
from ...application.products import consultar, registrar
from ...domain.products import MAX_COPIAS, OPCIONALES, Product, validar


@dataclass(frozen=True)
class Dependencies:
    token: str
    html: Path
    repository: Callable[[], ContextManager[ProductRepository]]
    excel: Callable[[bytes, str, str | None], list]
    aviso: Callable[[Product], str]
    svg: Callable[[Product], str]
    pdf: Callable[[list[tuple[Product, int]]], bytes]
    zpl: Callable[[Product, int], bytes]


class HTTPHandler(BaseHTTPRequestHandler):
    deps: Dependencies

    def send(self,data,mime='application/json',status=200):
        if not isinstance(data,bytes):
            data=json.dumps(data).encode()
        self.send_response(status)
        self.send_header('Content-Type',mime)
        self.send_header('Content-Length',str(len(data)))
        self.send_header('Cache-Control','no-store')
        self.send_header('X-Frame-Options','DENY')
        self.send_header('X-Content-Type-Options','nosniff')
        self.end_headers()
        self.wfile.write(data)

    def allowed(self):
        return self.headers.get('Host','').split(':')[0] in ('localhost','127.0.0.1')

    def do_GET(self):
        if not self.allowed() or self.path!='/':
            return self.send_error(404)
        html = self.deps.html.read_bytes()
        reglas = json.dumps({"maxCopias": MAX_COPIAS, "opcionales": OPCIONALES})
        self.send(html.replace(b"__TOKEN__", self.deps.token.encode()).replace(b"__REGLAS__", reglas.encode()),
                  "text/html; charset=utf-8")

    def do_POST(self):
        if not self.allowed() or self.headers.get("X-FML") != self.deps.token:
            return self.send_error(403)
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if not 0 < size < 12000000:
                raise ValueError("Carga demasiado grande o vacía.")
            d = json.loads(self.rfile.read(size))
            if self.path == "/validar":
                return self.send(preseleccionar(d))
            if self.path == "/vista":
                return self.send(self.deps.svg(validar(d)))
            if self.path == "/excel":
                return self.importar(d)
            if self.path not in ("/listar", "/guardar", "/pdf", "/zpl"):
                return self.send_error(404)
            with self.deps.repository() as repo:
                if self.path == "/listar":
                    avisos = isinstance(d, dict) and d.get("avisos")
                    return self.send(consultar(repo, self.deps.aviso if avisos else None))
                if self.path == "/guardar":
                    return self.send(registrar(repo, d))
                items = preparar(repo, d)
            if self.path == "/pdf":
                return self.send(self.deps.pdf(items), "application/pdf")
            contenido = b"".join(self.deps.zpl(r, n) for r, n in items)
            self.send(contenido, "application/octet-stream")
        except ValueError as error:
            # Los errores de dominio y entrada conservan el contrato 400 + cadena JSON.
            self.send(str(error), status=400)
        except RepositoryError as error:
            logging.error("Catálogo en %s: %s", self.path, error)
            self.send("Catálogo no disponible. Revisa la base de datos.", status=503)

    def importar(self, d):
        if (not isinstance(d, dict) or not isinstance(d.get("name"), str)
                or not isinstance(d.get("data"), str)
                or not isinstance(d.get("sheet"), (str, type(None)))):
            raise ValueError("Revisa el archivo y la hoja.")
        raw = base64.b64decode(d["data"], validate=True)
        self.send(self.deps.excel(raw, d["name"], d.get("sheet")))
