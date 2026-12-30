# ADR 004 · Persistencia intercambiable para REST

Decisión del día 3, previa a la implementación. El servidor histórico conserva SQLite v1. La API usa SQLite v2 por defecto o un único catálogo PostgreSQL según configuración. Nunca se escribe en dos motores ni se conmuta automáticamente ante errores.

## Alternativas y decisión

Reemplazar SQLite dejaría sin opción offline a la aplicación. Reescribir también su adaptador con ORM obligaría a revalidar las migraciones existentes. Conservamos ese adaptador y añadimos SQLAlchemy 2 síncrono con Psycopg 3 detrás de ManagedRepository. FastAPI ya ejecuta las rutas síncronas en trabajadores. No necesitamos otra jerarquía de casos de uso ni una segunda unidad de trabajo. El contexto transaction delimita la operación y la sesión conserva los cambios hasta el commit.

El identificador interno generado es independiente del código comercial manual. Los campos opcionales usan cadena vacía. Se conserva la identidad de la ADR 001. Se aplican restricciones únicas incluso a productos inactivos. Una fila ORM nunca se devuelve al dominio. Alembic controla el esquema, separado del arranque.

## Concurrencia y consecuencias

READ COMMITTED y restricciones únicas resuelven altas simultáneas. PATCH mezcla campos leídos con cambios parciales y una escritura completa podría perder cambios de otro usuario. Bloqueamos solo la fila leída para modificarla hasta el fin de la transacción. Las consultas de detalle no la bloquean. Los lotes consultan coincidencias por grupos y se revierten completos ante conflictos. La revisión del archivo es provisional.

Los costes incluyen administrar PostgreSQL, un pool por proceso, migraciones y pruebas reales por adaptador. El corte requiere respaldo, ensayo, pausa de escritores y conciliación de datos. No se migrarán datos al iniciar la API.

## Implementación

SQLite conserva la clave JSON. PostgreSQL genera un arreglo de cuatro textos a partir de los campos normalizados por el dominio y elimina los espacios restantes para comparar. Así se mantienen los límites incluso si un campo contiene una barra vertical. La columna calculada evita sincronizar una segunda clave en cada PATCH. El adaptador convierte entre ambas representaciones. Las escrituras externas deben respetar la normalización de la aplicación.
