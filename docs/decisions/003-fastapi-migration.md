# ADR 003 · Transición a FastAPI

Decisión del día 2. Mantener dos entradas temporales para el mismo monolito modular.

## Contexto y alternativas

El HTML existente consume rutas históricas y cuerpos JSON específicos. Reemplazar el servidor y su contrato de una sola vez arriesgaría la operación local. Compartir el archivo SQLite entre versiones también rompería la garantía de que una ficha inactiva no se imprime. El servidor anterior rechaza versiones posteriores a la 1.

## Decisión

El servicio de 8766 mantiene interfaz, token, volumen fml, migración v1 y contratos. El perfil api de Compose usa 8000 y api_dev exclusivamente para datos sintéticos. El nuevo adaptador usa la misma identidad, validación Decimal, lectores y generadores originales. Pydantic define la forma del intercambio. FastAPI inyecta un repositorio por petición. Se configura mediante variables de entorno sin otra dependencia de configuración.

La migración REST v2 añade active con valor inicial 1 y restricción 0/1. BEGIN IMMEDIATE protege el cambio y user_version se actualiza en la misma transacción. Los índices de código y variante siguen activos durante la baja. La restauración modifica la misma fila. La aplicación anterior mantiene su límite v1. No existen escrituras dobles ni sincronización.

## Consecuencias y transición

Solo el sistema anterior puede contener datos comerciales en esta etapa. Antes de sustituirlo, comprobar contratos y controles de acceso, identificar todos los consumidores y ensayar con una copia autorizada y aislada. Para el corte se requiere una ventana sin escritores, respaldo verificado y restaurable del catálogo v1, migración de una copia, comparación por código, cantidad, identidad y etiquetas y aprobación del responsable. Activar un único escritor y conservar el original sin cambios. No llevar datos de desarrollo al catálogo de producción.

Para revertir antes de aceptar escrituras v2, retirar la nueva entrada y reabrir v1 desde el respaldo. Tras aceptar escrituras, detenerlas y reconciliarlas antes de volver. No reducir user_version a mano. La separación de archivos evita abrir el catálogo comercial desde pruebas. El coste temporal es mantener ambos contratos y dos juegos de pruebas.
