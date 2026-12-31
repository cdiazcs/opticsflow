# Bitácora de aprendizaje

## Fase 1.1 · Reproducibilidad

- **Índice de Git.** El índice es la lista preparada para el próximo commit. Una prueba podía pasar gracias a un Excel presente en el disco pero ausente de esa lista. Exportar un índice temporal permite detectar esa diferencia sin cambiar el staging real.
- **Contexto Docker.** Git decide qué archivos puede recibir un colaborador. Docker decide qué archivos recibe el constructor. Por eso la imagen necesita su propia lista de entradas y conserva vendor, aunque prescinda de ejemplos y facturas.
- **Dependencias.** Una carpeta importable y un paquete instalable son recursos distintos. La copia local de xlrd permite leer XLS, pero pip necesita una distribución para instalarlo. El lanzador de compras solo solicita las tres disponibles en wheels.
- **Recursos HTTP.** Una respuesta 403 también puede mantener abierto un flujo. El bloque with garantiza su cierre aunque falle la aserción sobre el estado.
- **Alcance de las pruebas.** Recibir HTML confirma que el servidor entrega la página. Ejecutar JavaScript, escanear una etiqueta y verificar la impresión física son comprobaciones independientes.

## Fase 1.2 · Pruebas de regresión

La suite pasó de 16 a 39 casos. En Python 3.14, `python3 -BS -W error::ResourceWarning -m unittest discover -s tests -v` produjo 38 éxitos y un fallo esperado. Los subcasos de una prueba se cuentan juntos.

- **Identidad de variantes.** Las parejas de marca y modelo («A|B», «C») y («A», «B|C») producen la misma clave al concatenarlas. La prueba en test_productos.py exige conservar ambas. El montaje comprueba el conflicto concreto fuera de expectedFailure para que otros errores hagan fallar la suite. Al resolver la colisión, retirar el decorador y exigir dos inserciones.
- **Transacciones y concurrencia.** Reabrir SQLite permite verificar qué datos sobrevivieron al rollback. Una barrera coordina dos conexiones que intentan registrar la misma variante. Una inserta y la otra reconoce el registro existente.
- **Formatos de Excel.** Un flujo BIFF5 mínimo y un libro XLSX generados en memoria deben producir la misma fila. Importar ambos deja un único producto. El ejemplo BIFF5 no cubre todas las variantes de contenedores OLE.
- **Medidas y códigos.** El PDF mide 63,4 × 15,5 mm. En una cuadrícula de 8 puntos por mm, 507 × 124 puntos equivalen a 63,375 × 15,5 mm. Se comprueba cada representación y el patrón completo de Code 128 C para 12345678 con control 47. La validación física sigue pendiente.
- **Fronteras.** La plantilla admite modelos de 38 caracteres y rechaza 39. El catálogo admite textos más largos. La API admite 500 copias por lote y rechaza 501 aunque cada línea por separado sea válida.

## Fase 1.3 · Integridad de datos y TDD

- **Rojo, verde y regresión.** Reproducimos el conflicto conocido y las nuevas pruebas de migración fallaron en la versión anterior. La clave estructurada produjo un unexpected success. Quitamos el decorador y comprobamos dos inserciones seguidas de cero reinserciones.
- **Identidad.** Una tupla mantiene los límites de cada campo. JSON conserva esos límites en SQLite. La [ADR 001](decisions/001-variant-identity.md) explica la migración y sus límites.
- **Atomicidad.** La versión y las claves cambian juntas. Una base temporal con dos identidades equivalentes demostró que el fallo de unicidad restaura los valores anteriores. Dos escritores que compiten por una variante reciben un alta y un conflicto.
- **Producto e impresión.** El formulario y la importación comparten validar. La plantilla calcula el tamaño real y señala los campos incompatibles por formato. El catálogo conserva los valores completos. Un PDF requiere caracteres CP1252 y ZPL conserva la conversión de acentos pero rechaza símbolos que se perderían.
- **Contrato HTTP.** Los conflictos y datos inválidos mantienen el 400 con mensaje JSON. SQLite genera un diagnóstico interno y un 503. La preselección no consulta duplicados persistidos, que se comprueban bajo el bloqueo de guardado.

