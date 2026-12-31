# Arquitectura de OpticsFlow

## De los módulos originales al monolito modular

Antes de la fase 1.4, app.py mezclaba HTTP y SQL. catalogo.py agrupaba Excel, validación, identidad, transacciones y migraciones. etiquetas.py importaba el catálogo completo para comprobar ocho dígitos. Una dependencia inversa desde catálogo hacia los avisos de impresión podía cerrar un ciclo.

La aplicación web sigue ejecutándose en un proceso. app.py conecta las dependencias y conserva el punto de entrada. catalogo.py y etiquetas.py adaptan las importaciones históricas. Los módulos internos nunca importan estas fachadas. Python resuelve src.opticsflow desde la raíz del proyecto mediante paquetes de espacio de nombres.

```mermaid
flowchart TD
  Boot["app.py · composición"] --> HTTP["presentation/http/handlers.py"]
  Boot --> DB["infrastructure/database"]
  Boot --> Excel["infrastructure/excel"]
  Boot --> Print["infrastructure/printing"]
  HTTP --> Cases["application · registro, consulta, preselección y lotes"]
  Cases --> Port["application/ports.py · ProductRepository"]
  Cases --> Domain["domain · producto, identidad y errores"]
  DB -. implementa .-> Port
  DB --> Domain
  DB --> SQLite[("SQLite")]
  Excel --> Domain
  Print --> Domain
  CLI["main.py · CLI o Tkinter"] --> Compras["src/fml_optics/compras.py"]
  Compras --> Report["Informe HTML local"]
```

Las flechas muestran dependencias de código y composición. Durante una petición, el caso de uso recibe un repositorio concreto. El protocolo solo describe las operaciones requeridas. La implementación SQLite y el doble en memoria se pueden sustituir sin cambiar el registro.

## Recorrido de una petición

1. El manejador HTTP comprueba Host, token y JSON. Las dependencias inyectadas incluyen una fábrica de repositorios, el lector y las funciones de impresión.
2. Para guardar, la fábrica abre una conexión por petición y comprueba la migración. registrar entra en una sola transacción por lote. El repositorio ejecuta SQL y devuelve diccionarios. La aplicación decide si insertar, omitir o informar de conflicto.
3. SQLite confirma al salir correctamente y revierte ante excepciones. La fábrica cierra la conexión y traduce errores SQLite a RepositoryError conservando su causa. HTTP mantiene 400 para entradas y conflictos, y 503 para persistencia.
4. Para exportar, preparar recupera la selección y comprueba cantidades. El generador recibe filas y copias sin necesitar una conexión abierta.

El dominio valida precios con Decimal y conserva el formato de dos decimales del contrato. Se mantienen juntas en products.py la normalización y validación de la ficha. La [ADR 002](decisions/002-modular-architecture.md) documenta las alternativas y los costes.

## Catálogo e impresión

El navegador obtiene un token al cargar la página y lo devuelve en X-FML. Es compartido por proceso y no identifica usuarios. La web envía el libro dos veces a /excel para consultar hojas y leer una selección. El operador revisa los datos antes de llamar a /guardar.

El formulario manual usa la misma operación. Cada lote de hasta 5000 filas comienza con BEGIN IMMEDIATE. Se comprueban código y variante. Un registro idéntico salvo copias se omite. Un conflicto revierte el lote. La clave representa una tupla normalizada de marca, modelo, color y talla mediante un arreglo JSON con índice único. Consulta la [decisión de identidad](decisions/001-variant-identity.md). La preselección en /validar aplica las mismas reglas de producto sin escribir en SQLite.

La vista previa usa /vista. Las descargas /pdf y /zpl consultan los productos guardados. Comparten coordenadas y barras con la vista previa. Algunos textos válidos para el catálogo pueden exceder el espacio de impresión. Las copias no modifican existencias.

## Compras

El comparador busca coincidencias exactas de modelo, marca ambigüedades y permite comparar costos netos. Guarda el informe junto al XLSX. No escribe en el catálogo. La simulación de la ventana usa el lote seleccionado, mientras que el demo de terminal usa ambos documentos sintéticos.

