"""Geometría única de Original v1. El identificador anterior sigue siendo válido."""

from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal
from typing import Literal

from ...domain.exceptions import LabelValidationError
from .barcode import barras

Template = Literal["v1", "fml-original", "fml-v2"]
Face = Literal["full", "product", "barcode"]


def dots(mm: float) -> int:
    return int((Decimal(str(mm)) * 8).to_integral_value(rounding=ROUND_HALF_UP))


@dataclass(frozen=True)
class Layout:
    template: Template = "v1"
    x_mm: float = 0
    y_mm: float = 0

    def view(self, face: Face) -> str:
        if face == "full":
            return "0 0 507 124"
        return "0 0 282 124" if face == "product" else "282 0 225 124"

    @property
    def header(self):
        return "OPTICA DEMO" if self.template == "v1" else "FML - LA MOLINA"

    def lines(self, original):
        dx, dy = dots(self.x_mm), dots(self.y_mm)
        for x, y, size, text, bold in original:
            x, y = x + dx, y + dy
            if x < 0 or x + size * 0.6 * len(text) > 507 or y - size < 0 or y + size * 0.25 > 124:
                raise LabelValidationError("Desplazamiento fuera de la etiqueta.")
            yield x, y, size, text, bold

    def bars(self, code):
        # 79 módulos de dos puntos. Centrar el símbolo completo sin reescalar.
        origin = 314
        start = origin + dots(self.x_mm)
        # Reservar diez módulos blancos por lado incluso al calibrar.
        left, right = 282, 507
        if start - 20 < left or start + 158 + 20 > right:
            raise LabelValidationError("El desplazamiento invade el margen del código.")
        for x, width in barras(code):
            yield start + x - 314, 36 + dots(self.y_mm), width, 44