## Fase 1.4 · Separación de responsabilidades

- **Repository.** La aplicación pide coincidencias por código o variante. SQLite decide cómo ejecutar la consulta. La decisión de rechazar u omitir una ficha sigue en el caso de uso.
- **Inyección.** registrar recibe su repositorio como argumento. Las pruebas le pasan Memoria y el servidor le pasa SQLiteProductRepository. Protocol permite esa sustitución sin una jerarquía de clases.
- **Atomicidad.** El caso de uso decide que todas las filas forman una operación. El adaptador abre BEGIN IMMEDIATE y administra la confirmación o reversión. Confirmar cada inserción rompería la garantía.
- **Regresión.** Las 50 pruebas previas se conservaron. Tres pruebas de dominio y cinco de aplicación se ejecutaron en un proceso que no cargó sqlite3, http.server, openpyxl ni xlrd. El doble en memoria no reproduce bloqueos reales.
- **Decisión.** La [ADR 002](decisions/002-modular-architecture.md) registra los compromisos de esta separación.

## Fase 1.5 · Preparación de 0.2.2

- **Historial y trabajo local.** Un commit de ventaja sobre origin/main indica una diferencia con la referencia local conocida. Para saber si el remoto avanzó hace falta actualizar esa referencia. Una modificación sin commit tampoco forma parte de la rama publicada.
- **Salud y persistencia.** GET / permite comprobar el servidor sin abrir la base. Para probar la persistencia se escribe una fila sintética y se vuelve a leer después de recrear el contenedor con el mismo volumen temporal.
- **Matriz de CI.** La misma suite se configura para 3.12 y 3.14. Una ejecución local con una versión solo demuestra el resultado de ese intérprete. El trabajo Docker se ejecuta una vez por flujo y usa su propio proyecto.

## Día 2 · FastAPI y SQLite v2

- **Contratos.** Pydantic describe los datos intercambiados y rechaza campos ajenos. El dominio vuelve a validar la ficha completa después de un PATCH y usa Decimal.
- **Dependencias.** FastAPI entrega al controlador un repositorio por petición. HTTPX permite sustituirlo y comprobar el aislamiento usando una segunda base temporal.
- **Baja lógica.** El indicador active cambia sin borrar la fila. Ambos índices únicos siguen impidiendo reasignar código o variante.
- **Concurrencia.** La vista previa ofrece una instantánea. La confirmación vuelve a comprobar el lote bajo BEGIN IMMEDIATE, pues otra petición pudo modificarlo. El estado propuesto por el cliente se descarta.
- **Observabilidad.** El identificador de petición conecta una respuesta con su registro. La ruta parametrizada evita registrar códigos. La disponibilidad del proceso y la del catálogo pueden diferir.
- **Evidencia.** En Python 3.14 se probaron las dos suites y el reinicio de Uvicorn con datos sintéticos. La resolución de paquetes para 3.12 no sustituye su ejecución. El daemon Docker local no concedió acceso.

## Día 3 · Integridad entre procesos

Partimos de 73 pruebas. Añadimos tres de mapeo y configuración y quince de integración PostgreSQL. Dos sesiones pueden leer una clave libre antes de insertar. La restricción única resuelve la carrera y la transacción revierte el lote perdedor. Un bloqueo de fila resuelve otro problema, conservar los cambios parciales concurrentes.

Ensayamos la revisión 0001 y la transferencia de una fila sintética. La segunda aplicación reconoció la fila existente sin volver a insertarla. En 100 000 filas el código exacto usó índice y el fragmento de modelo recorrió la tabla. [Mediciones](DATABASE.md) y [procedimiento](MIGRATIONS.md). Quedan pendientes la ejecución de Compose, Python 3.12 y el flujo remoto.

## Día 4 · Panel e inventario

Partimos de 91 pruebas de backend. Añadimos cinco escenarios compartidos entre SQLite y PostgreSQL, para 101 pruebas en cada versión de Python (3.12.16 y 3.14.4). Se verificaron los reintentos simultáneos, la disputa por la última unidad, las devoluciones, una reversión tras insertar, el resumen y la independencia de etiquetas e importaciones.

