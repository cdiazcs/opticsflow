# OpticsFlow REST 0.7.0

Uso local con documentos ficticios. Levanta Uvicorn siguiendo [desarrollo](DEVELOPMENT.md). La dirección base es http://127.0.0.1:8000. Swagger está en /docs, ReDoc en /redoc y el contrato JSON en /openapi.json. Las interfaces de documentación predeterminadas pueden requerir conexión para descargar JavaScript y CSS.

## Sesión y salud

Solo se admiten hosts localhost y 127.0.0.1. No hay CORS habilitado. /health y /health/live comprueban el proceso. /health/ready exige que se pueda consultar el catálogo configurado (SQLite v2 o PostgreSQL con revisión Alembic 0008). Devuelve 503 si falta el esquema. No garantiza espacio libre ni prueba escrituras. Usar un único proceso con el token temporal. Si se configura OPTICSFLOW_TOKEN, /session se desactiva. Pega el valor de X-FML en Authorize de Swagger. El token temporal restringe peticiones del navegador, pero cualquier proceso local puede solicitarlo. No identifica usuarios.

```bash
base=http://127.0.0.1:8000
curl -fsS "$base/health/ready"
token=${OPTICSFLOW_TOKEN:-$(curl -fsS "$base/session" | python3 -c 'import sys,json; print(json.load(sys.stdin)["token"])')}
api="$base/api/v1"
auth=(-H "X-FML: $token")
```

## Productos

Ejemplos de Bash en una base sintética vacía. El código se envía como texto. Conviene enviar precios como cadenas decimales para conservar exactamente la entrada. El dominio valida con Decimal y devuelve dos decimales. Color y talla se pueden vaciar con una cadena vacía. PATCH rechaza código, campos desconocidos, null y cuerpo vacío.

```bash
curl -fsS "${auth[@]}" "$api/products" --json '{"codigo":"00000007","categoria":"UNISEX","marca":"DEMO","modelo":"M1","precio":"12.50"}'
curl -fsS "${auth[@]}" "$api/products/00000007"
curl -fsS "${auth[@]}" "$api/products?q=m1&categoria=unisex&marca=demo&page=1&page_size=25&sort=precio&order=asc"
curl -fsS "${auth[@]}" -X PATCH "$api/products/00000007" --json '{"talla":"52","precio":"15.00"}'
curl -fsS "${auth[@]}" -X DELETE "$api/products/00000007"
curl -fsS "${auth[@]}" -X POST "$api/products/00000007/restore"
```

POST devuelve 201 y Location. DELETE devuelve 204 vacío. Las demás operaciones anteriores devuelven 200. El detalle permite consultar fichas inactivas. El listado usa status=active por defecto y acepta inactive o all. La búsqueda q admite fragmentos literales de código, marca y modelo. Los filtros exactos se normalizan. Ordenar por codigo, marca, modelo, categoria o precio con asc o desc. El tamaño de página va de 1 a 100. La respuesta contiene items y pagination con page, page_size, total y pages. La baja reserva código y variante. Hay que restaurar para editar o imprimir.

## Excel

Las tres operaciones usan POST. La vista previa recibe multipart/form-data. Al omitir sheet se obtiene la lista de hojas. Los otros pasos reciben JSON. El nombre de hoja y el número de fila empiezan en el documento original, con la primera fila numerada como 1.

```bash
work=$(mktemp -d)
curl -fsS "${auth[@]}" -F file=@ejemplos/Monturas.xlsx "$api/imports/excel/preview"
curl -fsS "${auth[@]}" -F file=@ejemplos/Monturas.xlsx -F sheet=Monturas "$api/imports/excel/preview" > "$work/preview.json"
python3 -c 'import json,sys; print(json.dumps({"rows":json.load(sys.stdin)["rows"]}))' < "$work/preview.json" > "$work/rows.json"
curl -fsS "${auth[@]}" "$api/imports/excel/validate" --json "@$work/rows.json"
```

Revisa y corrige los objetos product de rows.json antes de confirmar. Se puede quitar cualquier fila pendiente. El servidor ignora el estado recibido y vuelve a clasificar bajo el bloqueo de escritura.

```bash
curl -fsS "${auth[@]}" "$api/imports/excel/confirm" --json "@$work/rows.json"
```

Cada fila incluye sheet, row, product y status. El resumen summary cuenta total, new, existing (incluye repeticiones idénticas del propio lote), incomplete (campos ausentes o inválidos) y conflict (datos incompatibles o baja lógica). Las copias no cambian la identidad. Las dos primeras etapas usan una instantánea de lectura. La confirmación inserta solo filas nuevas y revierte todo ante un conflicto o un dato inválido. La procedencia remitida por el cliente sirve para revisión y no es un registro de auditoría.

Límites en bytes decimales. XLS/XLSX hasta 8 500 000, contenido XLSX declarado hasta 60 000 000, petición hasta 12 000 000 con Content-Length y sin transferencia por bloques. Hasta 10 000 filas por hoja, 60 columnas en XLSX y 5 000 filas por confirmación.

