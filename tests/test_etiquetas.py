import re
import unittest
from xml.etree import ElementTree

from datos_sinteticos import producto
from etiquetas import barras, pdf, svg, zpl


class Etiquetas(unittest.TestCase):
    def test_dimensiones_en_los_tres_formatos(self):
        fila = producto()
        raiz = ElementTree.fromstring(svg(fila))
        self.assertEqual(raiz.attrib["viewBox"], "0 0 507 124")
        self.assertIn(b"^PW507^LL124", zpl(fila, 1))
        # 8 puntos de impresora por mm. PDF usa 72 puntos por pulgada.
        caja = re.search(rb"/MediaBox \[0 0 ([\d.]+) ([\d.]+)\]", pdf([(fila, 1)]))
        self.assertIsNotNone(caja)
        mm = [float(v) * 25.4 / 72 for v in caja.groups()]
        self.assertAlmostEqual(mm[0], 63.4, places=5)
        self.assertAlmostEqual(mm[1], 15.5, places=5)
        self.assertEqual([round(v / 8, 1) for v in (507, 124)], [63.4, 15.5])

    def test_code128_c_vector_de_referencia(self):
        # 105 + 12 + 2*34 + 3*56 + 4*78 = 665. Control 665 % 103 = 47.
        # Patrones independientes de la tabla P, incluido el control 133121.
        patrones = ("211232", "112232", "131123", "331121", "241112", "133121", "2331112")
        esperado = "".join(bit * int(n) for patron in patrones
                           for bit, n in zip("1010101", patron))
        modulos = ["0"] * len(esperado)
        for x, ancho in barras("12345678"):
            self.assertEqual((x - 314) % 2, 0)
            self.assertEqual(ancho % 2, 0)
            for i in range((x - 314) // 2, (x - 314 + ancho) // 2):
                modulos[i] = "1"
        self.assertEqual("".join(modulos), esperado)

    def test_modelo_en_el_limite_de_la_plantilla(self):
        for render in (lambda r: pdf([(r, 1)]), lambda r: zpl(r, 1), svg):
            with self.subTest(formato=render):
                self.assertTrue(render(producto(modelo="M" * 38)))
                with self.assertRaisesRegex(ValueError, "modelo"):
                    render(producto(modelo="M" * 39))

    def test_pdf_paginas_y_contenido_compartido_por_variante(self):
        documento = pdf([(producto(), 2), (producto(codigo="00000008", color="ROJO"), 3)])
        referencias = re.findall(rb"/Contents (\d+) 0 R", documento)
        self.assertEqual(len(referencias), 5)
        self.assertIn(b"/Count 5 ", documento)
        self.assertNotEqual(referencias[0], referencias[-1])
        self.assertEqual(referencias, [referencias[0]] * 2 + [referencias[-1]] * 3)

    def test_svg_escapa_texto_y_zpl_rechaza_comandos(self):
        raiz = ElementTree.fromstring(svg(producto(marca="A & <B>")))
        self.assertIn("A & <B>", list(raiz.itertext()))
        for simbolo in "^~":
            with self.subTest(simbolo=simbolo), self.assertRaisesRegex(ValueError, "ZPL"):
                zpl(producto(marca="A" + simbolo), 1)

    def test_catalogo_conserva_campos_que_no_caben(self):
        from catalogo import abrir, guardar
        from etiquetas import LabelValidationError, validar_etiqueta

        db = abrir(":memory:")
        self.addCleanup(db.close)
        fila = producto(marca="D" * 39, modelo="M" * 80)
        self.assertEqual(guardar(db, [fila]), 1)
        guardado = db.execute("SELECT * FROM productos").fetchone()
        self.assertEqual(guardado["modelo"], fila["modelo"])
        with self.assertRaisesRegex(LabelValidationError, "marca.*modelo"):
            validar_etiqueta(guardado)

    def test_restriccion_zpl_no_impide_pdf(self):
        from etiquetas import LabelValidationError, validar_etiqueta

        fila = producto(modelo="M^1")
        validar_etiqueta(fila)
        self.assertTrue(pdf([(fila, 1)]))
        with self.assertRaisesRegex(LabelValidationError, "modelo"):
            zpl(fila, 1)

    def test_no_perder_caracteres_del_modelo_en_exportaciones(self):
        from catalogo import validar
        from etiquetas import LabelValidationError, aviso_impresion

        fila = validar(producto(modelo="M水1"))
        aviso = aviso_impresion(fila)
        self.assertRegex(aviso, "PDF.*modelo.*ZPL.*modelo")
        self.assertIn("M水1", svg(fila))
        with self.assertRaisesRegex(LabelValidationError, "modelo"):
            zpl(fila, 1)
        with self.assertRaisesRegex(LabelValidationError, "modelo"):
            pdf([(fila, 1)])
