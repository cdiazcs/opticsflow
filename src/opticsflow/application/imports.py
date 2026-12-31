from collections import Counter

from ..domain.exceptions import InvalidProductError, VariantConflictError
from ..domain.identity import clave_variante, identidad
from ..domain.products import validar
from .opening import record_catalog_batch
from .ports import ManagedRepository
from .products import misma_ficha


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


def analizar(repo: ManagedRepository, rows: list[dict], *, confirmar=False) -> dict:
    """Conservar la procedencia y comparar con la base y el lote en una transacción."""
    preparados = []
    for item in rows:
        try:
            ficha = validar(item["product"])
            preparados.append((item, ficha, clave_variante(ficha)))
        except InvalidProductError:
            if confirmar:
                raise
            preparados.append((item, None, None))

    salida, nuevos = [], []
    cuenta = Counter()
    codes = [p["codigo"] for _, p, _ in preparados if p]
    keys = [k for _, _, k in preparados if k]
    with repo.transaction() if confirmar else repo.snapshot():
        existentes = repo.candidates(codes, keys)
        por_codigo = {p["codigo"]: p for p in existentes}
        por_variante = {p["variante"]: p for p in existentes}
        for item, ficha, clave in preparados:
            if ficha is None:
                estado = "incomplete"
            else:
                codigo = ficha["codigo"]
                previa = por_codigo.get(codigo) or por_variante.get(clave)
                if not previa:
                    estado = "new"
                    por_codigo[codigo] = por_variante[clave] = ficha
                    nuevos.append(ficha)
                elif previa.get("active", True) and misma_ficha(previa, ficha):
                    estado = "existing"
                elif confirmar:
                    raise VariantConflictError()
                else:
                    estado = "conflict"
            cuenta[estado] += 1
            salida.append(dict(item, status=estado))
        if confirmar:
            repo.insert_many(nuevos)
            if nuevos:
                record_catalog_batch(repo, nuevos)
    return {"rows": salida, "summary": {"total": len(rows), **cuenta}}
