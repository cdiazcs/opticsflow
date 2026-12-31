"""Campos UBL de línea comunes al comparador histórico y la API."""


def line_fields(node):
    return (
        node.find("InvoicedQuantity"),
        node.find("LineExtensionAmount"),
        node.findtext("Item/SellersItemIdentification/ID") or "",
        [child.text or "" for child in node.findall("Item/Description")],
    )
