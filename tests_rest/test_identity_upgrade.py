import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

from src.opticsflow.infrastructure.database.api_catalog import initialize
from src.opticsflow.tools.review_retired import review


class Upgrade(unittest.TestCase):
    def test_legacy_retirement_and_rollback(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)/"trial.db"
            with patch("src.opticsflow.infrastructure.database.identity_schema.migrate_sqlite"):
                initialize(path)
            with closing(sqlite3.connect(path)) as db:
                db.executescript("""
                    INSERT INTO productos(codigo,variante,active) VALUES('00001271','old',0),('00001272','arch',0);
                    INSERT INTO removal_receipts VALUES('r','2025-01-01','{}');
                    INSERT INTO removed_products VALUES('00001271','r');
                    INSERT INTO movimientos VALUES(1,'00001271','INITIAL_STOCK',1,1,'demo','k','2024-01-01');
                """)
                self.assertEqual(review(path)["saldo_pendiente"][0]["saldo"],1)
                with self.assertRaises(ValueError):
                    initialize(path)
                self.assertEqual(db.execute("SELECT count(*) FROM productos").fetchone()[0],2)
                db.execute("INSERT INTO movimientos VALUES(2,'00001271','ADJUSTMENT_OUT',1,0,'demo','k2','2024-01-02')")
                db.commit()
                initialize(path)
                initialize(path)
                self.assertEqual(db.execute("SELECT codigo FROM productos").fetchall(),[("00001272",)])
                self.assertEqual(db.execute("SELECT COUNT(*) FROM movimientos m JOIN product_identities i ON i.product_id=m.product_id WHERE retired IS NOT NULL").fetchone()[0],2)
                self.assertFalse(db.execute("PRAGMA foreign_key_check").fetchall())
