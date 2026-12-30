"""Compatibilidad con los consumidores históricos del catálogo."""
import sqlite3

from src.opticsflow.application.imports import preseleccionar
from src.opticsflow.domain.exceptions import DuplicateProductError, InvalidProductError, VariantConflictError
from src.opticsflow.domain.identity import CAMPOS_VARIANTE, clave_variante, identidad
from src.opticsflow.domain.products import FIELDS, MAX_COPIAS, OPCIONALES, clean, validar_codigo
from src.opticsflow.domain.products import validar as _validar
from src.opticsflow.application.products import registrar
from src.opticsflow.infrastructure.database.connection import abrir
from src.opticsflow.infrastructure.database.migrations import migrar
from src.opticsflow.infrastructure.database.sqlite_repository import SQLiteProductRepository
from src.opticsflow.infrastructure.excel.reader import excel


def validar(row):
    return _validar(dict(row) if isinstance(row, sqlite3.Row) else row)


def guardar(db, rows):
    if isinstance(rows, (list, tuple)) and any(isinstance(r, sqlite3.Row) for r in rows):
        rows = [dict(r) if isinstance(r, sqlite3.Row) else r for r in rows]
    return registrar(SQLiteProductRepository(db), rows)
