# OpticsFlow

**0.7.0 · Unreleased** · [Changelog](CHANGELOG.md) · [Contributing](CONTRIBUTING.md)

OpticsFlow combines a Spanish React workspace, a FastAPI catalog and a transaction-based stock ledger. The original web application remains available separately. Use synthetic data only.

![Dashboard with synthetic products](docs/screenshots/dashboard.png)

## Sales and analytics

[Register a sale or review a historical file](docs/SALES.md). Only operational confirmations post stock movements. Use the [analytics guide](docs/ANALYTICS.md) to interpret incomplete periods, net sales and margins. [Replenishment](docs/REPLENISHMENT.md) requires verified availability and never creates a purchase order. Private invoice and sales layouts remain unverified.

![Sales dashboard using synthetic data](docs/screenshots/day6.png)

## Purchase workflow

Review a synthetic invoice, allocate its quantities across catalog variants, confirm stock movements and prepare labels. The [purchase guide](docs/PURCHASES.md) explains reconciliation and cancellation. Read the [invoice processing notes](docs/INVOICE_PROCESSING.md) for supported layouts and OCR limits. Manual entry and UBL work with the Python dependencies. Local PDF extraction requires Poppler. Scans and photos also require Tesseract with Spanish data. The API container includes both. Use Alembic revision 0006 for PostgreSQL and a dedicated development directory for SQLite. Keep private documents and databases out of Git.

![Confirmed synthetic purchase](docs/screenshots/purchase.png)

## React dashboard

Start the API below with OPTICSFLOW_TOKEN unset. In a second terminal use Node 22.22 and run

```bash
cd frontend
npm ci
npm run dev -- --host 127.0.0.1
```

