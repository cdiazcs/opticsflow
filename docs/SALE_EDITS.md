# Edición de ventas

El historial enlaza el formulario existente y la anulación existente. Las ventas operativas en borrador o confirmadas admiten edición. Las anuladas y las que tienen devoluciones se rechazan. Las históricas se corrigen mediante el flujo de reversión de lote.

La transacción bloquea la venta y obtiene los productos en orden de código. Compara la versión leída por el usuario con la actual. Para cada producto calcula cantidad nueva menos cantidad anterior. Una diferencia positiva genera salida y una negativa genera devolución. El cambio de precio no afecta existencias. Los costos anteriores permanecen asociados a sus líneas. El UUID original permanece y las revisiones se guardan en sale_edits. La autenticación actual usa token compartido y no identifica personas, por eso actor queda NULL.

## Validación local

Desde la raíz y con las dependencias del proyecto disponibles.

```bash
python3 -BS -W error::ResourceWarning -m unittest discover -s tests -v
.venv/bin/python -W error::ResourceWarning -m unittest discover -s tests_persistence -v
.venv/bin/python -W error::ResourceWarning -m unittest discover -s tests_rest -v
.venv/bin/python -W error::ResourceWarning -m unittest discover -s tests_postgres -v
cd frontend
npm run typecheck
npm run lint
npm test
npm run build
npx playwright test
```

PostgreSQL requiere OPTICSFLOW_TEST_URL apuntando a una base aislada cuyo nombre termine en _test. No usar la base comercial para las pruebas.

## Actualización

Respaldar la base según DATABASE.md. SQLite añade la tabla de auditoría al inicializar. PostgreSQL requiere Alembic 0010 sobre 0009 mediante el procedimiento existente. No se han ejecutado migraciones comerciales.

```bash
docker compose --profile api build api frontend
docker compose --profile api up -d api frontend
```

Los volúmenes declarados en Compose se conservan. Para PostgreSQL, aplicar primero la migración con la configuración de conexión del despliegue.

```bash
.venv/bin/alembic upgrade head
```

## Recorrido manual

1. Crear producto con diez unidades y confirmar venta de tres.
2. Abrir el lápiz del historial, reducir a dos y guardar con motivo. Deben quedar ocho.
3. Aumentar a cinco. Deben quedar cinco.
4. Cambiar solo precio y método de pago. El Kardex no debe aumentar.
5. Consultar las revisiones desde el detalle.
6. Abrir dos formularios y guardar ambos. El segundo debe pedir actualizar.
7. Intentar vender más existencias. Verificar rollback.
8. Anular mediante la papelera y comprobar compensación, reportes y exportación.

## Límites de verificación

La prueba directa de SQLite verifica diferencias, costo histórico, revisión obsoleta y rollback. La ejecución del servidor y navegador está pendiente por restricciones de sockets. PostgreSQL y Docker no se han ejecutado para esta fase. La anulación mantiene su contrato previo e idempotencia. Las ventas históricas mantienen la corrección por lote. La auditoría nueva cubre modificaciones, mientras las anulaciones conservan sus registros de devolución y motivo existentes.

## Eliminación individual y ventas históricas

La migración 0011 crea sale_removals. La eliminación conserva la venta, su lote y una instantánea de auditoría. El listado y las exportaciones normales excluyen esos registros. El filtro Eliminadas permite consultarlos. La confirmación solicita motivo opcional. Una segunda solicitud no vuelve a compensar existencias.

El ajuste se calcula a partir de las salidas originales, los movimientos de edición y las devoluciones registradas. Las devoluciones sin reposición se consideran resueltas. Los históricos sin movimientos no alteran inventario. Si el producto original ya fue retirado y queda una devolución física pendiente, la operación requiere conciliación y no repone unidades en una nueva identidad.

La edición histórica individual admite documentos sin líneas e importe final. Las asociaciones de códigos se resuelven según su vigencia histórica. Los resúmenes mensuales requieren todavía el flujo de corrección por lote.

Pruebas directas nuevas verifican un lote de cien registros, eliminación de uno, persistencia al reconectar, edición histórica, reversión posterior de los otros 99, devolución parcial y repetición idempotente. No se ha comprobado un reinicio Docker real ni la concurrencia PostgreSQL en esta ampliación. El reinicio de SQLite de prueba no sustituye la prueba Docker.

Para actualizar el despliegue SQLite desde la raíz del proyecto, conserva los volúmenes y ejecuta:

```bash
docker compose --profile api up -d --build api frontend
docker compose --profile api logs --tail=100 api frontend
```

En PostgreSQL aplica primero 0011 con el procedimiento y conexión del despliegue descritos en DATABASE.md. No ejecutes down -v.

Para comprobar manualmente, importa un lote sintético, elimina una fila, verifica el conteo y el filtro Eliminadas. Comprueba que el Kardex no cambió. Repite con una venta operativa con devolución parcial y revisa que solo regresan las unidades pendientes.

## Reimportación de versiones históricas y gráfico anual

La eliminación 0011 conservaba doc_key y external_ref sujetos a UNIQUE. find_sale encontraba la venta retirada y comparaba su fingerprint con los nuevos datos. El nombre de archivo no participa en esa identidad.

La vista previa permite omitir, actualizar históricos activos o reimportar eliminados y anulados. Una decisión general aplica a todas las coincidencias equivalentes y cada grupo documental puede tener una decisión propia. Las diferencias muestran valores anteriores y nuevos. Los idénticos se omiten. Las ventas operativas y los registros con movimientos no se reemplazan mediante este flujo.

Al confirmar, se conserva la versión anterior, se registra el identificador sucesor en sale_edits y se libera la clave documental antigua dentro de la misma transacción. La nueva versión recibe un UUID y un lote nuevos. Las restricciones únicas permanecen vigentes. La reversión del nuevo lote anula la versión nueva, sin reactivar la anterior. No se necesita una migración posterior a 0011 para estos cambios.

El Dashboard consulta agregados diarios SQL, que se agrupan en doce meses en el backend. El navegador recibe solo esos doce resultados. El cálculo utiliza la fecha de venta, importes en céntimos y conteos documentales. Los meses sin datos conservan valores nulos. El gráfico usa Recharts, permite elegir año, sucursal, origen e indicador, y enlaza al listado filtrado por mes.

Pruebas SQLite verificaron la reimportación de 500 ventas eliminadas, 500 auditorías conservadas, ausencia de movimientos, duplicados idénticos y reversión. El escenario anual obtuvo S/ 111 000, 370 documentos, ticket de S/ 300 y febrero como mejor mes. También se comprobó actualización individual por importación sin incrementar el conteo.

Para actualizar SQLite conservando volúmenes:

```bash
docker compose --profile api up -d --build api frontend
docker compose --profile api logs --tail=100 api frontend
```

PostgreSQL necesita tener aplicadas las migraciones anteriores hasta 0011. La ejecución PostgreSQL y las pruebas de navegador de esta ampliación permanecen pendientes.
