# Analítica descriptiva

Los informes usan la fecha de emisión local (America/Lima). Semana ISO, bimestre enero–febrero y demás cortes calendario. El rango incluye ambos extremos. El período anterior contiene el mismo número de días inmediatamente anteriores. Una ventana parcial puede cortar un mes. No se rellenan con ceros días o meses sin comprobantes. Los avisos señalan el día en curso y la cobertura incierta.

## Bases y fórmulas

- Se excluyen borradores y anulaciones. Las devoluciones actualizan la venta en su fecha original. Es una lectura comercial retrospectiva.
- Bruto antes de impuesto = suma de cantidad × precio antes de descuentos. Neto documental = total tras descuentos e impuesto declarado menos reversiones. Sin impuesto informado se usa el importe disponible y se advierte la incertidumbre. Ticket = neto / documentos, incluyendo ventas totalmente devueltas. Variación porcentual = 100 × (neto actual − anterior) / anterior.
- Con filtros de producto y en rankings se usa el neto de líneas antes de impuestos. No se atribuyen cobros completos a una marca. Los cobros y saldos originales son independientes del margen.
- Unidades netas = vendidas − devueltas. Costo de venta = suma de unidades netas × costo histórico unitario declarado. Margen bruto = neto de líneas − costo de venta. Porcentaje = 100 × margen / neto de líneas. Faltan gastos operativos para calcular utilidad neta.
- Los registros sin detalle cuentan para importes documentales. Los rankings cubren únicamente líneas documentadas. Sin costo o base comparable no se publica margen global. Un denominador cero o un dato desconocido produce null. Cero conocido sí se presenta.
- ABC ordena por unidades, ingreso o margen. El denominador suma contribuciones positivas conocidas. El acumulado **anterior** a cada bloque de empates determina su clase. Por debajo de 80 % es A, por debajo de 95 % es B y el resto C. Los umbrales son editables. El artículo que cruza el corte permanece en su clase. Contribuciones no positivas o desconocidas quedan sin clasificar.
- Disponible = suma de últimos saldos de variantes activas. Agotado requiere saldo conocido igual a cero. Crítico significa entre una unidad y el límite inclusivo. Potencial = stock × precio de catálogo. Valor estimado = stock × costo unitario redondeado de la última compra confirmada. No es valoración contable. Los totales incompletos quedan sin valor.
- Edad desde primera entrada, días desde última venta y desde último movimiento miden eventos distintos. No hay seguimiento físico por lote. Los cortes predeterminados son 30, 60, 90, 180 y 365 días. El filtro idle positivo exige existencias y días mínimos sin movimiento.
- Rotación verificada = unidades netas / saldo diario promedio. Cada saldo pesa por los días hasta el siguiente movimiento, limitado a la ventana. El día actual usa el último saldo disponible. Se exige historial suficiente sin quiebres.

## Costo y exportación

SQL agrupa primero por documento y luego por fecha para evitar multiplicar cobros al unir líneas. Con D fechas y G grupos, la aplicación procesa O(D) fechas y ordena O(G log G) en memoria O(D + G). Para M movimientos, las ventanas SQL pueden requerir O(M log M) por ordenación. Se transmite una fila por variante activa y se pagina tras clasificar. Conviene medir con volúmenes reales antes de materializar resúmenes.

Excel y CSV incluyen filtros, fecha, advertencias, fuente y totales aditivos disponibles en céntimos PEN. Se escapan prefijos de fórmula. Usa XLSX para conservar códigos como texto, o importa CSV con separador punto y coma y columna código de tipo texto. Abrir CSV automáticamente puede eliminar ceros en algunas hojas de cálculo.

## Panel ejecutivo

El selector controla la ventana de ventas. El stock es actual y global. Los filtros por atributos se aplican a las variantes. La compra confirmada del período usa el total de comprobantes de compra en PEN por fecha de emisión. Cuando el filtro de ventas no se puede atribuir a las compras se omite la cifra. La comparación no representa flujo de caja. El gráfico de métodos cuenta documentos por método declarado, no soles cobrados.

El costo indicativo procede de la última base de compra confirmada por unidad o, en su ausencia, del costo declarado en la importación vigente. Se publica el subtotal con costo conocido y la cobertura en variantes. No se usa para completar costos históricos de venta. El indicador sin movimiento exige saldo positivo y al menos 90 días desde el último movimiento. El gráfico de baja rotación separa días desde la última venta de antigüedad física. Las fichas sin fecha de venta se revisan en inventario.