Open [the dashboard](http://127.0.0.1:5173/dashboard). The development proxy forwards local session and API calls. From the repository root, an alternative deployment is `docker compose -p opticsflow-day6 --profile api up -d --build --wait frontend`. Its runtime still needs verification. See the [frontend guide](docs/FRONTEND.md) and [inventory rules](docs/INVENTORY.md).

REST defaults to SQLite. For an isolated PostgreSQL 16 deployment, follow the [Compose and Alembic runbook](docs/MIGRATIONS.md). See [schema and measured query plans](docs/DATABASE.md). Select exactly one REST store. Switching configuration never copies records. The legacy UI stays on SQLite.


The separate purchase comparison utility remains independent of the new dashboard.

## Local REST API

FastAPI runs alongside the original web interface. Its SQLite catalog is for synthetic development data only. Use Python 3.12 or 3.14. From a fresh checkout on Linux, run

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-dev.txt
.venv/bin/python -m uvicorn src.opticsflow.presentation.api.main:app --host 127.0.0.1 --port 8000 --no-access-log
```

Open [Swagger](http://127.0.0.1:8000/docs) or [ReDoc](http://127.0.0.1:8000/redoc). In local demo mode, copy the token from [the local session](http://127.0.0.1:8000/session) into Swagger's Authorize dialog. A configured OPTICSFLOW_TOKEN disables the session endpoint. See [API examples](docs/API.md) and the [transition plan](docs/decisions/003-fastapi-migration.md).

The versioned API supports paginated product search, partial updates, reversible deactivation, spreadsheet review and atomic confirmation. The existing HTML still uses the original server. Keep the development database separate from the business catalog.

## Business problem and features

Frame codes can lose leading zeros in spreadsheets. Similar models may differ only in color or size. OpticsFlow lets an operator review imported rows before saving them, detects conflicting codes and variants, and skips repeated identical products. A conflict rolls back the entire selected batch.

- Register frames manually or review an XLS/XLSX sheet in an editable table.
- Search the local catalog and preview Code 128 C labels as SVG.
- Download PDF or ZPL for up to 500 labels per batch.
- Separately compare an XLSX purchase lot with a PEN invoice XML and generate a local HTML report.

![Synthetic label for a 63.4 × 15.5 mm layout](docs/etiqueta.svg)

## Current architecture and technology stack

A threaded Python HTTP server serves a single HTML/CSS/JavaScript page and a JSON API. SQLite stores the print catalog. The server reads saved products to generate downloads. The CLI and optional Tkinter window run purchase comparisons independently.

| Repository path | Role |
|---|---|
| `app.py`, `web/index.html` | Web entry point, dependency wiring and browser interface |
| `src/opticsflow/domain/`, `application/` | Product rules, variant identity, use cases and repository protocol |
| `src/opticsflow/infrastructure/`, `presentation/` | SQLite, Excel, label generation and HTTP handlers under `src/opticsflow/` |
| `catalogo.py`, `etiquetas.py` | Compatibility exports for existing Python callers |
| `main.py`, `src/fml_optics/` | Purchase comparison |
| `tests/`, `tests_rest/`, `ejemplos/` | unittest suite and demo files |
| `vendor/`, `wheels/` | Bundled Python libraries and offline purchase packages |
| `Dockerfile`, `compose.yaml` | Web container and local volume |

## Original web interface

From the repository root, use Python 3.12 or 3.14 with SQLite support. The web application loads bundled libraries directly. For a disposable demo on Linux, run

```bash
FML_DATA="$(mktemp -d)" python3 app.py
```

Open [localhost:8765](http://127.0.0.1:8765/). Stop with Ctrl+C. Without `FML_DATA`, the default database is `datos/fml.sqlite`. Temporary demo directories are left for the operating system to manage.

For a separate virtual environment with installed dependencies, use `python3 -m pip install -r requirements.txt` inside that environment. See the [development guide](docs/DEVELOPMENT.md) for the offline launcher and [purchase instructions](COMPRAS.md).

## Docker setup

To build only the independent API service, leave port 8000 free and run `docker compose -p opticsflow-api-demo --profile api up --build --wait api`. The api_dev volume is separate from the legacy fml volume. Stop that demo with `docker compose -p opticsflow-api-demo --profile api down`.

### Original web container

With Docker Compose and **port 8766 free**, run the following from the repository root. If a service already uses that port, use the Python demo above.

```bash
docker compose -p opticsflow-demo up --build --wait
```

Open [localhost:8766](http://127.0.0.1:8766/). Stop this demo with `docker compose -p opticsflow-demo down`. The named volume persists across restarts. Use a fresh project name for an empty catalog. The container serves the web application only. It uses Python 3.12, runs as UID/GID 10001 and checks the registration form over HTTP. Back up existing catalogs before upgrading. Opening a legacy database migrates its variant keys automatically. See [ADR 001](docs/decisions/001-variant-identity.md).

For an isolated build, health check and SQLite persistence test, run `bash scripts/check-docker.sh`. It requires Docker Compose v2, Python 3 and curl. The script requests a dynamic loopback port and removes its disposable project and volume on exit.

## Running tests

```bash
python3 -BS -W error::ResourceWarning -m unittest discover -s tests -v
.venv/bin/python -B -W error::ResourceWarning -m unittest discover -s tests_rest -v
```

Tests use temporary storage and an ephemeral loopback port. The [CI workflow](.github/workflows/ci.yml) is configured to check Python syntax and run the full suite on 3.12 and 3.14. A separate job builds the image and verifies HTTP availability and persistence across container recreation.

## Demo data

1. In **Importar Excel y revisar filas**, choose [Monturas.xlsx](ejemplos/Monturas.xlsx) and click **Leer hoja**.
2. Select both rows and save. An empty catalog gains two variants. Repeating the import adds zero.
3. Select both products with their suggested quantities. Expect three PDF pages. Compare the first with the [one-label PDF](ejemplos/Prueba.pdf) and see the [ZPL sample](ejemplos/Prueba.zpl).

The purchase tests use [a synthetic lot](ejemplos/CompraDirecta_demo.xlsx) and [a sample XML invoice](ejemplos/Factura_demo.xml).

## Current limitations and privacy

Use trusted files on a trusted local machine. There are no individual accounts. Keep the server off the public internet. The catalog does not track inventory or sales. Downloads do not send print jobs. Verify physical dimensions and scanner readability on the target printer. Purchase matching is preliminary and requires manual review.

Keep real invoices, spreadsheets, backups and label exports outside the repository. Reports are saved next to their source spreadsheets. Never replace the explicitly allowed demo files with business data. Review file contents and metadata before staging changes.

## Roadmap

Future work includes physical label calibration and migration of the original browser client. See the [architecture notes](docs/ARCHITECTURE.md), [learning log](docs/LEARNING_LOG.md) and [operator guide](docs/USO.md).

## Opening stock and daily operations

The FML profile supports La Molina. Use [inventory reconciliation](docs/INVENTORY.md) to preview a workbook, compare codes and post an opening once. Count differences are audited. Archiving requires zero stock and permanent deletion requires an unreferenced product. Sales reversals require a reason. A replenishment selection opens an editable purchase draft.

For ongoing use, prefer the PostgreSQL overlay with Alembic 0006 and a dedicated persistent volume. Check Settings → System before loading anything. See [transfer](docs/DATABASE.md) and [backup and restore](docs/BACKUP_RESTORE.md). Keep the service on localhost. The shared session is unsuitable for public access.

[Catalog screenshot](docs/screenshots/catalog.png) · [Opening review](docs/screenshots/opening.png) · [Dashboard](docs/screenshots/executive.png)
