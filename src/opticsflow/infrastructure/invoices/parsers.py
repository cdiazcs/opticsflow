"""Extracción local limitada. El documento nunca se confirma desde el parser."""

import re
import subprocess
from collections import defaultdict
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Protocol

from defusedxml import ElementTree as ET
from defusedxml.common import DefusedXmlException
from PIL import Image, ImageFilter, ImageOps

from ...domain.purchases import InvoiceError
from .text import parse_text
from .ubl import line_fields


class InvoiceParser(Protocol):
    def parse(self, raw: bytes) -> dict: ...


class XML:
    def parse(self, raw):
        try:
            root = ET.fromstring(raw, forbid_dtd=True)
        except (ET.ParseError, DefusedXmlException, LookupError, ValueError) as exc:
            raise InvoiceError("XML inválido o con declaraciones no admitidas.") from exc
        if root.tag not in (
            "Invoice",
            "{urn:oasis:names:specification:ubl:schema:xsd:Invoice-2}Invoice",
        ):
            raise InvoiceError("Se requiere una factura Invoice UBL.")
        for node in root.iter():
            if node.tag.startswith("{") and not node.tag.startswith(
                (
                    "{urn:oasis:names:specification:ubl:schema:xsd:Invoice-2}",
                    "{urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2}",
                    "{urn:oasis:names:specification:ubl:schema:xsd:CommonAggregateComponents-2}",
                )
            ):
                continue
            node.tag = node.tag.split("}")[-1]

        def get(node, path):
            return (node.findtext(path) or "").strip()

        def party(role):
            prefix = "Accounting" + role + "Party/"
            return {
                "ruc": get(root, prefix + "Party/PartyIdentification/ID")
                or get(root, prefix + "CustomerAssignedAccountID"),
                "name": get(root, prefix + "Party/PartyLegalEntity/RegistrationName")
                or get(root, prefix + "Party/PartyName/Name"),
            }

        def discount(node):
            return next(
                (
                    get(x, "Amount")
                    for x in node.findall("AllowanceCharge")
                    if get(x, "ChargeIndicator") in ("false", "0")
                ),
                "",
            )

        series, _, number = get(root, "ID").partition("-")
        currency = get(root, "DocumentCurrencyCode")
        items = []
        warnings = []
        if any(x.get("currencyID", currency) != currency for x in root.iter()):
            raise InvoiceError("El XML contiene importes en monedas distintas.")
        for i, line in enumerate(root.findall("InvoiceLine"), 1):
            qty, base, code, descriptions = line_fields(line)
            description = " ".join(t.strip() for t in descriptions)
            props = {
                get(prop, "Name").upper(): get(prop, "Value")
                for prop in line.findall("Item/AdditionalItemProperty")
            }
            gross_unit = next(
                (
                    get(rate, "PriceAmount")
                    for rate in line.findall("PricingReference/AlternativeConditionPrice")
                    if get(rate, "PriceTypeCode") == "01"
                ),
                "",
            )
            if qty is None or qty.get("unitCode", "") not in ("NIU", "C62", "EA", "H87"):
                warnings.append(f"Línea {i}. Verifica la unidad de medida.")
            items.append(
                dict(
                    sku=code,
                    description=description,
                    brand=get(line, "Item/BrandName"),
                    model=get(line, "Item/ModelName"),
                    quantity=get(line, "InvoicedQuantity"),
                    cost=get(line, "Price/PriceAmount"),
                    basis="net",
                    unit_gross=gross_unit,
                    color=props.get("COLOR", ""),
                    size=props.get("CALIBRE", props.get("TALLA", "")),
                    material=props.get("MATERIAL", ""),
                    base=(base.text or "").strip() if base is not None else "",
                    tax=get(line, "TaxTotal/TaxAmount"),
                    discount=discount(line),
                    line=get(line, "ID") or str(i),
                )
            )
        if not items:
            raise InvoiceError("El XML no contiene líneas de compra.")
        if any(len(n.findall("TaxTotal")) > 1 for n in [root, *root.findall("InvoiceLine")]):
            warnings.append("Varios bloques de impuestos. Verifica los importes y el IGV.")
        if any(len(n.findall("AllowanceCharge")) > 1 for n in [root, *root.findall("InvoiceLine")]):
            warnings.append("Se detectaron varios ajustes. Revisa y consolida los descuentos.")
        return dict(
            source="XML",
            supplier=party("Supplier"),
            customer=party("Customer"),
            series=series,
            number=number,
            doc_type=get(root, "InvoiceTypeCode"),
            issued=get(root, "IssueDate"),
            due=get(root, "DueDate"),
            currency=currency,
            payment=get(root, "PaymentTerms/PaymentMeansID"),
            discount=discount(root),
            subtotal=get(root, "LegalMonetaryTotal/LineExtensionAmount"),
            tax=get(root, "TaxTotal/TaxAmount"),
            total=get(root, "LegalMonetaryTotal/PayableAmount"),
            items=items,
            warnings=warnings,
        )


