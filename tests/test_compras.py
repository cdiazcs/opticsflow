from pathlib import Path
import sys
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1] / "vendor"))
from tempfile import TemporaryDirectory
from shutil import copyfile

BASE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BASE / "src"))
from fml_optics.compras import lote, leer_xml, comparar, ejecutar

EXCEL = BASE / "ejemplos/CompraDirecta_demo.xlsx"
XML = BASE / "ejemplos/Factura_demo.xml"


class Compras(unittest.TestCase):
    def setUp(self):
        self.datos = lote(EXCEL)
        self.lineas = leer_xml(XML)[1]

    def test_ceros(self):
        self.assertEqual(self.datos[0][0], "00000001")

    def test_cantidad(self):
        self.assertEqual(comparar(self.datos, self.lineas)[1][-1], "Cantidad distinta")

    def test_variante(self):
        informe = comparar(self.datos, self.lineas)
        self.assertIn("ambigua", informe[2][-1])
        self.assertEqual(len(informe), 6)

    def test_costos_opcionales(self):
        self.assertEqual(comparar(self.datos, self.lineas)[3][-1], "Coincide")
        self.assertEqual(
            comparar(self.datos, self.lineas, True)[3][-1], "Costo distinto"
        )

    def test_moneda(self):
        with TemporaryDirectory() as tmp:
            archivo = Path(tmp) / "usd.xml"
            archivo.write_text(XML.read_text().replace("PEN", "USD"))
            with self.assertRaises(ValueError):
                leer_xml(archivo)

    def test_reporte_y_original(self):
        with TemporaryDirectory() as tmp:
            copia = copyfile(EXCEL, Path(tmp) / "lote.xlsx")
            informe = ejecutar(copia, XML, True)
            self.assertIn(
                "1 de 4 líneas coinciden", informe.read_text(encoding="utf-8")
            )
            self.assertEqual(copia.read_bytes(), EXCEL.read_bytes())
