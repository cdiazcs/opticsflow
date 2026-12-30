# OpticsFlow

OpticsFlow is a local Python application for preparing optical frame labels. It also includes a separate purchase comparison tool. The interface and operating guides are in Spanish.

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
| `tests/`, `ejemplos/` | unittest suite and demo files |
| `vendor/`, `wheels/` | Bundled Python libraries and offline purchase packages |
| `Dockerfile`, `compose.yaml` | Web container and local volume |

## Installation

From the repository root, use Python 3.12 with SQLite support. The web application loads bundled libraries directly. For a disposable demo on Linux, run

```bash
FML_DATA="$(mktemp -d)" python3 app.py
```

Open [localhost:8765](http://127.0.0.1:8765/). Stop with Ctrl+C. Without `FML_DATA`, the default database is `datos/fml.sqlite`. Temporary demo directories are left for the operating system to manage.

For a separate virtual environment with installed dependencies, use `python3 -m pip install -r requirements.txt` inside that environment. See the [development guide](docs/DEVELOPMENT.md) for the offline launcher and [purchase instructions](COMPRAS.md).

## Docker setup

With Docker Compose and **port 8766 free**, run the following from the repository root. If a service already uses that port, use the Python demo above.

```bash
docker compose -p opticsflow-demo up --build -d
```

Open [localhost:8766](http://127.0.0.1:8766/). Stop this demo with `docker compose -p opticsflow-demo down`. The named volume persists across restarts. Use a fresh project name for an empty catalog. The container serves the web application only.

## Running tests

```bash
python3 -m unittest discover -s tests -v
```

Tests use temporary storage and an ephemeral loopback port. The [CI workflow](.github/workflows/ci.yml) runs tests, checks Compose, builds the web image and requests the home page.

## Demo data

1. In **Importar Excel y revisar filas**, choose [Monturas.xlsx](ejemplos/Monturas.xlsx) and click **Leer hoja**.
2. Select both rows and save. An empty catalog gains two variants. Repeating the import adds zero.
3. Select both products with their suggested quantities. Expect three PDF pages. Compare the first with the [one-label PDF](ejemplos/Prueba.pdf) and see the [ZPL sample](ejemplos/Prueba.zpl).

The purchase tests use [a synthetic lot](ejemplos/CompraDirecta_demo.xlsx) and [a sample XML invoice](ejemplos/Factura_demo.xml).

## Current limitations and privacy

Use trusted files on a trusted local machine. There are no individual accounts. Keep the server off the public internet. The catalog does not track inventory or sales. Downloads do not send print jobs. Verify physical dimensions and scanner readability on the target printer. Purchase matching is preliminary and requires manual review.

Keep real invoices, spreadsheets, backups and label exports outside the repository. Reports are saved next to their source spreadsheets. Never replace the explicitly allowed demo files with business data. Review file contents and metadata before staging changes.

## Roadmap

Planned work includes label regression tests, clearer module boundaries and paginated catalog searches. See the [architecture notes](docs/ARCHITECTURE.md), [learning log](docs/LEARNING_LOG.md) and [operator guide](docs/USO.md).
