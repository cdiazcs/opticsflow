import io
import unittest
from struct import pack

import app  # Configura vendor/ igual que el servidor.
from openpyxl import Workbook

from catalogo import abrir, excel, guardar

COLUMNAS = ("CODIGO", "CATEGORIA", "MARCA", "MODELO", "PRECIO")
FILA = (7, "UNISEX", "Demo", "M1", 12.5)


def xlsx(*filas):
    libro = Workbook()
    for fila in filas:
        libro.active.append(fila)
    salida = io.BytesIO()
    libro.save(salida)
    libro.close()
    return salida.getvalue()


def xls():
    """Flujo XLS BIFF5 mínimo con una hoja, sin contenedor OLE ni macros."""
    def registro(tipo, datos=b""):
        return pack("<HH", tipo, len(datos)) + datos

    def inicio(tipo):
        return registro(0x809, pack("<4H", 0x500, tipo, 2412, 1993))

    def hoja(offset):
        return registro(0x85, pack("<IBBB", offset, 0, 0, 4) + b"Demo")

    fin = registro(0x0A)
    cabecera = inicio(5) + registro(0x42, pack("<H", 1252))
    offset = len(cabecera + hoja(0) + fin)
    datos = cabecera + hoja(offset) + fin + inicio(16)
    for fila, valores in enumerate((COLUMNAS, FILA)):
        for columna, valor in enumerate(valores):
            celda = pack("<3H", fila, columna, 0)
            if isinstance(valor, str):
                datos += registro(0x204, celda + pack("<H", len(valor)) + valor.encode("ascii"))
            else:
                datos += registro(0x203, celda + pack("<d", valor))
    return datos + fin


class Importacion(unittest.TestCase):
    def test_xls_y_xlsx_equivalentes_con_reimportacion_cruzada(self):
        db = abrir(":memory:")
        self.addCleanup(db.close)
        antiguo = xls()
        self.assertEqual(excel(antiguo, "demo.xls"), ["Demo"])
        filas = excel(antiguo, "demo.xls", "Demo")
        self.assertEqual(filas[0]["codigo"], "00000007")
        nuevas = excel(xlsx(COLUMNAS, (), FILA, ()), "demo.xlsx", "Sheet")
        self.assertEqual(filas, nuevas)
        self.assertEqual(guardar(db, filas), 1)
        self.assertEqual(guardar(db, nuevas), 0)

    def test_encabezado_sin_modelo(self):
        with self.assertRaisesRegex(ValueError, "MARCA y MODELO"):
            excel(xlsx(("MARCA", "REFERENCIA"), ("Demo", "M1")), "demo.xlsx", "Sheet")

    def test_incompleto_se_puede_revisar_pero_revierte_el_lote(self):
        datos = xlsx(COLUMNAS, FILA, (8, "UNISEX", "Demo", None, 12))
        filas = excel(datos, "demo.xlsx", "Sheet")
        self.assertEqual(filas[1]["modelo"], "")
        db = abrir(":memory:")
        self.addCleanup(db.close)
        with self.assertRaisesRegex(ValueError, "Fila seleccionada 2: Completa"):
            guardar(db, filas)
        self.assertEqual(db.execute("SELECT count(*) FROM productos").fetchone()[0], 0)

    def test_mismo_codigo_con_otro_modelo_en_la_hoja(self):
        filas = excel(xlsx(COLUMNAS, FILA, (*FILA[:3], "M2", 12)), "demo.xlsx", "Sheet")
        db = abrir(":memory:")
        self.addCleanup(db.close)
        with self.assertRaisesRegex(ValueError, "Fila seleccionada 2: Conflicto"):
            guardar(db, filas)
        self.assertIsNone(db.execute("SELECT codigo FROM productos").fetchone())