Cinco pruebas de Vitest y dos recorridos Chromium comprobaron la interfaz con datos sintéticos. Los recorridos usan FastAPI real y SQLite temporal. La verificación de PostgreSQL se ejecutó separadamente con esquemas desechables. El navegador permitió corregir el ajuste de códigos en móvil y comprobar las descargas. Pasaron el chequeo de tipos, lint y el build. Docker Compose validó ambas configuraciones. La ejecución del daemon y GitHub Actions sigue pendiente.

La cantidad impresa no describe el saldo. El kardex conserva cada cambio. Una clave idempotente identifica el mismo intento y el bloqueo de la variante serializa operaciones diferentes. La caché del navegador se invalida tras confirmar para reflejar los datos persistidos.

En una copia limpia de frontend, npm ci --offline instaló las 326 dependencias desde la caché local. Pasaron typecheck, lint, las cinco pruebas de componentes y el build de producción. El primer intento encontró EPERM al ejecutar esbuild dentro del entorno restringido. La repetición con ejecución autorizada completó la validación.

## Día 5 · Compras con revisión

Las 108 pruebas de partida pasaron. En Python 3.14 se verificaron 58 históricas, 24 REST con SQLite, 9 de persistencia y extracción y 24 con PostgreSQL 16.4. Se añadieron dos pruebas de frontend y dos recorridos Chromium para un total de 7 pruebas Vitest y 4 de navegador. Son 126 en conjunto.

El XML sintético de doce unidades terminó en una entrada, doce etiquetas y el mismo saldo tras reintentar la confirmación. Una compra manual distribuyó tres unidades entre dos variantes y se anuló mediante salidas compensatorias. También se probó el rollback cuando la segunda variante carecía de stock suficiente.

Poppler leyó dos páginas digitales. Tesseract local con español leyó fotografías sintéticas en tres formatos y un PDF escaneado. Se ejecutó desde un directorio temporal de paquetes verificados, sin instalar paquetes globales. La precisión comercial sigue pendiente. TypeScript, lint y el build se comprobaron localmente. La ejecución de contenedores y GitHub Actions queda pendiente.

Aprendizaje central. Extraer una referencia, decidir la variante y autorizar un movimiento son decisiones distintas. Conservar la evidencia inicial y hacer explícita la revisión permite corregir una lectura sin alterar el historial.

## Día 6 · 0.7.0

La identidad de negocio impide repetir salidas aunque cambie el archivo. Una transacción conserva unidos el documento y el kardex. Agrupar por documento antes de sumar evita duplicar cobros por cada línea. El margen exige costos comparables. Un producto agotado puede conservar demanda invisible.

Se pasó de 126 a 143 pruebas locales con datos sintéticos. Resultado final de 58 clásicas, 33 REST y métricas, 9 de persistencia, 29 sobre PostgreSQL temporal, 9 Vitest y 5 Chromium. En ambos motores el escenario de venta, reintento y devolución dio 10 → 7 → 7 → 8. Tres etiquetas e historial independiente conservaron 8. TypeScript, ESLint, build y configuración Compose validados. Quedan pendientes Docker en ejecución, CI, validación de documentos reales ausentes y análisis del tamaño del paquete web.

## Fase 5.5 · FML Ópticas, La Molina

Se integró la personalización sobre la versión 0.7.0 encontrada en el repositorio. El perfil comercial y el modo demo comparten componentes. La plantilla v2 define la composición y los exportadores traducen la misma geometría a SVG, PDF y ZPL. La API conserva v1 por defecto para que las integraciones existentes no cambien.

La calibración transforma milímetros en puntos de impresora y protege los márgenes del código. Se conserva Code 128 C y el texto de ocho dígitos. La comparación con las dos fotos determina posiciones relativas. La geometría del puente, el plegado, la impresión térmica y la lectura física quedan pendientes según la [guía de validación](FML_LABELS.md).

Validación local con datos sintéticos: 61 pruebas clásicas, 33 REST, 9 de persistencia, 29 en PostgreSQL temporal, 9 Vitest y 6 recorridos Chromium. Total de 147 pruebas satisfactorias. TypeScript, ESLint y compilación de Vite completados. La compilación avisa de un bloque superior a 500 kB.

