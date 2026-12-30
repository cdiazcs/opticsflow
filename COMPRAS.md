# FML Optics 0.1.0 · Conciliación local

## Primer arranque en Ubuntu

Descomprime el ZIP en una carpeta con permiso de escritura. Abre una terminal dentro de fml-optics. Necesitas Python 3.14 con venv y pip. El lanzador crea .venv e instala los tres paquetes desde wheels sin consultar Internet. Si usas uv y no tienes Python 3.14, uv puede descargarlo en el primer arranque.

```bash
bash iniciar.sh --demo
bash iniciar.sh --test
bash iniciar.sh
```

La demo muestra la ruta del informe HTML dentro de ejemplos. Ábrelo en el navegador. A1 coincide, B2 tiene otra cantidad, C3 corresponde a dos colores y D4 tiene un costo distinto. Las dos filas pendientes de C3 representan alternativas para la misma línea. No las sumes como faltantes. El XML es una muestra mínima ficticia.

El último comando abre la ventana con Tkinter. Comprueba su instalación con `.venv/bin/python -m tkinter`. Si falta, instala el paquete Tk de la distribución de Python que uses. La consola funciona sin Tk. El botón «Simular solo con Excel» crea una referencia desde el mismo Excel y solo sirve para explorar ambigüedades.

## Comparar una compra

Selecciona en la ventana un Excel de una sola compra y su factura XML UBL en soles. También puedes ejecutar

```bash
bash iniciar.sh "/ruta/lote.xlsx" "/ruta/factura.xml"
```

El informe aparece al lado del Excel. Usa --neto únicamente si COMPRA representa el costo unitario neto sin IGV, con los mismos descuentos que la línea. Compara el importe de línea con COMPRA multiplicado por la cantidad facturada. Tolerancia de S/ 0.01. Si usas la ventana, la casilla equivalente viene desactivada.

La hoja activa debe tener CODIGO de ocho dígitos guardado como texto, MODELO, CARACTERISTICA, STOCK y COMPRA en la primera fila dentro de A a M. Usa valores guardados. STOCK debe ser la cantidad recibida del lote, no el saldo de tienda. Las imágenes se ignoran.

La coincidencia es preliminar. Se requiere que el código del vendedor o toda la descripción coincida con el modelo tras normalizar espacios y mayúsculas. Revisa siempre marca, variante, talla y color. No valida la factura fiscalmente, no registra stock y no imprime. No hay base de datos todavía. Guarda tus archivos reales fuera del repositorio.

## Para desarrollar

- main.py recibe los argumentos y abre la interfaz.
- src/fml_optics/compras.py contiene lectura, comparación, generación de HTML y ventana inicial.
- tests/test_compras.py contiene seis pruebas con unittest.
- Las ruedas de terceros en wheels incluyen sus licencias y se instalan solo en el entorno virtual.
- Fase siguiente: adaptar el lector a un XML real anonimizado, separar los módulos y añadir equivalencias por proveedor. Después vendrán SQLite, exportación e impresión.

El paquete contiene código fuente. No incluye Python, Docker ni un instalador Windows.