## Etiquetas

Las tres operaciones son POST. La vista previa usa un código activo. PDF y ZPL reciben un mapa de códigos a cantidades enteras positivas con un máximo total de 500. Ninguna cambia stock ni envía trabajos físicos.

```bash
curl -fsS "${auth[@]}" -X POST "$api/labels/preview?code=00000007" -o "$work/demo.svg"
curl -fsS "${auth[@]}" "$api/labels/pdf" --json '{"copies":{"00000007":2}}' -o "$work/demo.pdf"
curl -fsS "${auth[@]}" "$api/labels/zpl" --json '{"copies":{"00000007":2}}' -o "$work/demo.zpl"
```

## Errores

Ejemplo de respuesta 409

```json
{"error":{"code":"PRODUCT_ALREADY_EXISTS","message":"Conflicto de identidad o estado.","details":{}}}
```

400 corresponde a una petición o libro incorrectos, 403 a acceso rechazado, 404 a recurso ausente, 409 a identidad o estado en conflicto, 413 a tamaño excesivo, 422 a validación, 500 a error inesperado y 503 a almacenamiento indisponible. Para diagnosticar, conserva X-Request-ID y Server-Timing sin copiar el token ni datos de la ficha.

## Panel e inventario · 0.5.0

Todas las rutas siguientes usan /api/v1 y X-FML. Las fichas de productos añaden print_warning. Una cadena vacía indica compatibilidad con PDF y ZPL. El campo identifica las incompatibilidades detectadas al consultar.

| Método | Ruta | Resultado |
|---|---|---|
| GET | /dashboard/summary | total, active, brands, stock, issues, pending, by_brand, by_category, latest y recent |
| GET | /inventory?page=1 | 25 variantes activas como máximo con saldo, costo y valoración |
| GET | /inventory/00000007 | Saldo de una variante activa, 404 si falta o está inactiva |
| GET | /inventory/movements?code=00000007&page=1 | Kardex descendente, código opcional |
| POST | /inventory/movements | Movimiento confirmado con saldo posterior, HTTP 200 |

Ejemplo sintético de cuerpo para una variante existente

```json
{"code":"00000007","kind":"INITIAL_STOCK","quantity":4,"reason":"Conteo de demostración","key":"7b7c476f-1b2f-4b5e-898e-8e6120d076af"}
```

Conserva el UUID ante un reintento del mismo movimiento. Genera otro para una operación diferente. Un conflicto de saldo, estado o clave devuelve 409. Las cantidades y tipos inválidos producen 422. Consulta [inventario](INVENTORY.md).

## Compras · 0.6.0

Usar /api/v1, X-FML y los esquemas de /docs. Las listas admiten page desde 1 y devuelven hasta 25 elementos. Las fechas son ISO AAAA-MM-DD. Los importes de entrada se envían como cadenas decimales.

| Método | Ruta | Función |
|---|---|---|
| GET, POST | /suppliers | Buscar con q o crear con ruc, name y datos opcionales |
| PATCH | /suppliers/{uid} | Actualizar name, contact, trade_name o active |
| POST | /invoices/preview | Multipart file de hasta 10 MB. Devuelve campos, líneas, origen y advertencias |
| POST | /invoices/reconcile | Recibe Purchase y sugiere variantes por línea sin guardarlas |
| POST | /invoices/validate | Comprueba proveedor, importes y reparto. Devuelve counts y warnings |
| GET, POST | /purchases | Filtrar por supplier_id, status, since y until o registrar una revisión |
| GET, PATCH | /purchases/{uid} | Consultar o reemplazar el borrador completo con version |
| POST | /purchases/{uid}/confirm | Confirmar con version y reviewed verdadero |
| POST | /purchases/{uid}/cancel | Anular con los mismos campos y versión actual |
| POST | /purchases/{uid}/labels | Obtener copies para PDF o ZPL |
| GET | /dashboard/purchases | Mes actual, estados, evolución, proveedores y últimas compras |

Ejemplo sintético de registro tras crear el proveedor y la variante. Sustituye supplier_id por el id real del entorno de prueba.

```json
{
  "supplier_id":"id-de-prueba", "doc_type":"01", "series":"ZZ01", "number":"000015",
  "issued":"2026-01-02", "currency":"PEN", "subtotal":"120", "tax":"12", "total":"132",
  "items":[{"sku":"DEMO","quantity":12,"cost":"10","basis":"net","base":"120","tax":"12",
            "allocations":[{"code":"00000007","quantity":12}]}]
}
```

El cuerpo de confirmación inicial es `{"version":1,"reviewed":true}`. Reenviar la confirmación ya aplicada devuelve la compra actual. Una versión obsoleta en una transición nueva, un proveedor inactivo o una identidad duplicada producen 409. La confirmación verifica códigos activos, asignaciones y aritmética incluso cuando ya se ejecutó validate. La anulación conserva el número reservado.

## Ventas e informes · 0.7.0

