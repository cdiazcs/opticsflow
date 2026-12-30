import unittest
from contextlib import contextmanager

from datos_sinteticos import producto
from src.opticsflow.application.imports import preseleccionar
from src.opticsflow.application.labels import preparar
from src.opticsflow.application.products import consultar, registrar
from src.opticsflow.domain.exceptions import DuplicateProductError, VariantConflictError


class Memoria:
    """Doble transaccional para probar los casos de uso sin abrir conexiones."""

    def __init__(self):
        self.filas = {}
        self.lotes = 0

    @contextmanager
    def transaction(self):
        self.lotes += 1
        anteriores = self.filas.copy()
        try:
            yield
        except Exception:
            self.filas = anteriores
            raise

    def matches(self, codigo, variante):
        return [r for r in self.filas.values()
                if r["codigo"] == codigo or r["variante"] == variante]

    def insert(self, producto, variante):
        self.filas[producto["codigo"]] = dict(producto, variante=variante)

    def get(self, codigo):
        return self.filas.get(codigo)

    def list_all(self):
        return list(reversed(self.filas.values()))


class Aplicacion(unittest.TestCase):
    def setUp(self):
        self.repo = Memoria()
        self.otro = producto(codigo="00000008", talla="54")

    def test_importar_y_repetir(self):
        filas = [producto(), producto(precio=0), self.otro, producto()]
        self.assertEqual(preseleccionar(filas), [True, False, True, False])
        lote = [filas[0], filas[2]]
        self.assertEqual(registrar(self.repo, lote), 2)
        self.assertEqual(self.repo.lotes, 1)
        self.assertEqual(registrar(self.repo, lote), 0)

    def test_conflicto_revierte_solo_el_lote_actual(self):
        registrar(self.repo, [producto()])
        with self.assertRaisesRegex(DuplicateProductError, "Fila seleccionada 2"):
            registrar(self.repo, [self.otro, producto(precio="14")])
        self.assertEqual(self.repo.lotes, 2)
        self.assertEqual([r["codigo"] for r in consultar(self.repo)], ["00000007"])

    def test_variante_con_otro_codigo(self):
        registrar(self.repo, [producto()])
        with self.assertRaises(VariantConflictError):
            registrar(self.repo, [producto(codigo="00000008")])

    def test_consulta_con_aviso_no_altera_el_producto(self):
        registrar(self.repo, [producto()])
        fila = consultar(self.repo, lambda p: p["modelo"])[0]
        self.assertEqual(fila["aviso"], "M1")
        self.assertNotIn("aviso", consultar(self.repo)[0])

    def test_preparar_respeta_orden_y_cantidades_solicitadas(self):
        registrar(self.repo, [producto(), self.otro])
        seleccion = {"00000007": 2, "00000008": 3}
        lote = preparar(self.repo, seleccion)
        self.assertEqual([(r["codigo"], n) for r, n in lote], list(seleccion.items()))
        with self.assertRaisesRegex(ValueError, "500"):
            preparar(self.repo, seleccion | {"00000008": 499})
