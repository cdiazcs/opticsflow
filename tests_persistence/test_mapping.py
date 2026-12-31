"""Pruebas sin servidor PostgreSQL."""
import tempfile
import unittest
from decimal import Decimal
from pathlib import Path
from unittest.mock import patch

from src.opticsflow.domain.identity import clave_variante
from src.opticsflow.domain.products import validar
from src.opticsflow.infrastructure.database.api_catalog import initialize, connect
from src.opticsflow.infrastructure.database.config import postgres_url
from src.opticsflow.infrastructure.database.models import ProductRecord
from src.opticsflow.infrastructure.database.sqlalchemy_repository import product, values
from src.opticsflow.presentation.api.main import create_app
from src.opticsflow.tools.migrate_catalog import migrate


class Mapping(unittest.TestCase):
    def test_decimal_and_variant_roundtrip(self):
        p = validar(dict(codigo="00000000", marca="A|B", modelo="C", categoria="Demo",
                         color=None, precio="0,01", copias=500))
        data = values(p)
        self.assertIsInstance(data["precio"], Decimal)
        self.assertEqual(data["precio"], Decimal("0.01"))
        self.assertEqual(data["copias"], 500)
        mapped = product(ProductRecord(**data, active=False))
        self.assertEqual(mapped, dict(p, product_id=None,active=False, variante=clave_variante(p)))

    def test_invalid_configuration_does_not_fall_back(self):
        with self.assertRaises(ValueError):
            create_app(backend="unknown")
        with self.assertRaises(ValueError):
            postgres_url("sqlite:///local.sqlite")
        with patch.dict("os.environ", {}, clear=True), self.assertRaises(ValueError):
            postgres_url()

    def test_dry_run_is_read_only_and_detects_invalid_rows(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "sample.sqlite"
            initialize(path)
            with connect(path) as repo, repo.transaction():
                repo.db.execute("INSERT INTO product_identities(product_id,codigo,snapshot) VALUES ('id','00000001','{}')")
                repo.db.execute("INSERT INTO productos(codigo,variante,product_id) VALUES ('bad','old','id')")
            before = path.read_bytes()
            report = migrate(path)
            self.assertTrue(report["dry_run"])
            self.assertFalse(report["destination_checked"])
            self.assertEqual(report["invalid"], 1)
            with self.assertRaises(ValueError):
                migrate(path, apply=True)
            self.assertEqual(path.read_bytes(), before)
