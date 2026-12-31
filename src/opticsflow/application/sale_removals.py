from ..domain.sales import SaleConflict
from ..domain.inventory import Kind
from .sales import get, move, now, signature


def remove(repo, uid, reason=""):
    with repo.transaction():
        sale = get(repo,uid,True)
        if repo.sale_removed(uid):
            return dict(removed=True)
        movements=[]
        for pid, qty in sorted(repo.sale_stock(uid).items()):
            code=next((i["code"] for i in sale["items"] if i["product_id"]==pid),None)
            row=repo.get(code) if code else None
            if not row or row["product_id"]!=pid:
                raise SaleConflict("La identidad original fue retirada. Concilia la devolución sin asignarla a otro producto.")
            movements.append(move(repo,code,qty,Kind.RETURN_IN,uid))
        repo.remove_sale(dict(sale_id=uid,created=now(),reason=reason.strip(),
                              snapshot=signature(sale),movements=signature(movements)))
        return dict(removed=True)
