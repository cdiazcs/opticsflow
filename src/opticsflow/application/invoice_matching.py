"""Una pasada por el catálogo. Las sugerencias nunca escriben asignaciones."""

import re
from collections import defaultdict
from difflib import get_close_matches

from ..domain.products import clean


def normalized(s):
    return re.sub(r"[\s./_-]+", "", clean(s))


def match(products, history, items):
    codes = {p["codigo"]: p for p in products}
    sku, aliases, exact, keys, models = (defaultdict(set) for _ in range(5))
    for r in history:
        if r["sku"]:
            sku[clean(r["sku"])].add(r["code"])
        if r["brand"]:
            aliases[clean(r["brand"])].add(r["marca"])
    for code, p in codes.items():
        fields = tuple(p[k] for k in ("marca", "modelo", "color", "talla"))
        exact[fields].add(code)
        keys[tuple(map(normalized, fields))].add(code)
        models[normalized(p["modelo"])].add(code)

    def candidates(row):
        internal = row["internal"]
        if internal:
            return ("EXACT_MATCH", {internal}) if internal in codes else ("INVALID", set())
        if sku.get(clean(row["sku"])):
            return "EXACT_MATCH", sku[clean(row["sku"])]
        values = tuple(clean(row[k]) for k in ("brand", "model", "color", "size"))
        if all(values) and exact.get(values):
            return "EXACT_MATCH", exact[values]
        brands = {values[0]} | aliases.get(values[0], set())
        hits = set()
        for brand in brands:
            hits.update(keys.get(tuple(map(normalized, (brand, *values[1:]))), ()))
        if hits:
            return "POSSIBLE_MATCH", hits
        # Mismo criterio del comparador anterior: referencia o descripción como modelo.
        refs = {normalized(s) for s in (row["model"], row["sku"], row["description"]) if s}
        if not refs:
            return "INVALID", set()
        for ref in refs:
            hits.update(models.get(ref, ()))
        if not hits:
            source = normalized(row["model"] or row["sku"] or row["description"])
            for name in get_close_matches(source, models, n=3, cutoff=0.78):
                hits.update(models[name])
        return ("POSSIBLE_MATCH" if hits else "NOT_FOUND"), hits

    results = []
    for item in items:
        status, hits = candidates(item)
        results.append(
            dict(
                status="AMBIGUOUS" if len(hits) > 1 else status,
                options=[codes[c] for c in sorted(hits)[:15]],
            )
        )
    return results
