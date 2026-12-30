"""Punto de entrada local."""

import sys
from pathlib import Path
from argparse import ArgumentParser

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))
from fml_optics.compras import ejecutar, ventana


def main():
    parser = ArgumentParser(
        description="FML Ópticas · Comparación preliminar de compras"
    )
    parser.add_argument("excel", nargs="?", help="Excel de un lote")
    parser.add_argument("xml", nargs="?", help="Factura XML UBL en PEN")
    parser.add_argument(
        "--neto",
        action="store_true",
        help="COMPRA es costo unitario neto, con descuentos de línea",
    )
    parser.add_argument("--demo", action="store_true", help="Ejemplo ficticio incluido")
    args = parser.parse_args()
    if args.demo and not (args.xml or args.excel):
        base = Path(__file__).resolve().parent / "ejemplos"
        print(
            ejecutar(base / "CompraDirecta_demo.xlsx", base / "Factura_demo.xml", True)
        )
    elif args.excel and args.xml and not args.demo:
        print(ejecutar(args.excel, args.xml, args.neto))
    elif not any(vars(args).values()):
        ventana()
    else:
        parser.error("Usa --demo o indica ambos archivos.")


if __name__ == "__main__":
    main()
