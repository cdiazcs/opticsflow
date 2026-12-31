import shutil
import unittest
from io import BytesIO

from PIL import Image, ImageDraw, ImageFont

from src.opticsflow.application.invoice_matching import match
from src.opticsflow.domain.purchases import InvoiceError
from src.opticsflow.infrastructure.invoices.parsers import preview
from src.opticsflow.infrastructure.invoices.text import parse_text


def digital(pages):
    objects = [
        "<< /Type /Catalog /Pages 2 0 R >>",
        f"<< /Type /Pages /Count {len(pages)} /Kids ["
        + " ".join(f"{4 + 2 * i} 0 R" for i in range(len(pages)))
        + "] >>",
        "<< /Type /Font /Subtype /Type1 /BaseFont /Courier >>",
    ]
    for page in pages:
        stream = (
            "BT /F 11 Tf 20 780 Td 17 TL " + " ".join(f"({line}) Tj T*" for line in page) + " ET"
        )
        objects.extend(
            [
                "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 620 820] /Resources << /Font << /F 3 0 R >> >> /Contents "
                + str(len(objects) + 2)
                + " 0 R >>",
                f"<< /Length {len(stream)} >>\nstream\n{stream}\nendstream",
            ]
        )
    pdf = "%PDF-1.4\n"
    offsets = []
    for n, obj in enumerate(objects, 1):
        offsets.append(len(pdf))
        pdf += f"{n} 0 obj\n{obj}\nendobj\n"
    start = len(pdf)
    pdf += f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n"
    pdf += "".join(f"{i:010d} 00000 n \n" for i in offsets)
    return (
        pdf + f"trailer\n<< /Root 1 0 R /Size {len(objects) + 1} >>\nstartxref\n{start}\n%%EOF"
    ).encode()


class Processing(unittest.TestCase):
    @unittest.skipUnless(shutil.which("pdftotext"), "Falta Poppler")
    def test_multipage(self):
        header = "CANTIDAD UNIDAD CODIGO DESCRIPCION PRECIO UNITARIO SUBTOTAL"
        lines = [
            f"{3 if i == 0 else 1} UND DM{i} MONTURA DEMO 11.80 {30 if i == 0 else 10},00"
            for i in range(10)
        ]
        doc = digital(
            [
                ["RUC 00000000001", "FACTURA ZZ01-123", "FECHA 03/02/2026", header, *lines[:5]],
                [header, *lines[5:], "SUBTOTAL 120.00", "IGV 21.60", "TOTAL S/ 141.60"],
            ]
        )
        result = preview("demo.pdf", doc)
        self.assertEqual((result["issued"], result["total"]), ("2026-02-03", "141.60"))
        self.assertEqual(sum(int(i["quantity"]) for i in result["items"]), 12)
        self.assertEqual(len(result["items"]), 10)
        self.assertEqual(result["items"][-1]["page"], 2)
        self.assertEqual(result["items"][0]["basis"], "gross")
        with self.assertRaises(InvoiceError):
            preview("big.pdf", digital([lines] * 16))

    def test_optical_layout(self):
        text = "CANTIDAD UNIDAD MARCA MODELO COLOR CALIBRE PRECIO DESCUENTO IMPORTE\n28 UND LUZ  LX 450 002 52 10,00 0 280,00"
        item = parse_text([(text, 85)], "OCR")["items"][0]
        self.assertEqual(
            (item["brand"], item["model"], item["color"], item["size"]),
            ("LUZ", "LX 450", "002", "52"),
        )

    def test_invalid(self):
        for ext, raw in [
            ("pdf", b"bad"),
            ("xml", b"<!DOCTYPE Invoice><Invoice/>"),
            ("png", b"bad"),
            ("exe", b"x"),
        ]:
            with self.assertRaises(InvoiceError):
                preview("demo." + ext, raw)

    def test_normalization(self):
        products = [dict(codigo="00000001", marca="LUZ", modelo="M 50", color="001", talla="52")]
        item = dict(
            internal="", brand="LUZ", model="M 50", color="001", size="52", sku="", description=""
        )
        result = match(
            products, [], [item, dict(item, model="M-50"), dict(item, internal="00000001")]
        )
        self.assertEqual(
            [r["status"] for r in result], ["EXACT_MATCH", "POSSIBLE_MATCH", "EXACT_MATCH"]
        )

    @unittest.skipUnless(shutil.which("tesseract"), "Falta Tesseract spa")
    def test_local_ocr(self):
        image = Image.new("RGB", (1550, 400), "white")
        font = ImageFont.truetype("DejaVuSans.ttf", 38)
        ImageDraw.Draw(image).multiline_text(
            (45, 40),
            "FACTURA DEMO\nTOTAL S/ 280.00\n28 UND LUZ  MX 420 002 52 10.00 0 280.00",
            fill="black",
            font=font,
            spacing=30,
        )
        for fmt in ("PNG", "JPEG", "WEBP", "PDF"):
            buf = BytesIO()
            image.save(buf, format=fmt)
            data = preview("demo." + fmt.lower(), buf.getvalue())
            self.assertEqual(data["source"], "OCR")
            self.assertIn("280", data["pages"][0]["text"])
            self.assertIsNotNone(data["pages"][0]["confidence"])


class SQLiteUpgrade(unittest.TestCase):
    def test_preserve_previous_inventory(self):
        import sqlite3
        from contextlib import closing
        from pathlib import Path
        from tempfile import TemporaryDirectory

        from src.opticsflow.infrastructure.database.api_catalog import (
            initialize,
            migrate_api,
        )

        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "previous.sqlite"
            with closing(sqlite3.connect(path)) as db:
                migrate_api(db)
                with db:
                    db.execute("ALTER TABLE productos ADD COLUMN print_issue INTEGER")
                    db.execute("CREATE TABLE inventory_schema(version INTEGER PRIMARY KEY)")
                    db.execute("INSERT INTO inventory_schema VALUES(1)")
                    db.execute("INSERT INTO productos(codigo,variante) VALUES('00000001','demo')")
                    db.execute("""CREATE TABLE movimientos(id INTEGER PRIMARY KEY,codigo TEXT,kind TEXT,
                        quantity INTEGER,balance INTEGER,reason TEXT,request_key TEXT,created_at TEXT)""")
                    db.execute("CREATE INDEX ix_mov_code_id ON movimientos(codigo,id)")
                    db.execute("""INSERT INTO movimientos VALUES
                        (4,'00000001','INITIAL_STOCK',7,7,'demo','test','2026-01-02')""")
            initialize(path)
            initialize(path)
            with closing(sqlite3.connect(path)) as db:
                self.assertEqual(
                    db.execute("SELECT id,balance FROM movimientos").fetchall(), [(4, 7)]
                )
                self.assertEqual(
                    db.execute("SELECT MAX(version) FROM inventory_schema").fetchone(), (2,)
                )