## Día 2 · Segundo adaptador HTTP

```mermaid
sequenceDiagram
  participant C as Cliente
  participant F as FastAPI
  participant A as Aplicación
  participant D as Dominio
  participant R as ApiCatalog
  participant S as SQLite v2
  C->>F: POST /api/v1/products con X-FML
  F->>F: Host, tamaño, token y ProductCreate
  F->>A: guardar_ficha(repo, datos)
  A->>R: transaction()
  R->>S: BEGIN IMMEDIATE
  A->>D: validar e identificar
  A->>R: matches e insert
  R->>S: SELECT e INSERT
  S-->>R: Fila
  R->>S: COMMIT o ROLLBACK
  A-->>F: Ficha o excepción
  F-->>C: ProductResponse 201 o ErrorResponse
```

La aplicación anterior interpreta JSON en BaseHTTPRequestHandler y responde a las rutas que usa el HTML. FastAPI agrega contratos versionados, OpenAPI y manejadores centrales. En presentation/api, main.py configura el ciclo de vida y las métricas. dependencies.py comprueba X-FML e inyecta el repositorio. Los controladores traducen los esquemas HTTP a datos ordinarios. Los errores se traducen sin exponer mensajes internos del motor de persistencia.

ManagedRepository amplía ProductRepository para el catálogo REST. ApiCatalog implementa búsqueda paginada, actualizaciones, instantáneas de lectura y bajas. Una conexión por petición se cierra al finalizar. El dominio sigue libre de HTTP y SQLite. La comparación de importaciones usa diccionarios por código y variante. Para B filas de tamaño acotado, el coste esperado de comparación en memoria es O(B) y el acceso a índices persistidos cuesta hasta O(B log N). La búsqueda por subcadena puede recorrer N fichas.

Consulta la [ADR 003](decisions/003-fastapi-migration.md) y la [guía REST](API.md).

## Día 3 · Persistencia REST

La fábrica de FastAPI elige una implementación de ManagedRepository al arrancar. El dominio conserva Decimal y desconoce SQLAlchemy. La web histórica sigue usando su propio catálogo SQLite v1. Las pruebas comparten casos REST entre los dos adaptadores de desarrollo.

```mermaid
flowchart LR
  API[FastAPI] --> UC[Casos de uso]
  UC --> D[Dominio]
  UC --> P[ManagedRepository]
  S[SQLite v2] -. implementa .-> P
  R[SQLAlchemy] -. implementa .-> P
  R --> PG[(PostgreSQL 16)]
  A[Alembic] --> PG
```

```mermaid
sequenceDiagram
  participant U as Importación
  participant R as Repositorio
  participant B as PostgreSQL
  U->>U: Validar filas y detectar duplicados
  U->>R: Abrir transacción
  R->>B: BEGIN y consultar coincidencias por grupos
  R->>B: Insertar lote validado
  alt Lote íntegro
    R->>B: COMMIT
  else Error o conflicto concurrente
    R->>B: ROLLBACK
    R-->>U: Error de dominio o persistencia
  end
```

Una sesión por petición permite devolver la conexión al pool al salir del contexto. Cada proceso admite cinco conexiones estables y cinco adicionales. La espera del pool se limita a cinco segundos. El cierre de la aplicación libera el motor. Véase [ADR 004](decisions/004-postgresql-persistence.md).

## Día 4 · Cliente web e inventario

```mermaid
flowchart LR
  R[React Router] --> F[Módulos de interfaz]
  F --> Q[TanStack Query]
  Q --> C[Cliente HTTP]
  C --> P[Proxy Vite o Nginx]
  P --> A[FastAPI]
  A --> U[Casos de uso]
  U --> D[Reglas de saldo]
  U --> M[ManagedRepository]
  M --> S[SQLite o PostgreSQL]
  A --> E[Motor de etiquetas existente]
```

