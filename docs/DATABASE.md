# Catálogo PostgreSQL 16

Desde 0.5.0 la revisión PostgreSQL 0002 agrega movimientos e indicador de impresión. Consulta [inventario](INVENTORY.md). Las mediciones siguientes corresponden al catálogo de la revisión 0001.

La revisión 0001 definía únicamente productos. La tabla técnica alembic_version registra la revisión aplicada. En 0002 cada variante puede tener múltiples movimientos.

```mermaid
erDiagram
    productos {
        bigint id PK
        varchar codigo UK
        varchar categoria
        varchar marca
        varchar modelo
        varchar color
        varchar talla
        numeric precio
        smallint copias
        boolean active
        text_array variante UK
        timestamptz created_at
        timestamptz updated_at
    }
```

Todas las columnas son obligatorias. El id interno se genera por identidad. El código manual conserva ocho dígitos, incluidos ceros iniciales. Los textos comerciales admiten hasta 160 caracteres, con cadena vacía para color o talla ausentes. Precio NUMERIC(8,2) positivo y menor a un millón, copias entre 1 y 500. El ORM actualiza updated_at al modificar la fila. La variante generada usa marca, modelo, color y talla normalizados. Una baja conserva las dos restricciones únicas.

SQLite local serializa escritores y guarda la identidad en JSON. PostgreSQL permite escritores sobre filas independientes. En READ COMMITTED cada sentencia ve los cambios confirmados al iniciarse. Dos altas pueden superar la consulta previa y competir por la misma clave. UNIQUE decide cuál gana. FOR UPDATE protege la lectura seguida de modificación parcial de una misma fila. En lecturas agrupadas REPEATABLE READ READ ONLY mantiene una instantánea común para total y página.

## Medición local

Con OPTICSFLOW_BENCH_URL apuntando a una base exclusiva terminada en _bench, ejecutar desde la raíz con el entorno activo

```sh
python -m src.opticsflow.tools.benchmark_catalog 1000 10000 100000
```

PostgreSQL 16.4 local por socket Unix. Una muestra sintética por tamaño con 100 marcas y todos activos. Carga en segundos con generación, validación y persistencia por bloques de 5000. Índices en bytes. Las cinco últimas columnas son milisegundos de ejecución SQL según EXPLAIN ANALYZE después de ANALYZE. Excluyen planificación, HTTP y serialización.

|Filas|Carga s|Índices B|Código exacto|Marca|Modelo parcial|Activo|Página a mitad|
|---:|---:|---:|---:|---:|---:|---:|---:|
|1000|0.107|327680|0.011|0.028|0.134|0.016|0.066|
|10000|1.844|2359296|0.009|0.018|1.023|0.013|0.410|
|100000|16.474|26714112|0.010|0.022|8.183|0.011|3.350|

Un B-tree mantiene claves ordenadas en un árbol equilibrado. Index Scan localiza el inicio y recorre coincidencias, típicamente O(log N + k) para k filas contiguas. Código usó su índice único. Marca usó (marca,codigo) mediante Bitmap Index Scan con 1000 filas e Index Scan después. La igualdad por código no mide la búsqueda libre REST.

Sequential Scan lee la tabla completa, O(N) para el fragmento de modelo con comodín inicial. OFFSET descarta filas hasta la posición solicitada, O(offset + 25) en el recorrido ordenado observado. Estado y página usaron el índice de código. El índice (active,codigo) apunta a listas ordenadas de un estado minoritario. Su beneficio queda por medir con bajas reales simuladas. Cada índice consume espacio O(N) y añade trabajo a las escrituras, típicamente O(log N) por inserción. Estas muestras no predicen latencias de producción.

## Operaciones y migración integral · 0005

SQLite REST se utiliza por defecto en desarrollo. PostgreSQL de prueba exige una base con sufijo _test y crea esquemas efímeros. Para operación local se recomienda PostgreSQL 16, rol de aplicación sin privilegios administrativos y volumen pg_catalog_data. Mantén estable el nombre de proyecto Compose. El pool comprueba conexiones y limita concurrencia. La preparación consulta la versión Alembic. No basta que el proceso esté vivo.

La revisión 0005 añade tablas auxiliares sin reescribir movimientos. En SQLite su creación es transaccional e idempotente. El índice parcial one_opening se aplica solo a cantidades informadas, incluido cero. Las lecturas de saldo aprovechan ix_mov_code_id. Las escrituras bloquean las variantes en orden de código en PostgreSQL y usan BEGIN IMMEDIATE en SQLite.

```mermaid
erDiagram
 productos ||--o{ movimientos : registra
 productos ||--o{ stock_lines : participa
 stock_batches ||--|{ stock_lines : contiene
 productos ||--o{ physical_counts : concilia
 suppliers ||--o{ purchases : provee
 purchases ||--o{ purchase_items : detalla
 purchase_items ||--o{ purchase_allocations : distribuye
 productos ||--o{ purchase_allocations : recibe
 sales ||--o{ sale_items : incluye
 productos ||--o{ sale_items : identifica
 sales ||--o| sale_notes : complementa
 sales ||--o{ sale_returns : compensa
 sale_returns ||--o| return_reasons : explica
```

### Transferencia REST

