import sqlite3
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path
from threading import Barrier

from catalogo import abrir, guardar
from datos_sinteticos import producto


class Persistencia(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.ruta = Path(temp.name) / "prueba.sqlite"
        with closing(abrir(self.ruta)) as db:
            guardar(db, [producto()])

    def test_reabrir_y_revertir_solo_el_lote_fallido(self):
        with closing(abrir(self.ruta)) as db:
            with self.assertRaisesRegex(ValueError, "Fila seleccionada 2: Conflicto"):
                guardar(db, [producto(codigo="00000008", color="ROJO"), producto(precio="15")])
            self.assertFalse(db.in_transaction)
        with closing(abrir(self.ruta)) as db:
            filas = db.execute("SELECT codigo, precio FROM productos")
            self.assertEqual(list(map(tuple, filas)), [("00000007", "12.50")])

    def test_sqlite_impone_ambas_restricciones_sin_validacion_python(self):
        with closing(abrir(self.ruta)) as db:
            variante = db.execute("SELECT variante FROM productos").fetchone()[0]
            for campo, valores in [
                ("codigo", ("00000007", "OTRA")),
                ("variante", ("00000008", variante)),
            ]:
                with self.subTest(campo=campo), self.assertRaisesRegex(
                    sqlite3.IntegrityError, rf"UNIQUE constraint failed: productos\.{campo}"
                ), db:
                    db.execute("INSERT INTO productos(codigo, variante) VALUES (?, ?)", valores)

    def test_dos_escritores_insertan_una_sola_vez(self):
        inicio = Barrier(2, timeout=5)

        def insertar():
            with closing(abrir(self.ruta)) as db:
                inicio.wait()
                return guardar(db, [producto(codigo="00000008", color="ROJO")])

        with ThreadPoolExecutor(max_workers=2) as pool:
            tareas = [pool.submit(insertar) for _ in range(2)]
            self.assertCountEqual([t.result() for t in tareas], [0, 1])
        with closing(abrir(self.ruta)) as db:
            total = db.execute("SELECT count(*) FROM productos WHERE codigo='00000008'")
            self.assertEqual(total.fetchone()[0], 1)

    def test_conflicto_concurrente_por_variante(self):
        from catalogo import VariantConflictError

        inicio = Barrier(2, timeout=5)

        def insertar(codigo):
            with closing(abrir(self.ruta)) as db:
                inicio.wait()
                try:
                    return guardar(db, [producto(codigo=codigo, color="VERDE")])
                except VariantConflictError:
                    return "conflicto"

        with ThreadPoolExecutor(max_workers=2) as pool:
            resultados = list(pool.map(insertar, ("00000008", "00000009")))
        self.assertCountEqual(resultados, [1, "conflicto"])
        with closing(abrir(self.ruta)) as db:
            self.assertEqual(db.execute("SELECT count(*) FROM productos").fetchone()[0], 2)


class Migracion(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.ruta = Path(temp.name) / "anterior.sqlite"
        with closing(sqlite3.connect(self.ruta)) as db, db:
            db.execute("""CREATE TABLE productos(codigo TEXT PRIMARY KEY, categoria TEXT,
                marca TEXT, modelo TEXT, color TEXT, talla TEXT, precio TEXT, copias TEXT,
                variante TEXT UNIQUE NOT NULL)""")
            db.execute("INSERT INTO productos VALUES(?,?,?,?,?,?,?,?,?)",
                       (*producto(marca="A|B", modelo="C").values(), "A|B|C|AZUL|52"))

    def test_reabrir_conserva_datos_y_no_repite_migracion(self):
        with closing(abrir(self.ruta)) as db:
            self.assertEqual(db.execute("PRAGMA user_version").fetchone()[0], 1)
            self.assertEqual(guardar(db, [producto(marca=" a|b ", modelo="c")]), 0)
            self.assertEqual(guardar(db, [producto(codigo="00000008", marca="A", modelo="B|C")]), 1)
            antes = list(db.execute("SELECT rowid,* FROM productos ORDER BY rowid"))
        with closing(abrir(self.ruta)) as db:
            self.assertEqual(db.total_changes, 0)
            self.assertEqual(list(db.execute("SELECT rowid,* FROM productos ORDER BY rowid")), antes)
            self.assertEqual(tuple(antes[0])[1:-1], tuple(producto(marca="A|B", modelo="C").values()))

    def test_colision_preexistente_revierte_claves_y_version(self):
        with closing(sqlite3.connect(self.ruta)) as db, db:
            db.execute("INSERT INTO productos VALUES(?,?,?,?,?,?,?,?,?)",
                       (*producto(codigo="00000008", marca="A |B", modelo="C").values(), "otra"))
            antes = db.execute("SELECT * FROM productos ORDER BY codigo").fetchall()
        with self.assertRaises(sqlite3.IntegrityError), closing(abrir(self.ruta)):
            pass
        with closing(sqlite3.connect(self.ruta)) as db:
            self.assertEqual(db.execute("PRAGMA user_version").fetchone()[0], 0)
            self.assertEqual(db.execute("SELECT * FROM productos ORDER BY codigo").fetchall(), antes)

    def test_version_futura_no_se_reescribe(self):
        with closing(sqlite3.connect(self.ruta)) as db:
            db.execute("PRAGMA user_version = 2")
        with self.assertRaisesRegex(sqlite3.DatabaseError, "Versión"), closing(abrir(self.ruta)):
            pass
        with closing(sqlite3.connect(self.ruta)) as db:
            self.assertEqual(db.execute("PRAGMA user_version").fetchone()[0], 2)
            self.assertEqual(db.execute("SELECT variante FROM productos").fetchone()[0], "A|B|C|AZUL|52")