Las pantallas de productos y etiquetas comparten la tabla seleccionable. La API calcula indicadores dentro de una instantánea consistente y limita las distribuciones y las listas recientes. El registro de existencias usa una transacción distinta de la edición de fichas. El renderer permanece aislado de las escrituras del kardex. [ADR 005](decisions/005-frontend-architecture.md).

## Día 5 · Compras

```mermaid
flowchart LR
  F[React] --> R[FastAPI]
  R --> S[InvoiceParser]
  S --> X[XML UBL]
  S --> P[Poppler]
  S --> O[Pillow y Tesseract]
  R --> M[Conciliación]
  R --> C[Servicio de compras]
  C --> D[Validación Decimal]
  C --> A[ManagedRepository]
  A --> B[(SQLite o PostgreSQL)]
  C --> K[Kardex]
  F --> L[Etiquetas existentes]
```

La lectura de un documento ocurre fuera de la transacción de inventario. El servicio de compras emplea el puerto PurchaseRepository y las operaciones de catálogo e inventario de la misma conexión. Los adaptadores comparten SQL parametrizado y conservan su estrategia de bloqueo. La clave comercial protege contra documentos repetidos, la versión protege la revisión y el movimiento identifica el efecto sobre una variante. Véanse [ADR 006](decisions/006-invoice-processing.md) y [modelo de compras](PURCHASES.md).

## Ventas y analítica · 0.7.0

React consume los routers sales y analytics. El dominio valida identidad, importes y devoluciones. La aplicación coordina el puerto SalesRepository y el kardex en una transacción. SalesStore comparte SQL entre ambos motores. Los lectores son estrategias por extensión. La analítica consume agregados sin depender de React ni del lector de archivos.

```mermaid
erDiagram
    sales_imports o|--o{ sales : agrupa
    sales ||--o{ sale_items : detalla
    productos ||--o{ sale_items : identifica
    sales ||--o{ sale_returns : revierte
    sale_returns ||--|{ sale_return_items : contiene
    movimientos o|--o| sale_items : salida
    movimientos o|--o| sale_return_items : reingreso
```

Los documentos agregados carecen de líneas. Las relaciones con movimientos son opcionales porque el historial no afecta stock y una devolución dañada no reingresa. [ADR 007](decisions/007-sales-analytics.md).

## Operación integrada · revisión 0005

```mermaid
flowchart TD
 UI[React y TanStack Query] --> API[FastAPI y Pydantic]
 API --> App[Casos de uso]
 App --> Domain[Identidad, dinero y saldos]
 App --> Port[ManagedRepository]
 SQLite[SQLite local] -. implementa .-> Port
 PG[SQLAlchemy y PostgreSQL] -. implementa .-> Port
 App --> BI[Analítica y reposición]
 XLS[Lectores XLS y XLSX] --> API
 API --> Print[Etiquetas sin escritura]
```

La identidad de la variante sigue siendo comercial. Se conservan los contratos de impresión y la baja lógica por DELETE. La baja definitiva pasa por una acción individual explícita. Las transacciones de estado toman bloqueos por código ordenado y vuelven a comprobar saldos y referencias en el servidor. Los documentos de compra en revisión pueden contener referencias todavía no normalizadas. Por eso también se revisan los documentos almacenados antes de eliminar.

La apertura registra procedencia, cantidad y corte por código en tablas propias. La separación de conteos y movimientos permite auditar un recuento sin cambio. Los detalles nuevos de ventas se conservan en tablas dependientes para poder leer ventas anteriores con método desconocido. El saldo siempre se reconstruye a partir del kardex. La selección de reposición se transfiere al formulario de compra sin emitir movimientos. Las decisiones de compra requieren intervención humana.

La conciliación de dos hojas usa un mapa por código y ocupa O(n + m) tiempo esperado y memoria en el navegador. La validación ordena n filas en O(n log n) y realiza búsquedas indexadas por ficha. El costo de los viajes al servidor SQL crece linealmente. No se ha medido con archivos comerciales. Consultar [inventario](INVENTORY.md), [ventas](SALES.md), [datos](DATABASE.md) y [reposición](REPLENISHMENT.md).
