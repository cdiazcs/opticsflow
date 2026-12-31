# Ventas internas · 0.7.0

## Registro y reversión

En /sales/new busca por catálogo o escanea un código de ocho dígitos seguido de Enter. Una línea por variante. Indica sucursal, tipo, número, fecha de emisión, precio unitario antes de impuestos, descuento de línea e impuesto total explícito, incluso cero. Usa importes PEN sin separador de miles. El costo histórico unitario, material y proveedor solo deben consignarse si están documentados. Evita nombres de clientes y datos clínicos. Esta operación interna carece de validez fiscal.

El borrador DRAFT no reserva existencias. Al confirmar, la transacción bloquea la venta, comprueba saldos y registra SALE por variante en orden de código. Un faltante revierte todo. CONFIRMED acepta devoluciones hasta la cantidad disponible. Se pasa a PARTIALLY_RETURNED o RETURNED. Cada solicitud usa un UUID estable y solo las piezas aptas generan RETURN_IN. Repetir la misma clave con cantidades distintas produce conflicto.

Una anulación CANCELLED descarta el borrador o compensa todas las salidas confirmadas si se recuperaron las piezas. Si hubo devolución previa, devuelve únicamente el remanente. Se conserva el kardex. Para evitar errores de redondeo se calcula la parte proporcional acumulada del neto devuelto y se resta lo ya revertido. Se prorratea el impuesto del documento. Verifica manualmente operaciones con tasas mixtas.

Los estados UNKNOWN, UNPAID, PARTIAL y PAID describen los cobros originales. Una devolución comercial no registra una transferencia bancaria. El saldo original es total menos pagado.

## Importación supervisada

1. En /sales/import elige CSV, XLS o XLSX y la hoja. Se buscan encabezados entre las primeras 25 filas. Revisa el mapeo, las fechas, los ceros iniciales y el período de la fuente. Corrige y valida antes de confirmar. El límite es 5000 filas.
2. En HISTORICAL (predeterminado) usa DETAIL para líneas o DOCUMENT para totales sin detalle. Incluye sucursal, tipo, documento, fecha, moneda PEN y, por línea, código, cantidad y precio. Total, impuesto y pagado son del documento, una vez o repetidos de forma idéntica. No distribuyas un descuento global entre líneas sin evidencia. Con impuestos desconocidos verifica la base del importe. Un total incompatible bloquea la carga.
3. ROTATION conserva cantidades por código sin fecha en el historial de cada lote. Repetir el mismo conjunto ordenado da el mismo identificador. No se agregan lotes entre sí. Existencias, catálogos y costos de compra no son ventas. Un saldo cero tampoco demuestra una venta.
4. OPERATIONAL requiere detalle y autorización expresa para descontar. No usar para reconstruir ventas anteriores. Los documentos históricos nunca generan movimientos ni admiten reversión operativa.
5. VALID y DUPLICATE permiten confirmar el lote ordinario. Corrige INCOMPLETE, UNMATCHED, CONFLICT y UNDATED. Solo ROTATION admite UNDATED. La confirmación vuelve a validar dentro de una transacción.

La clave única combina sucursal, tipo y número normalizado sin espacios ni ceros redundantes del sufijo numérico. La referencia externa opcional también es única globalmente. Se compara el contenido canónico de la operación. Una diferencia exige conciliación manual. Un documento resumido y su detalle no se suman automáticamente. Si cambian todos los identificadores entre sistemas, hace falta conciliarlos antes de importar.

## Evidencia pendiente

No se encontraron private_samples/invoices ni private_samples/sales durante el día 6. Queda pendiente verificar, en vista previa local, hojas, encabezados, períodos, líneas, cantidades, productos, incertidumbres, impuestos y totales de los originales. Comparar los identificadores entre fuentes antes de cualquier confirmación. No adjuntar archivos reales ni capturas privadas.

## Corte, medios de pago y motivos

Una apertura importada corresponde al cierre del día de corte. Para esa variante, la salida requiere la misma sucursal y una fecha posterior. Las aperturas manuales antiguas sin metadatos no permiten deducir un corte. Verifica sus fechas antes de habilitar operaciones. Los reportes externos parten en modo histórico. La serie forma parte de document, por ejemplo B001-00123. El resumen por documento comparte identidad con las líneas. Si la fuente utiliza otros números para la misma operación, concílialos antes de importar.

Se admiten Efectivo, Yape, Plin, Tarjeta, Transferencia y Mixto. El método puede quedar desconocido. Mixto no descompone el importe por canal. El cliente opcional es un alias interno. Evita información sensible. El Excel de ventas exporta cabeceras filtradas y omite el alias. Los importes se expresan en céntimos. Para devoluciones o anulaciones incluye reason obligatorio. La clave de devolución identifica un intento con el mismo contenido y motivo. Para reintegrar existencias de una ficha archivada primero hay que restaurarla.

```mermaid
flowchart TD
 Historico --> Validar --> SinSalida[Informe sin movimiento]
 Nueva --> Borrador --> Confirmar
 Operativa --> Conciliar --> Confirmar
 Confirmar -->|Saldo y fecha válidos| SALE
 SALE --> Devolver -->|Apta| RETURN_IN
 Devolver -->|Dañada| SinReingreso
 SALE -->|Anular con motivo| Compensar
```
