"""Datos independientes de archivos y bases comerciales."""


def producto(**cambios):
    return dict(
        codigo="00000007", categoria="UNISEX", marca="DEMO", modelo="M1",
        color="AZUL", talla="52", precio="12.50", copias="1",
    ) | cambios
