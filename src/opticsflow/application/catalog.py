"""Casos de uso del catálogo que admite desactivación y restauración."""

from ..domain.exceptions import (
    DuplicateProductError,
    ProductNotFoundError,
    ProductStateError,
    VariantConflictError,
)
from ..domain.identity import clave_variante
from ..domain.products import Product, validar, validar_codigo
from ..domain.sales import cents
from .ports import ManagedRepository, ProductRepository
from .stock import post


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
        codigo = ficha["codigo"]
        if "unit_cost" in datos:
            raw = datos["unit_cost"]
            repo.set_cost(codigo, None if raw is None or not str(raw).strip() else cents(raw))
        if code is None:
            post(repo, codigo, None, datos.get("initial_quantity", 0), "Alta manual", True)
        elif "physical_quantity" in datos:
            previous = (repo.movement(code) or {}).get("balance", 0)
            if datos.get("expected_stock") != previous:
                raise ProductStateError("El saldo cambió. Actualiza la ficha.")
            post(
                repo,
                code,
                previous,
                datos["physical_quantity"] - previous,
                datos.get("reason", "").strip(),
            )
        return repo.enrich([obtener(repo, codigo)])[0]


def cambiar_estado(repo: ManagedRepository, code: str, active: bool) -> Product:
    return manage(repo, [code], "restore" if active else "archive")[0]


def manage(repo: ManagedRepository, codes: list[str], action: str):
    results = []
    with repo.transaction():
        for code in sorted(set(codes)):
            row = obtener(repo, code)
            if action != "restore" and (repo.movement(code) or {}).get("balance"):
                raise ProductStateError("Regulariza el stock antes de archivar o eliminar.")
            if action == "purge":
                repo.purge(code)
                continue
            active = action == "restore"
            if bool(row["active"]) == active:
                raise ProductStateError()
            repo.set_active(code, active)
            results.append(obtener(repo, code))
    return results
