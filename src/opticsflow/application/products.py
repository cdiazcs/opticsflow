from collections.abc import Callable

from ..domain.exceptions import DuplicateProductError, InvalidProductError, VariantConflictError
from ..domain.identity import clave_variante
from ..domain.products import FIELDS, Product, validar
from .ports import ProductRepository


def misma_ficha(anterior: Product, nueva: Product) -> bool:
    """Una reimportación puede sugerir otra cantidad de copias."""
    return all(anterior[k] == nueva[k] for k in FIELDS if k != "copias")


def registrar(repo: ProductRepository, rows: object) -> int:
    if not isinstance(rows, (list, tuple)) or not 1 <= len(rows) <= 5000:
        raise InvalidProductError("Selecciona de 1 a 5000 filas.")
    added = 0
    with repo.transaction():
        for i, row in enumerate(rows, 1):
            try:
                r = validar(row)
            except InvalidProductError as error:
                raise InvalidProductError(f"Fila seleccionada {i}: {error}") from error
            key = clave_variante(r)
            old = repo.matches(r["codigo"], key)
            if old:
                if len(old) == 1 and misma_ficha(old[0], r):
                    continue
                mismo = next((x for x in old if x["codigo"] == r["codigo"]), None)
                conflicto = mismo or old[0]
                tipo = DuplicateProductError if mismo else VariantConflictError
                raise tipo(f"Fila seleccionada {i}: Conflicto con {conflicto['codigo']} · "
                           f"{conflicto['marca']} {conflicto['modelo']}. Verifica variante, categoría y precio.")
            repo.insert(r, key)
            added += 1
    return added


def consultar(repo: ProductRepository, aviso: Callable[[Product], str] | None = None) -> list[Product]:
    filas = repo.list_all()
    if aviso is None:
        return filas
    return [dict(fila, aviso=aviso(fila)) for fila in filas]
