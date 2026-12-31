# OpticsFlow · Interfaz de desarrollo

React 19, TypeScript estricto, Vite 7, Tailwind CSS 4, React Router, Lucide, Recharts, TanStack Query, React Hook Form y Zod. Se verificó Node 22.22.1 con npm 9.2.0. La configuración local .npmrc mantiene el modo de resolución usado al generar el lockfile por un fallo interno de npm 9. No se requieren paquetes globales.

## Inicio en Ubuntu

Desde la raíz, con un entorno Python local, usa una carpeta de desarrollo exclusiva. Esta ruta conserva el catálogo entre arranques.

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-dev.txt
OPTICSFLOW_TOKEN='' OPTICSFLOW_DB_BACKEND=sqlite OPTICSFLOW_DATA=data/day4-demo \
.venv/bin/python -m uvicorn src.opticsflow.presentation.api.main:app --host 127.0.0.1 --port 8000 --no-access-log
```

Desde otra terminal en la raíz

```bash
cd frontend
npm ci
npm run dev -- --host 127.0.0.1
```

Abre http://127.0.0.1:5173/dashboard. Usa ejemplos/Monturas.xlsx para probar con fichas sintéticas. API_TARGET configura el destino del proxy de desarrollo en el proceso Node. Solo se debe apuntar a la API local de confianza. El cliente solicita /session, conserva el token en memoria y lo envía como X-FML. Una API con token fijo deshabilita este flujo. Nunca publiques secretos en VITE_* ni expongas esta instancia a Internet.

Para Docker con SQLite, desde la raíz y con los puertos libres

```bash
OPTICSFLOW_TOKEN='' docker compose -p opticsflow-day4 --profile api config --quiet
OPTICSFLOW_TOKEN='' docker compose -p opticsflow-day4 --profile api up -d --build --wait frontend
curl -fsS http://127.0.0.1:5173/health/ready
```

Con PostgreSQL sigue [migraciones](MIGRATIONS.md) y luego ejecuta `dc up -d --build --wait frontend` en la misma sesión. Nginx sirve el build y reenvía /api, /health y /session. El servicio histórico sigue en 8766. El arranque en Docker queda pendiente de verificación.

## Navegación

| Ruta | Componente y función |
|---|---|
| /dashboard | Dashboard, indicadores y gráficos agregados por SQL |
| /products | Catalog y ProductTable, filtros, paginación, selección y orden |
| /products/new | Editor, registro manual o copia sin código con ?from= |
| /products/:code y /products/:code/edit | Detail y Editor, baja lógica, restauración y cambios parciales |
| /products/import | ImportExcel, hoja, edición, validación y confirmación atómica |
| /inventory y /inventory/movements | Inventory, consulta, formulario de movimientos y kardex |
| /labels | Labels, selección, copias, SVG, PDF de prueba y descarga PDF o ZPL |
| /purchases, /purchases/new, /purchases/import y /purchases/:id | Lista, registro, revisión de archivos, confirmación y anulación |
| /suppliers | Alta y edición de proveedores |
| /sales, /analytics, /replenishment | Información de módulos futuros |
| /settings | Configuración local de solo lectura |

El menú se pliega en escritorio y se abre con el botón de menú en móvil. La URL conserva los filtros de lista. El estado local de la selección y las correcciones sin confirmar puede perderse al salir de la pantalla. TanStack Query comparte lecturas, cancela consultas obsoletas y reintenta una vez ante red o errores 5xx. Las mutaciones confirmadas invalidan la caché. Los avisos de impresión usan el validador del motor existente. Los indicadores pendientes corresponden a fichas antiguas sin evaluación guardada, que se recalcula al editar. Se muestran las ocho marcas principales, las categorías restantes se agrupan en Otras. Las variantes recientes se ordenan por inserción local.

La ficha mantiene los campos del contrato actual. Familia, línea, material y características esperan un contrato de negocio y una migración. Los ajustes de inventario se registran por separado. [Reglas del kardex](INVENTORY.md).

## Validación

Desde frontend, con la API instalada en ../.venv

```bash
npm run typecheck
npm run lint
npm test
npm run build
npx playwright install chromium --only-shell
npx playwright test
```

Playwright inicia servidores independientes en 15173 y 18004 con SQLite temporal. Las capturas de prueba se escriben en test-results. [Escritorio](screenshots/dashboard.png) · [Móvil](screenshots/mobile.png).

## Compras

Consulta el [flujo](PURCHASES.md) y los [requisitos para leer documentos](INVOICE_PROCESSING.md). La revisión previa permanece en memoria hasta guardar. Las sugerencias requieren selección manual. Una compra confirmada se puede enviar a /labels para ajustar sus copias.
