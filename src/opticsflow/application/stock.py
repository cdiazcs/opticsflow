from uuid import uuid4

from ..domain.inventory import Kind, balance


def post(repo, code, previous, delta, reason, initial=False):
    if not delta:
        return None
    kind = (
        Kind.INITIAL_STOCK if initial else Kind.ADJUSTMENT_IN if delta > 0 else Kind.ADJUSTMENT_OUT
    )
    return repo.append_movement(
        dict(
            codigo=code,
            quantity=abs(delta),
            kind=kind.value,
            reason=reason,
            request_key=str(uuid4()),
            balance=balance(previous, kind, abs(delta), reason),
        )
    )["id"]
