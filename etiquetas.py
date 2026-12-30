"""Fachada de las etiquetas originales de 507 × 124 puntos."""
from src.opticsflow.domain.exceptions import LabelValidationError
from src.opticsflow.infrastructure.printing.barcode import P, barras
from src.opticsflow.infrastructure.printing.renderer import (
    aviso_impresion, pdf, svg, textos, validar_etiqueta, zpl,
)
