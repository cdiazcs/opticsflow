import sqlite3

from ...domain.identity import clave_variante


def migrar(db: sqlite3.Connection) -> None:
    if db.execute("PRAGMA user_version").fetchone()[0] == 1:
        return
    with db:
        db.execute("BEGIN IMMEDIATE")
        # Otro escritor pudo migrar mientras esperábamos el bloqueo.
        version = db.execute("PRAGMA user_version").fetchone()[0]
        if version == 1:
            return
        if version != 0:
            raise sqlite3.DatabaseError("Versión del catálogo no compatible.")
        db.execute("""CREATE TABLE IF NOT EXISTS productos(
            codigo TEXT PRIMARY KEY, categoria TEXT, marca TEXT, modelo TEXT,
            color TEXT, talla TEXT, precio TEXT, copias TEXT,
            variante TEXT UNIQUE NOT NULL)""")
        # Los BLOB temporales no compiten con claves TEXT antiguas ni nuevas.
        db.execute("UPDATE productos SET variante = CAST(rowid AS BLOB)")
        filas = db.execute("SELECT rowid, marca, modelo, color, talla FROM productos").fetchall()
        db.executemany("UPDATE productos SET variante=? WHERE rowid=?",
                       ((clave_variante(r), r["rowid"]) for r in filas))
        db.execute("PRAGMA user_version = 1")