[Vista de escritorio](screenshots/fml-labels.png) · [Vista móvil](screenshots/fml-mobile.png)

## Fases 5.6 a 5.8 y ampliación del día 6 · 0.7.0

Se amplió el monolito existente. Una baja ya no puede ocultar existencias. El contrato anterior permitía archivar dos unidades. Ahora la prueba exige 409 y verifica la conservación del saldo antes de regularizarlo. La eliminación permanente exige ausencia de referencias. El motivo pasó a ser obligatorio para devoluciones y anulaciones.

La apertura por lote y el conteo físico tienen identidades distintas. Al repetir una apertura de 100 unidades se conservan 100. La compra de 20 lleva a 120. Imprimir etiquetas conserva 120. Una venta de cinco y su reintento dejan 115. Una devolución de dos deja 117. Anular otra operación independiente conserva el saldo final de 117. Se verificaron seis movimientos y tres unidades netas en SQLite y PostgreSQL. La transferencia de ese historial a un esquema temporal preservó los saldos y sus referencias.

Para estimar reposición por surtido se agrupan variantes, se comprueba la disponibilidad y se evita asignar un costo ficticio al grupo. En la interfaz se puede armar un borrador por variantes y revisar sus importes antes de guardarlo. Un stock sin ventas con cobertura verificada se clasifica distinto de un producto sin datos fiables.

Validación de cierre con datos sintéticos. Pasaron 158 pruebas en la ejecución integral (61 históricas, 37 REST y dominio, 9 de persistencia, 35 PostgreSQL, 9 Vitest y 7 Chromium). Se añadieron y ejecutaron aparte dos pruebas unitarias de surtido y disponibilidad. Total de 160 casos satisfactorios. TypeScript, lint, compilación y configuración de Compose pasaron. Persiste el aviso de tamaño de JavaScript. El servidor temporal se cerró. pg_dump y pg_restore recuperaron 100 unidades en otra base aislada. La prueba no utilizó Docker y el daemon no fue accesible.

Se encontraron únicamente los libros de ejemplo. Falta comparar las hojas, campos, identificadores, períodos y saldos con copias privadas antes de cualquier uso operativo. La integración continua remota y el despliegue persistente no se ejecutaron.

## Fase correctiva previa al día 7 · catálogo y etiquetas

- Separé archivo, baja lógica y borrado definitivo. Una ficha con historial mantiene las referencias y el código. Una salida compensatoria lleva el saldo a cero sin reescribir el Kardex. Restaurar recupera la ficha sin reponer stock.
- La propuesta de baja es una lectura. La confirmación revalida el lote bajo bloqueo en orden de código. Una clave de idempotencia permite repetir la solicitud sin duplicar el ajuste. Una prueba fuerza un fallo después de la salida y verifica el rollback.
- El historial de apertura identifica las altas nuevas y detecta movimientos posteriores. El Excel de Productos registra las nuevas altas desde esta revisión. No se deduce la autoría de fichas de archivos antiguos sin metadatos.
- FML Original reutiliza la geometría v1 con encabezado parametrizado. Las pruebas comparan SVG, PDF y ZPL, incluidos desplazamientos y ceros iniciales. Pendiente verificar físicamente la SEWOO LK-B24 y el lector.
- Validación aislada con 174 pruebas satisfactorias (62 base, 45 REST, 9 persistencia, 41 PostgreSQL, 9 Vitest y 8 Chromium). TypeScript, ESLint y build correctos. Vite advierte sobre tamaño de paquetes.

Evidencias con datos sintéticos en [catálogo](screenshots/delete-table.png), [baja](screenshots/delete-single.png), [selección](screenshots/delete-bulk.png), [etiqueta](screenshots/fml-labels.png) y [comparación](screenshots/comparison.png).

## Fase 6.7 · Productos, costos e inventario

El formulario anterior guardaba la variante sin registrar sus unidades. Ahora una transacción guarda la ficha, el costo de referencia y la entrada inicial positiva. Edición calcula la diferencia contra el saldo revisado, exige motivo y rechaza un saldo obsoleto. Un fallo simulado al insertar el movimiento verificó que tampoco persistan la ficha ni el costo.