def run(args, timeout=15):
    try:
        result = subprocess.run(
            args,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            check=True,
            timeout=timeout,
            env=local_environment(),
        )
    except FileNotFoundError as exc:
        raise InvoiceError(
            "Falta Poppler o Tesseract local. Puedes usar XML o registro manual."
        ) from exc
    except (subprocess.SubprocessError, OSError) as exc:
        raise InvoiceError(
            "No se pudo leer el documento. Comprueba el formato y el idioma spa de OCR."
        ) from exc
    if len(result.stdout) > 2_000_000:
        raise InvoiceError("Demasiado texto extraído.")
    return result.stdout.decode("utf8", errors="replace")


def local_environment():
    import os

    return dict(
        {
            k: os.environ[k]
            for k in ("PATH", "LD_LIBRARY_PATH", "TESSDATA_PREFIX")
            if k in os.environ
        },
        LC_ALL="C",
        OMP_THREAD_LIMIT="1",
    )


def recognize(raw, folder):
    try:
        with Image.open(BytesIO(raw), formats=["PNG", "JPEG", "WEBP"]) as image:
            if image.width * image.height > 16000000:
                raise InvoiceError("La fotografía supera 16 megapíxeles.")
            gray = ImageOps.grayscale(ImageOps.exif_transpose(image))
            gray.thumbnail((3000, 3000))
            ImageOps.autocontrast(gray.filter(ImageFilter.MedianFilter(3))).save(
                folder / "scan.png"
            )
    except (OSError, Image.DecompressionBombError, SyntaxError) as exc:
        raise InvoiceError("Fotografía dañada o formato no admitido.") from exc
    tsv = run(
        ["tesseract", str(folder / "scan.png"), "stdout", "-l", "spa", "--psm", "6", "tsv"], 25
    )
    lines = defaultdict(list)
    scores = []
    for line in tsv.splitlines()[1:]:
        fields = line.split("\t", 11)
        if len(fields) == 12 and fields[0] == "5" and fields[11].strip():
            lines[tuple(fields[1:5])].append(fields[11])
            scores.append(float(fields[10]))
    return "\n".join(" ".join(words) for words in lines.values()), round(
        sum(scores) / len(scores), 1
    ) if scores else None


class Photo:
    def parse(self, raw):
        with TemporaryDirectory() as folder:
            text, score = recognize(raw, Path(folder))
            return parse_text([(text, score)], "OCR")


class PDF:
    def parse(self, raw):
        if not raw.startswith(b"%PDF-"):
            raise InvoiceError("PDF inválido.")
        with TemporaryDirectory() as tmp:
            folder = Path(tmp)
            path = folder / "invoice.pdf"
            path.write_bytes(raw)
            match = re.search(r"Pages:\s+(\d+)", run(["pdfinfo", str(path)]))
            if not match or not 1 <= int(match[1]) <= 15:
                raise InvoiceError("Se admiten PDF de 1 a 15 páginas.")
            count = int(match[1])
            pages = run(["pdftotext", "-layout", "-enc", "UTF-8", str(path), "-"]).split("\f")
            output = []
            scans = 0
            for i in range(count):
                text = pages[i] if i < len(pages) else ""
                score = None
                if len(text.strip()) < 32 or not re.search(r"\d[.,]\d{2}", text):
                    scans += 1
                    if scans > 5:
                        raise InvoiceError(
                            "Divide el archivo en un máximo de cinco páginas escaneadas."
                        )
                    run(
                        [
                            "pdftoppm",
                            "-f",
                            str(i + 1),
                            "-singlefile",
                            "-scale-to",
                            "2700",
                            "-png",
                            str(path),
                            str(folder / "page"),
                        ]
                    )
                    text, score = recognize((folder / "page.png").read_bytes(), folder)
                output.append((text, score))
            return parse_text(output, "OCR" if scans else "PDF")


STRATEGIES: dict[str, InvoiceParser] = {
    ".xml": XML(),
    ".pdf": PDF(),
    **{k: Photo() for k in (".jpg", ".jpeg", ".png", ".webp")},
}


def preview(name, raw):
    parser = STRATEGIES.get(Path(name).suffix.lower())
    if not parser:
        raise InvoiceError("Selecciona XML, PDF, JPG, PNG o WEBP.")
    result = parser.parse(raw)
    if len(result["items"]) > 300:
        raise InvoiceError("El documento supera las 300 líneas.")
    return result
