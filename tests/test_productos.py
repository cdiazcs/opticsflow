import unittest

from catalogo import abrir, guardar, validar
from datos_sinteticos import producto


class Productos(unittest.TestCase):
    def test_codigo_ascii_de_ocho_posiciones(self):
        self.assertEqual(validar(producto())["codigo"], "00000007")
        for codigo in ("1234567", "123456789", "1234567A", "１２３４５６７８"):
            with self.subTest(codigo=codigo), self.assertRaisesRegex(ValueError, "ocho"):
                validar(producto(codigo=codigo))

    def test_obligatorios_y_opcionales(self):
        for campo in ("categoria", "marca", "modelo"):
            with self.subTest(campo=campo), self.assertRaisesRegex(ValueError, "Completa"):
                validar(producto(**{campo: "  "}))
        fila = validar(producto(color=None, talla=" "))
        self.assertEqual((fila["color"], fila["talla"]), ("", ""))

    def test_normalizacion_y_decimales(self):
        fila = validar(producto(marca="  demo\t  sur ", precio="12,5"))
        self.assertEqual(fila["marca"], "DEMO SUR")
        self.assertEqual(fila["precio"], "12.50")
        for precio in ("0.01", "999999.99"):
            self.assertEqual(validar(producto(precio=precio))["precio"], precio)
        for precio in ("0", "-0.01", "12.501", "1000000", ""):
            with self.subTest(precio=precio), self.assertRaisesRegex(ValueError, "precio"):
                validar(producto(precio=precio))

    def test_limites_de_copias(self):
        self.assertEqual(validar(producto(copias=500))["copias"], "500")
        for n in (501, -1, "1.5"):
            with self.subTest(n=n), self.assertRaisesRegex(ValueError, "copias"):
                validar(producto(copias=n))

    def test_color_o_talla_distinguen_variantes(self):
        db = abrir(":memory:")
        self.addCleanup(db.close)
        filas = [producto(), producto(codigo="00000008", color="ROJO"),
                 producto(codigo="00000009", talla="54")]
        self.assertEqual(guardar(db, filas), 3)


class ColisionVariante(unittest.TestCase):
    def test_separador_dentro_de_un_campo_no_fusiona_variantes(self):
        db = abrir(":memory:")
        self.addCleanup(db.close)
        filas = [producto(marca="A|B", modelo="C"),
                 producto(codigo="00000008", marca="A", modelo="B|C")]
        self.assertEqual(guardar(db, filas), 2)
        self.assertEqual(guardar(db, filas), 0)

    def test_conflictos_tipados_y_normalizacion(self):
        from catalogo import DuplicateProductError, InvalidProductError, VariantConflictError

        db = abrir(":memory:")
        self.addCleanup(db.close)
        guardar(db, [producto()])
        self.assertEqual(guardar(db, [producto(marca=" demo ", precio="12,5")]), 0)
        with self.assertRaises(DuplicateProductError):
            guardar(db, [producto(precio=20)])
        with self.assertRaises(VariantConflictError):
            guardar(db, [producto(codigo="00000008", marca="de mo")])
        for cambio in ({"color": []}, {"talla": {}}, {"copias": "²"}, {"modelo": True}):
            with self.subTest(cambio=cambio), self.assertRaises(InvalidProductError):
                guardar(db, [producto(**cambio)])