- Los costos de referencia se guardan en céntimos. Decimal calcula ganancias y márgenes. La vista previa usa enteros de precisión arbitraria y distingue cero de costo desconocido.
- Productos e Inventario comparten el lector y la conciliación de apertura. El reconocimiento dinámico detectó la cabecera sintética en la fila 10. Dos unidades a S/ 433 suman S/ 866 de inversión. A S/ 850 cada una, la venta potencial es S/ 1 700 y la ganancia S/ 834. TOTAL COSTO se usa para advertencias. Se corrigió la prueba antigua que trataba STOCK como copias.
- La vista editable muestra 25 filas por página. La consulta de variantes se agrupa durante la revisión y el servidor vuelve a comprobar el estado al confirmar. Las consultas de inventario filtran antes de paginar. Papelera usa evidencia de baja y mantiene las fichas inactivas como archivadas cuando no hay tal evidencia.
- El recorrido manual con diez unidades a S/ 100 y venta a S/ 250 confirmó S/ 1 000 de inversión, S/ 2 500 de venta potencial, S/ 1 500 de ganancia y 60 % de margen. El PDF de cinco copias deja el saldo en diez. La baja conserva el historial y la restauración deja cero unidades.

Capturas de Chromium con datos de prueba en [alta](screenshots/manual67.png), [Excel](screenshots/import67.png), [resumen](screenshots/summary67.png) e [inventario tras la baja](screenshots/inventory67.png).

Se ejecutaron con éxito 187 pruebas en entornos aislados. La distribución fue de 62 pruebas base, 50 REST con SQLite, 9 de persistencia, 46 con PostgreSQL 18, 10 Vitest y 10 Playwright en Chromium. Pasaron TypeScript, ESLint, build y git diff --check. Vite mantiene la advertencia de paquetes superiores a 500 kB. Se usó un libro sintético con el esquema indicado, sin importar datos comerciales ni enviar trabajos a una impresora.

## Fase 6.8 · Diagnóstico previo

El modelo PostgreSQL conserva restricciones únicas globales sobre código y variante. El Kardex usa el código comercial tanto para su clave foránea como para recuperar el saldo. Reutilizarlo requiere vincular los movimientos, las compras, las ventas y sus devoluciones a una identidad permanente y resolver las importaciones por vigencia.

La herramienta de diagnóstico SQLite abre una copia en modo de solo lectura y distingue archivados de registros marcados en removed_products. Comprueba fichas ausentes, activas con baja y saldos pendientes en una sola instantánea. Para obtener la copia, usa el procedimiento de respaldo SQLite de docs/DATABASE.md. Ejecuta desde la raíz:

```bash
python3 -B -m src.opticsflow.tools.review_retired /ruta/al/respaldo.sqlite
```

## Fase 6.8 · Identidad permanente y reutilización

El código es una asignación comercial de ocho dígitos. El UUID product_id enlaza las operaciones con su titular. La ficha vigente mantiene la unicidad del código y la variante también al archivarla. Eliminar compensa las existencias y retira la ficha en la misma transacción. Antes de reutilizar el código hay que retirar las etiquetas físicas anteriores.

Las tablas de detalle mantienen el código leído y referencian el UUID. Cada saldo, apertura y serie temporal de stock usa ese identificador. La vista por código muestra el titular vigente. La consulta por UUID permite auditar el historial. Los borradores de compra registran la asignación para detectar sustituciones al confirmar. Una devolución posterior a la baja admite el reembolso sin reposición. Las ventas importadas con fechas ambiguas requieren conciliación manual.

Con datos sintéticos se registró una RAYBAN RB6513 con diez unidades y se vendieron tres. Su Kardex queda en 10, 7 y 0. GUESS GU50316 reutiliza 00001271 con otro UUID y cinco unidades. La devolución antigua mantiene el saldo de GUESS. También se ensayaron migraciones desde 0007, concurrencia, fallos de escritura y recuperación de una copia SQLite. Consulta el [modelo](INVENTORY.md) y el [procedimiento de recuperación](DATABASE.md).