Usa una copia coherente de SQLite REST de la revisión de ventas o posterior. El catálogo legacy tiene otro esquema. Detén las escrituras durante el corte autorizado y prueba primero en aislamiento. Apunta OPTICSFLOW_DATABASE_URL a una base PostgreSQL vacía, con un usuario propietario del esquema de destino. Configura el secreto fuera del repositorio. El servidor Compose no publica el puerto de PostgreSQL. Si usas Compose, ejecuta dentro del servicio api con la copia montada de solo lectura.

```bash
.venv/bin/alembic upgrade head
.venv/bin/python -m src.opticsflow.tools.transfer /ruta/copia.sqlite --dry-run
```

Se abre SQLite en modo lectura. Se verifican integridad, claves foráneas, tablas desconocidas y destino vacío. Se copian tablas en orden de dependencia por bloques de 500, conservando identificadores referenciados y regenerando la clave calculada del catálogo. Se revisan conteos, cadena de saldos y saldos finales. El ensayo ejecuta las inserciones y revierte la transacción. Solo con autorización, respaldo y conciliación sustituye --dry-run por --apply. No se mezclan datos con un destino poblado. Revisa adicionalmente totales monetarios, referencias y casos de devolución. Conserva el origen hasta validar el cambio.

## Bajas · 0006

La migración agrega removal_receipts y removed_products. La primera conserva la clave y la huella de selección de cada baja o el motivo de reversión del lote. La segunda asocia las fichas retiradas con su comprobante. Restaurar quita la asociación y conserva el comprobante para impedir que un reintento vuelva a descontar stock. SQLite inicializa ambas tablas al arrancar la API. En PostgreSQL respalda la base y aplica alembic upgrade head antes de arrancar. Un downgrade perdería esta distinción de estados.

## Costo de referencia · 0007

La tabla reference_costs guarda un costo unitario nullable en céntimos por código. Una fila con NULL expresa costo desconocido por decisión del usuario. Sin fila, la valoración consulta la compra confirmada más reciente y luego los costos de apertura. El valor manual prevalece hasta que se edite. Ninguna modificación recalcula ventas ni documentos de compra. SQLite crea la tabla al inicializar la API. PostgreSQL requiere aplicar la revisión 0007 tras verificar el destino y su respaldo. La transferencia admite bases anteriores sin la tabla.

## Identidades y recuperación · 0008

El [diagrama de inventario](INVENTORY.md) muestra las relaciones. Cada alta crea un UUID. Solo las fichas vigentes ocupan el índice único de código y de variante. Una baja cierra la vigencia y borra la ficha operativa. Sin referencias se retiene únicamente la asignación temporal para detectar colisiones en importaciones. Con referencias se conserva una instantánea histórica y los movimientos siguen ligados al UUID. Las devoluciones se concilian contra las líneas originales. Archivar reserva código y variante.

Una asignación única vigente admite la carga inicial de ventas anteriores al alta local. Para códigos reutilizados se comparan fechas civiles de Lima. La vigencia inicial de fichas migradas tiene inicio desconocido. Si dos asignaciones coinciden el mismo día o falta una correspondencia, revisa el documento y concilia manualmente antes de continuar. El resumen de ventas marca esas filas como conflicto.

### SQLite en Ubuntu

Detén las escrituras. Define OPTICSFLOW_DATA con el directorio de la instancia elegida. Desde la raíz crea un respaldo privado y ensaya la migración sobre una copia temporal.

```bash
umask 077
backup_dir=$(mktemp -d "$HOME/opticsflow-XXXXXXXX")
export backup_dir
.venv/bin/python - <<'PY'
import os, sqlite3
from pathlib import Path
from contextlib import closing
source = Path(os.environ["OPTICSFLOW_DATA"]) / "catalog-api.sqlite"
target = Path(os.environ["backup_dir"]) / "catalog.sqlite"
with closing(sqlite3.connect(source.resolve().as_uri()+"?mode=ro",uri=True)) as db, closing(sqlite3.connect(target)) as copy:
    db.backup(copy)
    assert copy.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
print(target)
PY
.venv/bin/python -m src.opticsflow.tools.review_retired "$backup_dir/catalog.sqlite" --dry-run
```

Revisa saldos, fichas ausentes y marcas activas. La API SQLite aplica la migración al iniciar. Si falla, la transacción revierte. Para recuperar, con la API detenida copia el respaldo a un directorio nuevo como catalog-api.sqlite y arranca la versión anterior con OPTICSFLOW_DATA apuntando a ese directorio. Conserva el directorio original para investigar.

### PostgreSQL en Ubuntu

Con las escrituras detenidas usa el [procedimiento de respaldo y restauración](BACKUP_RESTORE.md). Verifica primero una restauración en una base aislada. Configura OPTICSFLOW_DATABASE_URL para esa copia y ejecuta desde la raíz.

```bash
.venv/bin/python -m src.opticsflow.tools.review_retired --postgres --dry-run
.venv/bin/alembic upgrade head
.venv/bin/alembic check
```

El diagnóstico PostgreSQL consulta en modo de solo lectura. La migración comprueba las referencias y reconstruye cada saldo antes de retirar restricciones. Repite en la instancia de destino tras conciliar la copia. Para recuperar una base con códigos reutilizados restaura el respaldo en una base nueva y conecta la versión previa. El downgrade se bloquea cuando hay identidades retiradas. Mantén suspendidas las escrituras hasta validar el resultado.
