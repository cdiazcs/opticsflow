import unittest

from datos_sinteticos import producto
from src.opticsflow.domain.exceptions import InvalidProductError
from src.opticsflow.domain.identity import identidad
from src.opticsflow.domain.products import validar


class Dominio(unittest.TestCase):
    def test_validacion_idempotente(self):
        fila = validar(producto(marca=" demo   norte ", precio="0,10", copias=2))
        self.assertEqual(validar(fila), fila)
        self.assertEqual(fila["precio"], "0.10")
        self.assertEqual(fila["marca"], "DEMO NORTE")

    def test_identidad_independiente_del_precio_y_codigo(self):
        a = producto(marca="Demo Norte", color=None)
        b = producto(marca="DEMONORTE", codigo="00000015", precio="24", color="")
        self.assertEqual(identidad(a), identidad(b))
        self.assertNotEqual(identidad(a), identidad(dict(b, talla="54")))

    def test_entrada_invalida_de_dominio(self):
        with self.assertRaisesRegex(InvalidProductError, "precio"):
            validar(producto(precio="Infinity"))