Prefijo /api/v1 y cabecera X-FML. Los importes de entrada son cadenas en soles y los importes de salida son céntimos. Los porcentajes están expresados sobre 100.

| Método y ruta | Uso |
| --- | --- |
| GET /sales | page desde 1, 25 por página. since, until, branch, brand, model, category, status, source |
| POST /sales | Crear borrador |
| GET /sales/{id} | Cabecera, líneas y devoluciones |
| POST /sales/{id}/confirm o /cancel | Confirmar o compensar |
| POST /sales/{id}/returns | key UUID e items con code, quantity y restock booleano |
| POST /sales/import/preview | Multipart file, sheet, header desde 1 o 0 automático, mapping JSON de campo a índice desde 0. Sin sheet enumera hojas |
| POST /sales/import/validate o /confirm | JSON con mode, layout, rows y authorize_stock. Cada fila necesita row |
| GET /sales/import/history | Lotes por página |
| GET /analytics/{informe} | summary, sales, sales-trend, top-products, top-brands, categories, profitability, inventory-aging, abc y data-quality |
| GET /replenishment y /replenishment/{code} | window, lead, review, safety, pending, pack, verified, group |
| POST /analytics/export | report, format csv o xlsx, filters y selection opcional de código a cantidad ajustada |

Ejemplo de borrador sintético para una variante ya registrada.

```json
{"branch":"DEMO","doc_type":"INTERNO","document":"D-1","issued":"2026-01-01","currency":"PEN","tax":"0","items":[{"code":"00000007","quantity":3,"price":"10.01"}]}
```

Para bimestres usa GET /api/v1/analytics/sales-trend?period=year&grain=bimester. Para ABC usa metric=units, revenue o margin, dimension=code y límites a=80 y b=95. page empieza en 1 y size admite 1–500. period=custom requiere since y until ISO. Las exportaciones incluyen todo el resultado filtrado. Consulta /docs para los valores admitidos y [ventas](SALES.md), [indicadores](ANALYTICS.md) y [reposición](REPLENISHMENT.md) para su interpretación.

## Operaciones · 0005

- POST /api/v1/products/manage recibe codes y action (archive, restore o purge individual). Un conflicto aborta la selección.
- GET /api/v1/inventory/import/template y /history bajo el mismo prefijo entregan el libro y los últimos lotes. POST preview utiliza multipart, validate y confirm admiten mode (catalog, stock, both), branch, cutoff y rows. POST /api/v1/inventory/import/{id}/reverse requiere reason.
- POST /api/v1/inventory/counts recibe code, quantity observado, reason y key UUID.
- GET /api/v1/system informa del motor configurado, versión, entorno y conectividad. Sin metadatos de respaldo devuelve null. La sucursal se obtiene del perfil visual.
- GET /api/v1/sales?export=true descarga el Excel filtrado. Los POST de cancel y returns exigen reason.

## Bajas · 0006

- GET /api/v1/products acepta status active, inactive (archivados) o all.
- POST /api/v1/products/removals/preview recibe codes y devuelve las filas de la propuesta con stock, costo unitario en céntimos o null, último movimiento y tipo de baja.
- POST /api/v1/products/removals/confirm recibe key (UUID nuevo por operación), items (propuesta completa), confirmed, reason, write_off y phrase. Conserva la clave al reintentar. Un cambio de saldo o una clave reutilizada para otra propuesta da 409. El borrado definitivo no se restaura.
- GET /api/v1/inventory/import/history?page=1 devuelve 50 lotes por página. GET /api/v1/inventory/import/{id}/review muestra líneas y conflictos. El POST de reversión vuelve a comprobarlos.

## Registro e inventario · 0007

POST `/api/v1/products` admite `unit_cost` en soles y `initial_quantity` entera. PATCH de una ficha admite `unit_cost` y, para conteos, `physical_quantity`, `expected_stock` y `reason`. Un cambio concurrente del saldo da 409. Omitir el costo conserva su valor y enviar null en PATCH lo deja desconocido.

En las respuestas, `cost` está en céntimos. `profit` es la ganancia unitaria, `margin` el porcentaje bruto, `investment` el costo total y `potential` la venta potencial. Los importes calculados son cadenas decimales en soles. Los estados vigentes son ACTIVE y ARCHIVED. Cada alta devuelve un product_id permanente.

Ambas pantallas React usan /api/v1/inventory/import para preview, validate y confirm. El resumen del lote expresa importes en céntimos. Las advertencias sobre total_cost permiten revisar el dato de referencia. Los errores bloquean toda la escritura. La API anterior /imports/excel se conserva para clientes de catálogo.

## Identidad permanente · 0008

Cada ficha y movimiento incluye product_id. GET /api/v1/inventory/movements?code=00001271 consulta la asignación vigente. Con ?product_id=UUID se obtiene el historial de esa identidad incluso tras su retirada. Para eliminar, usa removals/preview y devuelve la propuesta completa con su UUID a removals/confirm. El DELETE individual heredado sigue archivando. Una devolución de una identidad retirada admite restock=false y rechaza la reposición automática con 409.
