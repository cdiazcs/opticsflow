# OpticsFlow REST 0.4.0.dev0

Uso local con documentos ficticios. Levanta Uvicorn siguiendo [desarrollo](DEVELOPMENT.md). La dirección base es http://127.0.0.1:8000. Swagger está en /docs, ReDoc en /redoc y el contrato JSON en /openapi.json. Las interfaces de documentación predeterminadas pueden requerir conexión para descargar JavaScript y CSS.

## Sesión y salud

Solo se admiten hosts localhost y 127.0.0.1. No hay CORS habilitado. /health y /health/live comprueban el proceso. /health/ready exige que se pueda consultar el catálogo configurado (SQLite v2 o PostgreSQL con revisión Alembic 0001). Devuelve 503 si falta el esquema. No garantiza espacio libre ni prueba escrituras. Usar un único proceso con el token temporal. Si se configura OPTICSFLOW_TOKEN, /session se desactiva. Pega el valor de X-FML en Authorize de Swagger. El token temporal restringe peticiones del navegador, pero cualquier proceso local puede solicitarlo. No identifica usuarios.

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
