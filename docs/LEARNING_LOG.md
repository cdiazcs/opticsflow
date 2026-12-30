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
