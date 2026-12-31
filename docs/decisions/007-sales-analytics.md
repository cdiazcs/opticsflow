# ADR 007 · Ventas y analítica en el monolito

Estado aceptado para desarrollo en 0.7.0.

## Contexto

Un documento puede aparecer primero en caja y luego en varios reportes. Si cada archivo genera salidas, se descuenta dos veces. Las fuentes agregadas tampoco prueban qué variante salió ni cuándo.

## Decisión

Compartir identidad documental entre orígenes y exigir confirmación operativa explícita. Registrar reversiones como eventos compensatorios. Conservar los hechos sin fecha por lote aislado. Guardar dinero en céntimos y atributos de variante al registrar la operación. Aplicar unicidad en la base y recalcular dentro de la transacción. Consultar agregados SQL bajo una instantánea y aplicar reglas puras en Python.

## Alternativas y consecuencias

Un hash del archivo falla ante una simple reordenación. Un almacén analítico independiente exigiría sincronización y control de retrasos. La base transaccional permite verificar cada resultado y evita esa infraestructura, a costa de competir con escrituras en informes grandes. Las devoluciones pueden cambiar retrospectivamente los indicadores. No reconstruimos inventario antiguo desde reportes.

Para L líneas, agrupar requiere O(L) memoria y ordenar las claves cuesta hasta O(L log L), además de consultas y bloqueos. Véanse [agregaciones](../ANALYTICS.md) y [reglas de reposición](../REPLENISHMENT.md).

## Migración

PostgreSQL incorpora 0004 tras 0003 con las tablas de ventas y SALE permitido. SQLite registra sales_schema 1 y adapta la restricción del kardex conservando identificadores. Ensayar sobre copias desechables. El downgrade descarta datos del módulo y falla si existen movimientos SALE. Para recuperación conservar y probar un respaldo completo.
