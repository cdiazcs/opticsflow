# Changelog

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
