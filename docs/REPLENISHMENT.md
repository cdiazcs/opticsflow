# Reposición supervisada

En /replenishment selecciona una ventana móvil de 30, 60 o 90 días hasta hoy. Se muestran ventas netas de las tres ventanas. Antes de verificar, comprueba que las fuentes cubren todo el período, las variantes están identificadas y los saldos son fiables. La disponibilidad es global aunque filtres la demanda por sucursal.

| Magnitud | Cálculo |
| --- | --- |
| Demanda diaria d | Unidades netas / días de ventana |
| Cobertura | Stock disponible / d, si d es positiva |
| Posición P | Disponible + pedidos válidos pendientes |
| Punto de reorden | d × días de entrega + seguridad |
| Objetivo T | d × (entrega + revisión) + seguridad |
| Compra sugerida | Redondear max(0, T − P) hacia arriba al múltiplo del empaque |
| Inversión | Cantidad × última base unitaria de compra conocida |

Ejemplo sintético. Con 15 unidades en 30 días, 5 días de entrega, 7 de revisión, seguridad 2, saldo 2 y una unidad en tránsito, el objetivo es 8 y faltan 5. En paquetes de dos se sugieren 6. La prioridad es alta si hay faltante y la posición no supera el punto de reorden, media si solo falta para el objetivo y baja si la posición basta.

Los pedidos en tránsito se introducen manualmente para un único código. La seguridad está en unidades. El cálculo usa Decimal antes de redondear. Una estimación sin costo queda sin importe. La selección y el ajuste se exportan por separado de la sugerencia original. No crean pedidos.

No se sugieren cantidades con saldo desconocido, quiebres, historial corto, cobertura sin verificar, demanda nula o ventas concentradas en un día. Un quiebre censura la demanda, porque sin mercadería no se observa cuántos clientes habrían comprado. No se estiman ventas perdidas. Con pocos días de venta revisa manualmente la intermitencia. Solo se consideran variantes activas. Desactiva las discontinuadas.

Los grupos suman saldos y unidades. Como mínimo de días distintos se toma el máximo observado en una variante del grupo. Es conservador y puede subestimar días distintos. La falta de historial de una variante bloquea la sugerencia conjunta. La agrupación por proveedor y material usa la última compra confirmada. Sin composición de compra conocida no se calcula inversión del grupo.

## Surtido y compra asistida

La vista permite agrupación adicional por modelo. Rojo significa urgente, naranja próxima reposición, verde posición suficiente, azul demanda nula observada con disponibilidad verificada y gris información insuficiente. El presupuesto se calcula con cantidades editadas. Si falta el costo de alguna línea seleccionada no se informa un total completo.

En modo variante, elige cantidades positivas y pulsa Crear borrador de compra. Se abre el editor con líneas y asignaciones propuestas. El borrador está en memoria hasta Guardar borrador. Revisa proveedor, documento, precio, base e impuestos. Los grupos no determinan una composición de compra. Los pedidos en tránsito son un dato manual y deben excluir lo recibido. Los borradores no se suman como pedidos pendientes.

```mermaid
flowchart TD
 Ventana --> Disponibilidad
 Disponibilidad -->|Incompleta| Revisar
 Disponibilidad -->|Verificada| Frecuencia
 Frecuencia -->|Insuficiente| Revisar
 Frecuencia -->|Suficiente| Demanda
 Demanda --> Objetivo --> Descontar[Restar stock y pendientes]
 Descontar --> Redondear --> Sugerir
 Sugerir --> Seleccion --> Borrador
```
