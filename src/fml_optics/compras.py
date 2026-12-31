import tempfile
import webbrowser
from pathlib import Path
from decimal import Decimal as D
from html import escape
from collections import Counter
from defusedxml import ElementTree as ET
from openpyxl import load_workbook

if __package__ == "src.fml_optics":
    from src.opticsflow.infrastructure.invoices.ubl import line_fields
else:
    from opticsflow.infrastructure.invoices.ubl import line_fields


def clave(valor):
    return " ".join(str(valor if valor is not None else "").upper().split())


def numero(valor):
    n = D(str(valor))
    if not n.is_finite() or n < 0:
        raise ValueError(f"Valor inválido {valor}")
    return n


def lote(path):
    libro = load_workbook(path, read_only=True, data_only=True)
    try:
        filas = libro.active.iter_rows(values_only=True, max_col=13)
        nombres = list(map(clave, next(filas)))
        columnas = [
            nombres.index(x)
            for x in "CODIGO MODELO CARACTERISTICA STOCK COMPRA".split()
        ]
        datos = []
        vistos = set()
        for i, fila in enumerate(filas, 2):
            if all(v is None or v == "" for v in fila):
                continue
            c, m, color, q, p = [fila[j] for j in columnas]
            if (
                not clave(c).isascii()
                or not clave(c).isdigit()
                or len(clave(c)) != 8
                or clave(c) in vistos
                or not clave(m)
            ):
                raise ValueError(
                    f"Fila {i}: revise código de ocho dígitos, duplicados y modelo."
                )
            vistos.add(clave(c))
            q = numero(q)
            if not q or q != int(q):
                raise ValueError(f"Fila {i}: revise STOCK.")
            datos.append((clave(c), clave(m), clave(color), q, numero(p)))
        if not datos:
            raise ValueError("Lote vacío")
        return datos
    finally:
        libro.close()


def leer_xml(path):
    raiz = ET.parse(path).getroot()
    for nodo in raiz.iter():
        nodo.tag = nodo.tag.split("}")[-1]
    if raiz.tag != "Invoice" or clave(raiz.findtext("DocumentCurrencyCode")) != "PEN":
        raise ValueError("Se requiere un XML Invoice en PEN. No se convierten monedas.")
    lineas = []
    for x in raiz.findall("InvoiceLine"):
        qty, total, reference, descriptions = line_fields(x)
        if qty is None:
            raise ValueError("Falta cantidad en una línea.")
        q = numero(qty.text)
        if not q:
            raise ValueError("Revisar línea de cantidad cero.")
        if total is None or total.get("currencyID", "PEN") != "PEN":
            raise ValueError("Revisar importe neto de línea o moneda.")
        sku = clave(reference)
        descripcion = clave(descriptions[0] if descriptions else "")
        lineas.append(
            (sku, descripcion, q, numero(total.text), qty.get("unitCode", ""))
        )
    if not lineas:
        raise ValueError("El XML no contiene líneas InvoiceLine.")
    return raiz.findtext("ID") or "Sin número", lineas


def comparar(datos, lineas, precios=False):
    modelos = {d[1] for d in datos}

    def candidatos(sku, desc):
        return {s for s in (sku, desc) if s in modelos}

    grupos = [candidatos(s, d) for s, d, *_ in lineas]
    rep = Counter(m for g in grupos for m in g)
    usados = set()
    salida = []
    for (sku, desc, q, total, u), g in zip(lineas, grupos):
        posibles = [d for d in datos if d[1] in g]
        codigos = " · ".join(c + " " + color for c, m, color, _, _ in posibles)
        estado = []
        cant = importe = ""
        if not posibles:
            estado.append("Sin modelo exacto")
        elif len(posibles) > 1 or any(rep[m] > 1 for m in g):
            estado.append("Variante o línea ambigua")
        else:
            c, m, color, cant, p = posibles[0]
            usados.add(c)
            if u not in ("NIU", "C62", "EA", "H87"):
                estado.append("Revisar unidad")
            if cant != q:
                estado.append("Cantidad distinta")
            if precios:
                importe = p * q
                if abs(total - importe) > D("0.01"):
                    estado.append("Costo distinto")
        salida.append(
            (
                " / ".join(dict.fromkeys(filter(None, [sku, desc])))
                or "Sin referencia",
                codigos,
                q,
                cant,
                total,
                importe,
                ", ".join(estado) or "Coincide",
            )
        )
    for c, m, color, q, p in datos:
        if c not in usados:
            salida.append(
                (
                    m,
                    c + " " + color,
                    "",
                    q,
                    "",
                    "",
                    "Excel pendiente" if m in rep else "Excel sin vínculo",
                )
            )
    return salida


