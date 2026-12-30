from ..domain.exceptions import InvalidProductError
from ..domain.identity import identidad
from ..domain.products import validar


def preseleccionar(rows: object) -> list[bool]:
    """Marcar solo la primera fila válida por código y variante dentro de la hoja."""
    if not isinstance(rows, list) or len(rows) > 10000:
        raise InvalidProductError("Se esperaba una hoja de hasta 10000 filas.")
    codigos, variantes = set(), set()
    seleccion = []
    for row in rows:
        try:
            r = validar(row)
        except InvalidProductError:
            seleccion.append(False)
            continue
        clave = identidad(r)
        incluir = r["codigo"] not in codigos and clave not in variantes
        seleccion.append(incluir)
        if incluir:
            codigos.add(r["codigo"])
            variantes.add(clave)
    return seleccion
