# Inventario local y kardex

Una ficha identifica una variante mediante su código oficial. Las copias indican cuántas etiquetas imprimir. Las unidades físicas cambian exclusivamente al registrar movimientos. Antes del primer movimiento se muestra saldo cero.

```mermaid
erDiagram
    productos ||--o{ movimientos : registra
    productos {
        varchar codigo UK
        boolean active
        boolean print_issue
    }
    movimientos {
        bigint id PK
        varchar codigo FK
        varchar kind
        int quantity
        int balance
        varchar reason
        varchar request_key
        timestamptz created_at
    }
```

INITIAL_STOCK solo puede abrir el kardex. ADJUSTMENT_IN y RETURN_IN suman. ADJUSTMENT_OUT y RETURN_OUT restan. Se requiere motivo y cantidad entera positiva. El saldo debe seguir entre cero y 999 999 999. PURCHASE solo se genera desde una compra confirmada y su anulación usa RETURN_OUT. SALE se origina en Ventas. Solo se archivan fichas con saldo cero. Se conservan el código y las referencias.

## Transacción

1. Abrir BEGIN IMMEDIATE en SQLite o bloquear la variante con SELECT FOR UPDATE en PostgreSQL.
2. Buscar la clave única (codigo, request_key). Si coincide la operación, devolver el movimiento original. Si cambió la petición, rechazarla.
3. Leer el último saldo por (codigo,id), validar y añadir una fila con el saldo posterior. Un índice único parcial protege la apertura.
4. Confirmar o deshacer la transacción completa. El saldo se deriva de la última fila, sin un contador paralelo.

El orden del kardex sigue el id de inserción. Las fechas se guardan en UTC. Las escrituras deben pasar por la aplicación. Las restricciones SQL cubren claves, cantidades y límites, mientras que el cálculo entre filas depende del caso de uso. Una corrección requiere otro movimiento.

SQLite conserva user_version 2 del catálogo y registra la revisión 2 en inventory_schema al iniciar la API. Requiere SQLite 3.35 o posterior por RETURNING. PostgreSQL requiere alembic upgrade head hasta 0006. El downgrade elimina el historial y solo debe ensayarse sobre bases desechables. La herramienta migrate_catalog transfiere fichas y excluye movimientos y compras. Nunca cambiar de motor sin conciliar existencias y conservar respaldos.

## Apertura de La Molina

1. Verifica el motor en Configuración → Sistema. Conserva una copia del archivo y un respaldo verificado de la base. Trabaja primero en una copia temporal con el mismo esquema. Evita actividad simultánea durante el corte.
2. En Inventario descarga la plantilla. Usa códigos de ocho dígitos como texto. El lector completa con ceros los códigos numéricos cortos. Confirma con el sistema de origen que sean correctos. SKU no sustituye al código comercial.
3. Elige solo catálogo, solo stock para fichas existentes o ambos. Para dos archivos activa Stock en otro archivo. Usa un maestro con una fila inequívoca por código y el saldo físico de una sola sucursal al cierre del día indicado. Filtra otras sedes en una copia. Las cantidades proceden únicamente del archivo de stock. Concilia códigos discrepantes antes de avanzar. Una fila sin saldo requiere revisión, nunca se convierte automáticamente en cero.
4. Selecciona hojas y cabeceras, revisa el mapeo y aplícalo. Límite por hoja de 5000 filas y 60 columnas. Comprueba fecha ISO, categoría, marca, modelo y precio de venta. Los datos opcionales de procedencia se guardan en el detalle del lote. No se sobrescriben fichas existentes.
5. Revisa la tabla editable y valida. Descarga los errores JSON. Compara unidades, costo conocido en céntimos y valor potencial contra el cierre externo. La confirmación vuelve a validar todo. Una discrepancia revierte el lote.
6. Comprueba Kardex y existencias por muestreo. No importes como operativas ventas anteriores o iguales al cierre. Las fotos, datos reales y exportaciones quedan fuera de Git.

El identificador del lote se deriva de filas ordenadas, modo, sede y fecha. El índice parcial por código impide abrir dos veces aunque se cambie de archivo. Una apertura positiva genera INITIAL_STOCK. Una apertura en cero se registra sin fabricar movimiento. El conteo posterior guarda el valor observado y ajusta únicamente la diferencia. La reversión registra el motivo y una salida compensatoria si el último movimiento sigue siendo el de apertura para todo el lote. Conserva las fichas y la reserva del código. Regulariza mediante conteo después de una reversión.

En Inventario → Importación → Lotes importados, revisa los códigos antes de revertir. Se mantienen las fichas preexistentes y pasan a Eliminados las altas identificadas del lote. El sistema bloquea la reversión completa si detecta conflictos, incluidos movimientos posteriores, o cambios y referencias adicionales en las altas. Los lotes antiguos de solo catálogo sin información de altas quedan bloqueados. Para aperturas antiguas se compensa la entrada conservando las fichas. El importador Excel de Productos registra solo las altas nuevas desde esta revisión. Los archivos anteriores sin registro de lote requieren selección manual.

## Baja de productos

En Productos, selecciona hasta 500 fichas. Una ficha sin referencias se borra definitivamente. Con historial se conserva fuera del catálogo activo. La búsqueda conservadora en documentos JSON puede reservar una ficha por una coincidencia indirecta. Con stock se exige motivo y aceptación de la salida. Para varias fichas con alguna existencia escribe ELIMINAR. El valor usa costo unitario conocido, con prioridad para la compra confirmada más reciente sobre la apertura. Las unidades sin costo se informan aparte.

La confirmación vuelve a revisar el estado bajo bloqueo y registra la baja completa en una transacción. El Kardex conserva el motivo y el identificador de baja. Cancelar antes de confirmar no registra nada. Restaurar desde Eliminados reactiva la ficha sin recuperar saldo. Archivar sigue requiriendo saldo cero.

```mermaid
flowchart LR
 Excel --> Hoja --> Mapeo --> Conciliar --> Validar
 Validar -->|Errores| Editar --> Validar
 Validar -->|Conforme| Confirmar --> Lote --> Kardex
 Lote -->|Sin movimientos posteriores| Compensar --> Kardex
```

```mermaid
flowchart LR
 Propuesta --> Borrador --> Revision --> Compra
 Compra -->|Confirmación| PURCHASE --> Kardex
 Conteo --> Diferencia --> Ajuste --> Kardex
 Kardex --> Saldo
 Etiquetas --> Impresora
```
