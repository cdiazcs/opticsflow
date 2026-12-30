from typing import ContextManager, Protocol

from ..domain.products import Product


class RepositoryError(Exception):
    """El almacenamiento no pudo completar la operación."""


class ProductRepository(Protocol):
    def transaction(self) -> ContextManager[None]:
        """Confirmar el lote al salir o revertirlo si se propaga una excepción."""
        ...

    def matches(self, codigo: str, variante: str) -> list[Product]: ...
    def insert(self, producto: Product, variante: str) -> None: ...
    def get(self, codigo: str) -> Product | None: ...
    def list_all(self) -> list[Product]: ...
