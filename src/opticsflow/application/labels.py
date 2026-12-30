from ..domain.products import MAX_COPIAS, Product
from .ports import ProductRepository


def preparar(repo: ProductRepository, seleccion: object) -> list[tuple[Product, int]]:
    if not isinstance(seleccion, dict):
        raise ValueError("Selección inválida.")
    items = []
    for code, n in seleccion.items():
        row = repo.get(code)
        if not row or type(n) != int or n < 1:
            raise ValueError("Selección inválida.")
        items.append((row, n))
    if not 1 <= sum(n for _, n in items) <= MAX_COPIAS:
        raise ValueError(f"Selecciona de 1 a {MAX_COPIAS} etiquetas por lote.")
    return items
