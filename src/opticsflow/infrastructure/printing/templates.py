"""Distribución en puntos de impresora. El pliegue es una reserva de diseño provisional."""

from dataclasses import dataclass
from decimal import Decimal, ROUND_HALF_UP
from typing import Literal

from ...domain.exceptions import LabelValidationError
from .barcode import barras

Template = Literal["v1", "fml-v2"]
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
        left = (face == "barcode") == (self.template == "fml-v2")
        split = 254 if self.template == "fml-v2" else 282
        return f"0 0 {split} 124" if left else f"{split} 0 {507 - split} 124"

    def lines(self, row, original):
        if self.template == "v1":
            lines = original
        else:
            # La foto sitúa el puente a la derecha del código y a la izquierda del producto.
            title = "FML - LA MOLINA"
            price = "S/" + row["precio"].removesuffix(".00")
            lines = []

            def fit(field, value, left, right, baseline, size, bold=False, center=False):
                size = min(size, int((right - left) / (0.6 * len(value))))
                if size < 11:
                    raise LabelValidationError(f"{field} no cabe en FML v2.")
                x = round((left + right - size * 0.6 * len(value)) / 2) if center else left
                lines.append((x, baseline, size, value, bold))

            fit("categoría", row["categoria"], 278, 495, 29, 22, True)
            price_size = min(19, int(100 / (0.6 * len(price))))
            price_x = min(410, 495 - round(price_size * 0.6 * len(price)))
            fit("marca", row["marca"], 278, price_x - 8, 56, 19)
            fit("precio", price, price_x, 495, 56, price_size)
            fit("modelo", row["modelo"], 278, 495, 83, 19)
            fit("encabezado", title, 0, 232, 25, 20, True, True)
            fit("código", row["codigo"], 0, 232, 103, 23, True, True)

        dx, dy = dots(self.x_mm), dots(self.y_mm)
        for x, y, size, text, bold in lines:
            x, y = x + dx, y + dy
            if x < 0 or x + size * 0.6 * len(text) > 507 or y - size < 0 or y + size * 0.25 > 124:
                raise LabelValidationError("Desplazamiento fuera de la etiqueta.")
            yield x, y, size, text, bold

    def bars(self, code):
        # 79 módulos de dos puntos. Centrar el símbolo completo sin reescalar.
        origin = 37 if self.template == "fml-v2" else 314
        start = origin + dots(self.x_mm)
        # Reservar diez módulos blancos por lado incluso al calibrar.
        left, right = (0, 254) if self.template == "fml-v2" else (282,507)
        if start - 20 < left or start + 158 + 20 > right:
            raise LabelValidationError("El desplazamiento invade el margen del código.")
        for x, width in barras(code):
            yield start + x - 314, 36 + dots(self.y_mm), width, 44
