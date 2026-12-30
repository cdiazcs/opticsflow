# OpticsFlow 0.4.0.dev0 · Etiquetas para Tienda demo

Aplicación web local. La primera fase prepara etiquetas para la SEWOO LK-B24. Usa códigos ya confirmados por el sistema de ventas. El catálogo de impresión es independiente del stock. Los archivos de prueba contienen dos referencias de ejemplo. No se distribuyen las facturas, ventas ni el catálogo completo.

## Arranque en Ubuntu

Descomprime el ZIP y abre la terminal en la carpeta optics-labels. Elige un método. Docker usa 8766 y Python usa 8765 y almacenan sus datos por separado.

### Docker Compose

Con Docker Engine y Compose v2 disponibles ejecuta

    docker compose up --build -d
    docker compose logs -f

La primera compilación necesita acceso a la imagen python:3.12-slim. Abre http://localhost:8766 en tu navegador. Ctrl+C sale de los registros. Para detener el servicio usa `docker compose down`. Para actualizar el código repite el arranque. No uses down -v si quieres conservar la base.

### Python directo

Recomendado para desarrollar. Python 3.10 a 3.14 con SQLite, sin instalaciones de pip para la web. Arranca con

    python3 app.py

Abre http://localhost:8765 y deja abierta la terminal. Detén con Ctrl+C. Reinicia al modificar Python y recarga la página. Los módulos de Excel y sus licencias están en vendor. Puedes ejecutar las pruebas desde la raíz con

    python3 -m unittest discover -s tests -v

## Primera prueba

1. Abre «Importar Excel y revisar filas». Elige ejemplos/Monturas.xlsx, selecciona Monturas y pulsa «Leer hoja».
2. Revisa los dos códigos y marca las filas. Pulsa «Guardar selección». Repetir la carga idéntica no duplica los productos.
3. En el catálogo pulsa el modelo DF100/C1. Comprueba la vista previa y descarga «PDF de prueba». La carpeta ejemplos incluye también Prueba.pdf y Prueba.zpl de una copia.
4. En el equipo con la impresora instalada usa papel personalizado de 63,4 × 15,5 mm y escala real 100 %, sin márgenes añadidos. Verifica primero el avance de una etiqueta y escanea en un editor de texto. Debe leerse 00009001 con los ceros. Comprueba que ventas identifica la montura correcta antes de imprimir un lote.
5. Para el lote marca las variantes, ajusta copias y descarga PDF. Dos copias de la primera y una de la segunda producen tres páginas. La selección persiste entre filtros hasta limpiar el lote o recargar. Máximo 500 etiquetas.
6. ZPL es una opción experimental para una cola RAW compatible con ZPL II. Contiene instrucciones de impresión, no se abre como un PDF. Usa texto ASCII sin tildes. El tamaño y la fuente pueden variar. El programa no envía órdenes a la impresora. Puedes llevar el PDF al PC Windows con el controlador instalado.

## Reglas y límites

- Registro manual con código de ocho dígitos, categoría, marca, modelo, venta y copias. Escribe el modelo completo con su variante. Conserva el mismo criterio al escribir color y talla. Las copias no son movimientos de almacén.
- La clave de variante compara marca, modelo, color y talla sin espacios y en mayúsculas. El código y la clave son únicos en esta base. Un conflicto revierte todo el lote. Si falta información o cambias la escritura de una variante, la comparación puede ser incompleta. Verifica con el catálogo oficial. No hay sincronización ni reserva de nuevos códigos.
- Excel admite .xls y .xlsx locales de confianza, una hoja por vez, hasta 8,5 MB. Reconoce MARCA, MODELO, CODIGO, CATEGORIA, COLOR o CARACTERISTICA, TALLA, VENTA / PRECIO / PVENTA y CANT. / STOCK. Lee valores guardados. SUBCODIGO no sustituye CODIGO. Se completan ceros a la izquierda para códigos numéricos cortos. Confirma cada cantidad, especialmente si proviene del stock.
- En NUEVO y STOCK pueden faltar códigos. En el Excel histórico de etiquetas falta el precio. En RlProductos se propone una categoría solo si se reconoce en la descripción. Nunca se asigna por orden de filas. No importes todas las hojas históricas como inventario actual.
- Los campos de etiqueta demasiado largos bloquean la exportación. La plantilla está recreada a partir del diseño de referencia, no interpreta archivos BTW. Aún no hay edición de registros guardados, usuarios ni historial de impresiones. Haz pruebas en una base separada si vas a experimentar.
- Acceso local exclusivamente. No expongas el servidor a internet. El token de sesión y la restricción a localhost no sustituyen el inicio de sesión. No hacen falta privilegios USB para generar PDF o ZPL.

## Persistencia y respaldo

En Python, con el proceso detenido, copia datos/fml.sqlite fuera del proyecto. Puedes elegir otra carpeta con FML_DATA. En Docker la base reside en el volumen fml. Para copiarla detén primero la aplicación y copia desde el contenedor existente antes de usar down.

    docker compose stop
    docker compose cp etiquetas:/app/datos/fml.sqlite ./respaldo.sqlite
    docker compose start

Guarda los respaldos fuera del ZIP y del repositorio. Evita subir datos comerciales a repositorios públicos.

## Desarrollo por fases

- 0.2 · app.py sirve la web y la API. web/index.html contiene la interfaz. catalogo.py importa, valida y guarda. etiquetas.py define el diseño común para SVG, PDF y ZPL. Los ejemplos son para prueba, no sustituyen las fichas actuales.
- 0.3 · Validar medidas físicas, modo de impresión y desplazamientos de la LK-B24. Añadir perfiles de impresora, edición de precios e historial de reimpresión.
- 0.4 · Cruzar inventario y compras por variante, confirmar quién reserva códigos en ventas e incorporar el comparador de facturas. La utilidad anterior v0.1 se conserva separada en main.py, src/ y ../COMPRAS.md. iniciar.sh pertenece a esa utilidad, no inicia la web.
- 0.5 · Añadir movimientos por fecha, sucursal, devoluciones y ventas por producto para calcular rotación mensual, bimestral y reposición.
