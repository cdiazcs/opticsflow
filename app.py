"""Punto de entrada y composición de la aplicación web local."""
import os
import secrets
import sys
from http.server import ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "vendor"))

from src.opticsflow.infrastructure.database.connection import repositorio
from src.opticsflow.infrastructure.excel.reader import leer_libro
from src.opticsflow.infrastructure.printing.renderer import aviso_impresion, pdf, svg, zpl
from src.opticsflow.presentation.http.handlers import Dependencies, HTTPHandler

DATA = Path(os.getenv("FML_DATA", ROOT / "datos"))
TOKEN = secrets.token_hex(24)


class API(HTTPHandler):
    deps = Dependencies(
        token=TOKEN,
        html=ROOT / "web/index.html",
        repository=lambda: repositorio(DATA / "fml.sqlite"),
        excel=leer_libro,
        aviso=aviso_impresion,
        svg=svg,
        pdf=pdf,
        zpl=zpl,
    )


if __name__=='__main__':
    DATA.mkdir(exist_ok=True,parents=True)
    print('Optics Labels · Docker localhost:8766 · Python localhost:8765',flush=True)
    ThreadingHTTPServer((os.getenv('FML_BIND','127.0.0.1'),8765),API).serve_forever()