def ejecutar(archivo, xml, precios=False):
    datos = lote(archivo)
    if xml == "--demo":
        titulo = "SIMULACIÓN basada en el Excel · Sin factura real"
        lineas = [(m, "", q, q * p, "NIU") for c, m, color, q, p in datos]
        precios = True
    else:
        titulo, lineas = leer_xml(xml)
    filas = comparar(datos, lineas, precios)
    ok = sum(r[-1] == "Coincide" for r in filas)
    modo = (
        "Compara COMPRA con el neto de línea para la cantidad facturada, con tolerancia de S/ 0.01."
        if precios
        else "Costos sin comparar. Solo se revisan modelo exacto, unidad y cantidad."
    )
    contenido = (
        f"""<!doctype html><meta charset="utf-8"><title>FML | Revisión</title>
<style>body{{font:15px system-ui;color:#163345;margin:4%}}table{{border-collapse:collapse;width:100%}}td,th{{padding:9px;text-align:left;border-bottom:1px solid #ddd}}th{{background:#143748;color:white;position:sticky;top:0}}.alerta{{background:#fff2d9}}h2{{color:#08796c}}</style>
<h1>FML · {escape(titulo)}</h1><h2>{ok} de {len(lineas)} líneas coinciden · {len(lineas) - ok} por revisar</h2>
<p>{len(datos)} códigos en Excel · {sum(r[3] for r in datos)} unidades · {len(filas) - len(lineas)} códigos sin asignar</p>
<p>{modo} El importe esperado usa la cantidad de la factura. Los códigos pendientes pueden corresponder a las mismas líneas ambiguas. No sumes ambos grupos.</p>
<p>Comparación preliminar por referencia exacta del proveedor o descripción completa igual al modelo. Verifica las variantes y la recepción física. Este informe no valida impuestos ni actualiza FML.</p>
<table><thead><tr>"""
        + "".join(
            "<th>" + s + "</th>"
            for s in [
                "Referencia",
                "Código y color",
                "Cant. factura",
                "Stock Excel",
                "Neto S/",
                "Esperado S/",
                "Revisión",
            ]
        )
        + "</tr></thead><tbody>"
    )
    for r in sorted(filas, key=lambda r: r[-1] == "Coincide"):
        contenido += (
            ("<tr>" if r[-1] == "Coincide" else '<tr class="alerta">')
            + "".join("<td>" + escape(str(v)) + "</td>" for v in r)
            + "</tr>"
        )
    with tempfile.NamedTemporaryFile(
        mode="w",
        encoding="utf-8",
        dir=Path(archivo).resolve().parent,
        prefix="Revision_FML_",
        suffix=".html",
        delete=False,
    ) as f:
        f.write(contenido + "</tbody></table>")
    return Path(f.name)


def ventana():
    import tkinter as tk
    from tkinter import filedialog as fd, messagebox as msg

    w = tk.Tk()
    w.title("FML Ópticas | Compras")
    w.geometry("530x290")
    neto = tk.BooleanVar()

    def iniciar(demo):
        archivo = fd.askopenfilename(
            title="Selecciona el Excel de un solo lote", filetypes=[("Excel", "*.xlsx")]
        )
        if not archivo:
            return
        xml = (
            "--demo"
            if demo
            else fd.askopenfilename(
                title="Factura electrónica en soles", filetypes=[("XML", "*.xml")]
            )
        )
        if not xml:
            return
        try:
            ruta = ejecutar(archivo, xml, neto.get())
            webbrowser.open(ruta.as_uri())
            msg.showinfo("Informe local", str(ruta))
        except Exception as e:
            msg.showerror("Revisa los archivos", str(e))

    tk.Label(w, text="Conciliar una compra", font=("Arial", 18, "bold")).pack(pady=15)
    tk.Label(
        w, text="Selecciona un lote de CompraDirecta y su factura XML en soles."
    ).pack()
    tk.Checkbutton(
        w,
        text="Confirmo que COMPRA es el costo unitario neto sin IGV\ny con los mismos descuentos de línea que el XML",
        variable=neto,
    ).pack(pady=12)
    tk.Button(
        w, text="Comparar Excel y XML", command=lambda: iniciar(False), width=34
    ).pack()
    tk.Button(
        w, text="Simular solo con Excel", command=lambda: iniciar(True), width=34
    ).pack(pady=8)
    tk.Label(
        w, text="El informe HTML se guarda junto al Excel. Los originales se conservan."
    ).pack()
    w.mainloop()