Validación final sobre bases aisladas con 193 pruebas aprobadas (62 base, 53 REST SQLite, 9 de persistencia, 49 PostgreSQL, 10 Vitest y 10 Chromium). También pasaron TypeScript, ESLint, build y git diff --check. Vite avisó del tamaño de algunos paquetes. En un ensayo adicional SQLite conservó 1 000 identidades y 5 000 unidades y rechazó la reasignación directa de un movimiento.

## Fase 6.9 · Ventas históricas flexibles

En Ventas → Importar reporte, selecciona la modalidad antes de cargar el archivo. La sucursal general se aplica si la fila está vacía. El sistema calcula en PEN y rechaza otras monedas. La lectura de clientes requiere marcar la casilla antes de seleccionar la hoja. Evita compartir reportes con datos personales.

Para el formato de enero, elige Ventas históricas, La Molina y la hoja Ventas. Si PRECIO_UNITARIO contiene el importe final, selecciona Importe final de venta. Se toma una vez, sin sumar IGV ni volver a restar descuentos. El precio unitario con impuestos se multiplica por la cantidad y se descuenta la rebaja. El precio sin impuestos requiere el impuesto explícito o un total declarado. Una venta operativa conserva sus requisitos de detalle y autorización de salida.

Los datos incompletos se guardan en history_entries con los campos de origen desconocidos a null. La migración 0009 añade también history_products para asociar líneas parciales a product_id sin inventar unidades. Las líneas completas mantienen sale_items. Un código ambiguo requiere conciliación. Sin número de documento se compara el contenido y su número de aparición en el lote. Si dos ventas de archivos distintos son idénticas, asigna una referencia estable en Campos adicionales para diferenciarlas. Para corregir un lote nuevo, revierte la importación completa, recupera las filas originales, completa y valida de nuevo. La reversión conserva el historial y libera los identificadores comerciales. Los lotes anteriores a 0009 necesitan el archivo fuente para reconstruir las filas.

El resumen mensual conserva AAAA-MM. Solo aporta a rangos que incluyen el mes entero. No se reparte entre días o semanas. La comprobación de sede y periodo se repite dentro de la transacción, con BEGIN IMMEDIATE en SQLite y bloqueo por sede y mes en PostgreSQL. El ticket requiere conteo de documentos. Un método de pago no demuestra un cobro. Cuando faltan costos comparables se omite el margen global.

Validación con datos sintéticos porque el libro original no estaba disponible. Una hoja de 48 notas sin códigos sumó S/ 17 740, con ticket de S/ 369,58, sin cambios de Kardex. Se verificaron la segunda carga, la reversión y el resumen equivalente. Pasaron 11 pruebas de persistencia, 6 de métricas y lectura, 10 de Vitest, TypeScript, ESLint y build. En una ejecución anterior a los últimos ajustes pasaron 56 pruebas REST, 52 PostgreSQL y 11 Chromium. La repetición completa quedó pendiente por restricciones de sockets locales. No aplicar la migración comercial sin verificar el esquema final en una copia aislada.

## Edición de ventas

Se reutilizó el formulario y el servicio de anulación. La edición calcula diferencias dentro de una transacción, preserva los costos históricos y almacena revisiones en sale_edits con migración 0010. Una revisión optimista detecta formularios desactualizados. La prueba directa SQLite pasó para cambios de cantidad y precio, costo histórico y rollback. Consultar SALE_EDITS.md para comandos y comprobaciones pendientes.

## Acciones individuales en ventas históricas

Se incorporaron botones permanentes, eliminación lógica persistente y edición histórica individual. La migración 0011 conserva la auditoría y permite excluir filas eliminadas del listado y las exportaciones. La reversión de lote omite ventas eliminadas. Las pruebas directas SQLite verifican cien registros, edición, eliminación, noventa y nueve restantes, persistencia y compensación parcial idempotente. La validación con Docker, PostgreSQL y navegador queda pendiente.

## Reimportación y evolución mensual

Se corrigió la retención de claves comerciales de ventas eliminadas mediante reemplazos auditados y transaccionales. La vista previa distingue nuevos, idénticos, actualizables y eliminados. El archivo no determina la identidad. El Dashboard reutiliza agregados comerciales para mostrar doce meses, filtros y navegación por periodo. Se verificaron 500 reimportaciones y el escenario anual de 370 ventas sin duplicar ingresos.
