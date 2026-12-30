"""Casos de uso del catálogo que admite desactivación y restauración."""
from ..domain.exceptions import (DuplicateProductError, ProductNotFoundError,
                                 ProductStateError, VariantConflictError)
from ..domain.identity import clave_variante
from ..domain.products import Product, validar, validar_codigo
from .ports import ManagedRepository, ProductRepository


def obtener(repo: ProductRepository, code: str, *, active_only=False) -> Product:
    validar_codigo(code)
    row = repo.get(code)
    if row is None:
        raise ProductNotFoundError()
    if active_only and not row["active"]:
        raise ProductStateError()
    return row


def guardar_ficha(repo: ManagedRepository, datos: dict, code: str | None = None) -> Product:
    with repo.transaction():
        if code is not None:
            anterior = obtener(repo, code, active_only=True)
            datos = anterior | datos | {"codigo": code}
        ficha = validar(datos)
        key = clave_variante(ficha)
        for old in repo.matches(ficha["codigo"], key):
            if old["codigo"] == code:
                continue
            if old["codigo"] == ficha["codigo"]:
                raise DuplicateProductError()
            raise VariantConflictError()
        if code is None:
            repo.insert(ficha, key)
        else:
            repo.update(ficha, key)
        return obtener(repo, ficha["codigo"])


def cambiar_estado(repo: ManagedRepository, code: str, active: bool) -> Product:
    with repo.transaction():
        row = obtener(repo, code)
        if bool(row["active"]) == active:
            raise ProductStateError()
        # Los dos índices únicos siguen reservados durante la baja.
        repo.set_active(code, active)
        return obtener(repo, code)
