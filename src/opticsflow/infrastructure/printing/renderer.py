"""Original v1. Coordenadas en puntos de la LK-B24, 8 por mm."""

from html import escape
import unicodedata
from ...domain.exceptions import LabelValidationError
from ...domain.products import validar_codigo
from .templates import Face, Layout


def _ascii_zpl(texto):
    return "".join(c for c in unicodedata.normalize("NFKD", texto) if not unicodedata.combining(c))


def textos(r, formato="pdf"):
    lineas = []
    problemas = []
    for i, campo in enumerate(("categoria", "marca", "modelo", "precio")):
        s = r[campo] or ""
        if campo == "precio":
            s = "S/ " + s
        size = min(19 if i == 0 else 18, int(252 / (0.6 * len(s)))) if s else 0
        if size < 11:
            problemas.append(f"{campo} (no cabe en la plantilla)")
        if formato == "zpl":
            ascii_texto = _ascii_zpl(s)
            if (
                not ascii_texto.isascii()
                or not ascii_texto.strip()
                or any(c in ascii_texto for c in "^~")
            ):
                problemas.append(f"{campo} (incompatible con ZPL)")
        elif formato == "pdf":
            try:
                s.encode("cp1252")
            except UnicodeEncodeError:
                problemas.append(f"{campo} (incompatible con la fuente PDF)")
        lineas.append((22, 27 + i * 24, size, s, i == 0))
    if problemas:
        raise LabelValidationError(f"{r['codigo']} · " + ", ".join(problemas))
    return lineas + [(302, 27, 19, "OPTICA DEMO", False), (347, 105, 19, r["codigo"], False)]


def validar_etiqueta(r, formato="pdf"):
    validar_codigo(r["codigo"])
    textos(r, formato)


def aviso_impresion(r):
    avisos = []
    for formato in ("pdf", "zpl"):
        try:
            validar_etiqueta(r, formato)
        except LabelValidationError as error:
            avisos.append(f"{formato.upper()} · {error}")
    return " / ".join(avisos)


def svg(r, layout=Layout(), face: Face = "full"):
    physical = (
        'width="63.4mm" height="15.5mm" ' if face == "full" and layout.template != "v1" else ""
    )
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" {physical}viewBox="{layout.view(face)}" font-family="Courier New,monospace">'
    ]
    for x, y, z, t, b in layout.lines(r, textos(r, "svg")):
        parts.append(
            f'<text x="{x}" y="{y}" font-size="{z}" font-weight="{700 if b else 400}">{escape(t)}</text>'
        )
    parts.extend(
        f'<rect x="{x}" y="{y}" width="{w}" height="{h}"/>'
        for x, y, w, h in layout.bars(r["codigo"])
    )
    return "".join(parts) + "</svg>"


def zpl(r, n, layout=Layout()):
    out = ["^XA^PW507^LL124^LH0,0"]
    for x, y, z, s, b in layout.lines(r, textos(r, "zpl")):
        s = _ascii_zpl(s)
        width = min(z, 245 // len(s)) if layout.template == "v1" else round(z * 0.72)
        out.append(f"^FO{x},{y - z + 2}^A0N,{z},{width}^FD{s}^FS")
        if b and layout.template != "v1":
            out.append(f"^FO{x + 1},{y - z + 2}^A0N,{z},{width}^FD{s}^FS")
    for x, y, w, h in layout.bars(r["codigo"]):
        out.append(f"^FO{x},{y}^GB{w},{h},{w},B,0^FS")
    return ("\n".join(out) + f"\n^PQ{n}^XZ\n").encode("ascii")


def pdf(items, layout=Layout()):
    # Un contenido vectorial por variante, una página por copia.
    objects = [
        b"",
        "",
        "<< /Type /Font /Subtype /Type1 /BaseFont /Courier /Encoding /WinAnsiEncoding >>",
        "<< /Type /Font /Subtype /Type1 /BaseFont /Courier-Bold /Encoding /WinAnsiEncoding >>",
    ]
    pages = []
    for r, n in items:
        cmds = ["q .354330709 0 0 .354330709 0 0 cm"]
        for x, y, z, s, b in layout.lines(r, textos(r)):
            h = s.encode("cp1252").hex()
            cmds.append(f"BT /F{int(b)} {z} Tf {x} {124 - y} Td <{h}> Tj ET")
        cmds.extend(f"{x} {124 - y - h} {w} {h} re f" for x, y, w, h in layout.bars(r["codigo"]))
        stream = "\n".join(cmds) + "\nQ\n"
        objects.append(f"<< /Length {len(stream)} >>\nstream\n{stream}endstream")
        ref = len(objects)
        for _ in range(n):
            objects.append(
                f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 179.716535 43.937008] /Resources << /Font << /F0 3 0 R /F1 4 0 R >> >> /Contents {ref} 0 R >>"
            )
            pages.append(f"{len(objects)} 0 R")
    objects[0] = "<< /Type /Catalog /Pages 2 0 R >>"
    objects[1] = f"<< /Type /Pages /Count {len(pages)} /Kids [{' '.join(pages)}] >>"
    buf = bytearray(b"%PDF-1.4\n")
    offsets = ["0000000000 65535 f "]
    for i, obj in enumerate(objects, 1):
        offsets.append(f"{len(buf):010} 00000 n ")
        buf.extend(f"{i} 0 obj\n{obj}\nendobj\n".encode())
    start = len(buf)
    buf.extend(
        (
            "xref\n0 "
            + str(len(offsets))
            + "\n"
            + "\n".join(offsets)
            + f"\ntrailer\n<< /Size {len(offsets)} /Root 1 0 R >>\nstartxref\n{start}\n%%EOF\n"
        ).encode()
    )
    return bytes(buf)
