# Compras y conciliación

En /suppliers registra un RUC de once dígitos y una razón social. El RUC es inmutable. En /purchases puedes filtrar por proveedor, estado y fechas. Abre /purchases/new para registro manual o /purchases/import para extraer el documento. Trabaja exclusivamente con datos sintéticos hasta contar con control de acceso y respaldo verificado.

1. Elige emisor y revisa comprobante, fecha, moneda, condiciones y totales. La primera versión opera en PEN.
2. Comprueba descripción, códigos, atributos y cantidades enteras por línea. Los costos de compra permanecen separados del precio de venta.
3. Selecciona variantes activas. Si falta una, regístrala desde el enlace de catálogo y búscala por su código oficial. Una línea de tres unidades podría asignarse como dos azules y una verde.
4. Guarda un borrador con importes válidos o valida la distribución y guarda la revisión. Todavía no hay movimientos.
5. Revisa el detalle y confirma expresamente. Las compras cerradas quedan protegidas contra edición. La anulación resta las cantidades mediante salidas compensatorias y falla si alguna quedaría negativa.
6. Prepara las etiquetas desde la compra confirmada. Ajusta las copias en /labels sin cambiar existencias. Divide lotes mayores al límite de 500 copias del motor original.

![Compra sintética confirmada](screenshots/purchase.png)

## Modelo y estados

```mermaid
erDiagram
    suppliers ||--o{ purchases : emite
    purchases ||--|| invoice_imports : conserva
    purchases ||--o{ purchase_items : confirma
    purchase_items ||--|{ purchase_allocations : distribuye
    productos ||--o{ purchase_allocations : identifica
    movimientos ||--o{ purchase_allocations : respalda
```

El documento JSON conserva la revisión editable. La instantánea de ingreso conserva la procedencia inicial. Al confirmar se materializan líneas y distribuciones, cada una con referencia a la entrada y, si corresponde, a la reversión. DRAFT y PENDING_REVIEW permiten editar. CONFIRMED admite anulación. CANCELLED es terminal. La serie se normaliza a mayúsculas y la clave usa el correlativo sin ceros iniciales. El número de presentación conserva los ceros. La combinación proveedor, tipo, serie y correlativo queda reservada incluso al anular.

## Dinero y consistencia

Los importes se reciben como texto y se validan con Decimal. Los costos admiten seis decimales y los importes monetarios dos. NUMERIC almacena los campos económicos. SQLite usa afinidad numérica y puede convertirlos a punto flotante para agregaciones. La confirmación relee los decimales de la revisión textual. El subtotal suma bases netas tras descuentos de línea. El total se compara con subtotal menos descuento global más impuestos declarados. Se advierte por diferencias de hasta un céntimo y se bloquean diferencias mayores. Si faltan impuestos de línea se pide revisar el global. Nunca se aplica una tasa predeterminada.

Una transacción toma la compra, verifica la versión revisada y bloquea las variantes por código ascendente. PostgreSQL usa FOR UPDATE y SQLite BEGIN IMMEDIATE. La referencia de movimiento deriva del id de compra y de la operación. Un reintento confirmado devuelve la compra sin volver a sumar. Una línea fallida revierte toda la transacción. Las etiquetas solo consultan la distribución. Las compras nuevas se deben registrar con la API, nunca mediante inserciones manuales en el kardex.

## Costes de conciliación

Para N variantes, H asignaciones confirmadas del emisor y L líneas se construyen diccionarios en O(N + H) temporal y espacial, con longitudes acotadas. Un código, una referencia histórica o una clave de atributos se consultan en O(1) esperado más candidatos. Las referencias históricas de compras anuladas se excluyen. Se normalizan espacios y separadores conservando ceros de color. Las coincidencias por alias o semejanza son sugerencias. El peor caso aproximado compara L líneas con M modelos, O(L·M·K²) para cadenas de hasta K caracteres, más la ordenación de candidatos. La respuesta limita sugerencias a 15 por línea. La revisión humana decide cada distribución.

El panel cuenta compras confirmadas por fecha de emisión según el mes de Lima. Distingue estados acumulados, proveedores, últimas compras y hasta doce meses con actividad. Las devoluciones de inventario manuales no cambian el estado de una compra.
