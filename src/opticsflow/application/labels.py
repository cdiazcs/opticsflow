from ..domain.exceptions import ProductNotFoundError, ProductStateError
from ..domain.products import MAX_COPIAS, Product, validar_codigo
from .ports import ManagedRepository, ProductRepository


def preparar_activos(repo: ManagedRepository, seleccion: dict):
    for code in seleccion:
        validar_codigo(code)
    rows = repo.candidates(list(seleccion), [])
    por_codigo = {row["codigo"]: row for row in rows}
    for code in seleccion:
        if code not in por_codigo:
            raise ProductNotFoundError()
        if not por_codigo[code]["active"]:
            raise ProductStateError()
    return _lote(por_codigo.get, seleccion)


def preparar(repo: ProductRepository, seleccion: object) -> list[tuple[Product, int]]:
    return _lote(repo.get, seleccion)


def _lote(get, seleccion):
    if not isinstance(seleccion, dict):
        raise ValueError("Selección inválida.")
    items = []
    for code, n in seleccion.items():
        row = get(code)
        if not row or type(n) != int or n < 1:
            raise ValueError("Selección inválida.")
        items.append((row, n))
    if not 1 <= sum(n for _, n in items) <= MAX_COPIAS:
        raise ValueError(f"Selecciona de 1 a {MAX_COPIAS} etiquetas por lote.")
    return items
