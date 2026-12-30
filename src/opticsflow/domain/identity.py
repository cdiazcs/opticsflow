import json
from collections.abc import Mapping

from .products import clean

CAMPOS_VARIANTE = ("marca", "modelo", "color", "talla")


def identidad(row: Mapping[str, str]) -> tuple[str, ...]:
    return tuple(clean(row[k]).replace(" ", "") for k in CAMPOS_VARIANTE)


def clave_variante(row: Mapping[str, str]) -> str:
    return json.dumps(identidad(row), separators=(",", ":"))
