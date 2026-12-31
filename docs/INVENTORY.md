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

INITIAL_STOCK solo puede abrir el kardex. ADJUSTMENT_IN y RETURN_IN suman. ADJUSTMENT_OUT y RETURN_OUT restan. Se requiere motivo y cantidad entera positiva. El saldo debe seguir entre cero y 999 999 999. PURCHASE solo se genera desde una compra confirmada y su anulación usa RETURN_OUT. SALE sigue reservado. Las bajas conservan historial y saldo, excluyen sus unidades del indicador disponible e impiden nuevos movimientos mientras duren.

## Transacción

1. Abrir BEGIN IMMEDIATE en SQLite o bloquear la variante con SELECT FOR UPDATE en PostgreSQL.
2. Buscar la clave única (codigo, request_key). Si coincide la operación, devolver el movimiento original. Si cambió la petición, rechazarla.
3. Leer el último saldo por (codigo,id), validar y añadir una fila con el saldo posterior. Un índice único parcial protege la apertura.
4. Confirmar o deshacer la transacción completa. El saldo se deriva de la última fila, sin un contador paralelo.

El orden del kardex sigue el id de inserción. Las fechas se guardan en UTC. Las escrituras deben pasar por la aplicación. Las restricciones SQL cubren claves, cantidades y límites, mientras que el cálculo entre filas depende del caso de uso. Una corrección requiere otro movimiento.

SQLite conserva user_version 2 del catálogo y registra la revisión 2 en inventory_schema al iniciar la API. Requiere SQLite 3.35 o posterior por RETURNING. PostgreSQL requiere alembic upgrade head hasta 0004. El downgrade elimina el historial y solo debe ensayarse sobre bases desechables. La herramienta migrate_catalog transfiere fichas y excluye movimientos y compras. Nunca cambiar de motor sin conciliar existencias y conservar respaldos.
