import unittest
from xml.etree import ElementTree

from datos_sinteticos import producto
from src.opticsflow.domain.exceptions import LabelValidationError
from src.opticsflow.infrastructure.printing.barcode import barras
from src.opticsflow.infrastructure.printing.renderer import pdf, svg, zpl
from src.opticsflow.infrastructure.printing.templates import Layout


class FmlLabels(unittest.TestCase):
    def test_faces_and_price(self):
        row = producto(precio="50.00")
        layout = Layout("fml-v2")
        root = ElementTree.fromstring(svg(row, layout))
        self.assertEqual((root.get("width"), root.get("height")), ("63.4mm", "15.5mm"))
        fields = {node.text: node.attrib for node in root.findall("{*}text")}
        self.assertEqual(fields["UNISEX"]["font-weight"], "700")
        self.assertEqual(fields["DEMO"]["y"], fields["S/50"]["y"])
        self.assertLess(int(fields["DEMO"]["x"]), int(fields["S/50"]["x"]))
        self.assertLess(int(fields["FML - LA MOLINA"]["y"]), 36)
        self.assertGreater(int(fields["00000007"]["y"]), 80)
        for face, box in [("product", "254 0 253 124"), ("barcode", "0 0 254 124")]:
            self.assertEqual(ElementTree.fromstring(svg(row, layout, face)).get("viewBox"), box)
        self.assertIn("S/12.50", svg(producto(), layout))
        self.assertEqual(svg(row), svg(row, Layout("v1")))
        self.assertIn("OPTICA DEMO", svg(row))

    def test_calibration_preserves_code128_and_dimensions(self):
        row = producto()
        for layout, dx, dy in [(Layout("fml-v2"), 0, 0), (Layout("fml-v2", 0.5, -0.25), 4, -2)]:
            doc = pdf([(row, 2)], layout)
            commands = zpl(row, 2, layout)
            self.assertEqual(doc.count(b"/MediaBox [0 0 179.716535 43.937008]"), 2)
            self.assertIn(b"^PW507^LL124", commands)
            self.assertIn(b"^FD00000007^FS", commands)
            self.assertIn(b"00000007".hex().encode(), doc)
            expected = [(x - 314 + 37 + dx, w) for x, w in barras(row["codigo"])]
            rects = ElementTree.fromstring(svg(row, layout)).findall("{*}rect")
            self.assertEqual([(int(r.get("x")), int(r.get("width"))) for r in rects], expected)
            for x, w in expected:
                self.assertIn(f"{x} {44 - dy} {w} 44 re f".encode(), doc)
                self.assertIn(f"^FO{x},{36 + dy}^GB{w},44".encode(), commands)

    def test_no_clipping_or_silent_truncation(self):
        for row, layout in [
            (producto(), Layout("fml-v2", 0, -4)),
            (producto(), Layout("v1", 20, 0)),
            (producto(modelo="A" * 35), Layout("fml-v2")),
        ]:
            for render in (svg, lambda r, l: pdf([(r, 1)], l), lambda r, l: zpl(r, 1, l)):
                with self.assertRaises(LabelValidationError):
                    render(row, layout)
