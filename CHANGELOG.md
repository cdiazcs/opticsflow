# Changelog

## 0.7.0 (Unreleased)

- Record sales, returns and compensating cancellations through a transactional stock ledger.
- Preview and reconcile historical XLS, XLSX and CSV data separately from operational sales.
- Add period comparisons, ABC rankings, inventory aging, replenishment review and spreadsheet exports.
- Require Alembic 0004 for PostgreSQL. SQLite initializes sales revision 1 independently of inventory revision 2.

## 0.6.0 (Unreleased)

- Add supplier management, manual purchases, local UBL, digital PDF and Spanish OCR review, editable allocations and purchase metrics.
- Confirm and reverse inventory movements transactionally. Reuse the existing label renderer with editable quantities.
- Upgrade PostgreSQL to Alembic 0003 and SQLite inventory to revision 2. Keep the original SQLite catalog separate.
- Add cross-engine transaction tests and two browser flows using synthetic fixtures. Commercial layouts and Docker runtime still require verification.

## 0.5.0 (Unreleased)

- Add a React and TypeScript dashboard, paginated catalog, editable spreadsheet review and SVG, PDF and ZPL workflows.
- Add a transactional stock ledger, idempotent adjustments and returns, aggregate queries and shared SQLite/PostgreSQL tests.
- Apply Alembic revision 0002 before starting the PostgreSQL API. SQLite development databases initialize inventory revision 1 separately.
- Add a frontend Compose service and Chromium checks. Container runtime and hosted CI validation remain pending.

## 0.4.0.dev0 (Unreleased)

- Add optional PostgreSQL 16 persistence for REST with SQLAlchemy 2, Psycopg 3 and Alembic. SQLite remains the default.
- Batch duplicate checks and label reads. Verify schema readiness and translate concurrent uniqueness conflicts.
- Add synthetic migration and query tools, shared contract tests and PostgreSQL CI. Compose runtime validation is pending.

## 0.3.0 (Unreleased)

- Add a local FastAPI adapter with Pydantic v2 schemas, OpenAPI, health checks and request IDs.
- Support filtered product search, partial updates, deactivation and restoration in a separate SQLite v2 development catalog.
- Preserve spreadsheet source coordinates, check duplicates and revalidate each batch before committing.
- Serve the existing SVG, PDF and ZPL renderer through REST. Keep legacy HTTP routes, the SQLite v1 catalog and the 8766 container separate.
- Add HTTPX integration tests and an optional Compose API profile. See [the transition decision](docs/decisions/003-fastapi-migration.md) before any rollout.

## 0.2.2 (Sprint baseline)

- Separate product rules, use cases, SQLite storage, spreadsheet reading and label rendering while keeping the original web entry point.
- Fix collisions between variant fields containing separators. Legacy catalogs migrate transactionally on first open. Back up the database before upgrading and avoid concurrent writers from older versions. See [ADR 001](docs/decisions/001-variant-identity.md).
- Validate imported rows with the same rules used for manual entry. Report label compatibility by field and format.
- Add regression coverage for transactions, concurrent writes, imports, HTTP and label geometry.
- Add a container health check, an isolated persistence test and a CI matrix for Python 3.12 and 3.14.

## 0.2.1

- Local SQLite print catalog, spreadsheet import and SVG, PDF and ZPL output.
- Bundled libraries and synthetic demonstration files.

### Edición de ventas operativas

- Formulario precargado desde el historial, ajustes por diferencia y auditoría de modificaciones.
- Migración 0010 para sale_edits.
- Verificación de PostgreSQL, navegador y servidor pendiente en un entorno con sockets habilitados.

### Eliminación individual de ventas

- Acciones visibles para todos los orígenes y filtro Eliminadas.
- Eliminación lógica individual con migración 0011 y compensación según movimientos pendientes.
- Edición de documentos históricos individuales sin efectos de inventario.

### Reimportación histórica y ventas mensuales

- Resolución de coincidencias por grupo documental y versiones históricas auditadas.
- Gráfico anual de doce meses con filtros, indicadores y acceso al historial.
- Escenarios SQLite de 500 reimportaciones y acumulado anual comprobados.
