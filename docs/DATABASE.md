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
