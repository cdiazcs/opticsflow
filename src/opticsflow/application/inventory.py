from ..domain.exceptions import ProductStateError
from ..domain.inventory import Kind, balance
from .catalog import obtener
from .ports import ManagedRepository


def record(repo: ManagedRepository, code: str, kind: Kind, quantity: int, reason: str, key: str):
    if kind == Kind.SALE:
        from ..domain.exceptions import InvalidProductError

        raise InvalidProductError("Registra las ventas desde su módulo.")
    if kind == Kind.PURCHASE:
        raise ProductStateError("Registra la entrada desde Compras.")
    data = dict(
        codigo=code, kind=kind.value, quantity=quantity, reason=reason.strip(), request_key=key
    )
    with repo.transaction():
        # Bloquear la variante antes de leer el último saldo y la clave de reintento.
        row = obtener(repo, code)
        prior = repo.movement(code, key)
        if prior:
            if any(prior[k] != v for k, v in data.items()):
                raise ProductStateError("La solicitud ya se usó con otros datos.")
            return prior
        if not row["active"]:
            raise ProductStateError("Restaura la variante antes de mover existencias.")
        last = repo.movement(code)
        if kind == Kind.INITIAL_STOCK and repo.opening(code):
            raise ProductStateError("Ya existe apertura.")
        data["balance"] = balance(last["balance"] if last else None, kind, quantity, reason)
        return repo.append_movement(data)
