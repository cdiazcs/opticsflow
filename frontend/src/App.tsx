import { useRead } from "./api";
import { Opening } from "./features/opening";
import { brand } from "./brand";
import { Analytics } from "./features/analytics/reports";
import { StockReport } from "./features/analytics/stock";
import {
  Sales,
  SaleDetail,
  NewSale,
  EditSalePage,
} from "./features/sales/views";
import { SalesImport } from "./features/sales/import";
import { useEffect, useState, lazy, Suspense } from "react";
import {
  Link,
  NavLink,
  Routes,
  Route,
  Navigate,
  useLocation,
} from "react-router-dom";
import {
  LayoutDashboard,
  Glasses,
  Boxes,
  Tags,
  ShoppingCart,
  Truck,
  ReceiptText,
  ChartColumn,
  RefreshCcw,
  Settings2,
  PanelLeft,
  ChevronRight,
  Store,
  Menu,
  X,
  CheckCircle2,
  type LucideIcon,
} from "lucide-react";
import { Catalog, Detail, Editor } from "./features/products";
import { ImportExcel } from "./features/excel";
import { Inventory } from "./features/inventory";
import { Labels } from "./features/labels";
import { Heading } from "./components/ui";
import {
  PurchaseList,
  PurchaseDetail,
  Suppliers,
} from "./features/purchases/views";
import { PurchaseEditor } from "./features/purchases/editor";
const Dashboard = lazy(() => import("./features/dashboard"));
const groups: [string, [string, string, LucideIcon][]][] = [
  ["General", [["dashboard", "Dashboard", LayoutDashboard]]],
  [
    "Operaciones",
    [
      ["products", "Productos", Glasses],
      ["inventory", "Inventario", Boxes],
      ["labels", "Etiquetas", Tags],
      ["purchases", "Compras", ShoppingCart],
      ["suppliers", "Proveedores", Truck],
      ["sales", "Ventas", ReceiptText],
    ],
  ],
  [
    "Inteligencia comercial",
    [
      ["analytics", "Analítica", ChartColumn],
      ["replenishment", "Reposición", RefreshCcw],
    ],
  ],
  ["Sistema", [["settings", "Configuración", Settings2]]],
];
function SystemInfo() {
  const { data, error } = useRead<{
    engine: string;
    connected: boolean;
    version: string;
    environment: string;
    backup: string | null;
  }>("/system");
  if (!data)
    return <p>{error ? "Sistema no disponible" : "Consultando sistema…"}</p>;
  return (
    <section className="panel mb-5">
      <h2>Sistema · OpticsFlow {data.version}</h2>
      <p>
        {data.engine === "postgresql" ? "PostgreSQL" : "SQLite"} ·{" "}
        {data.connected ? "Conectado" : "Sin conexión"} · {data.environment}
      </p>
      <p>Sucursal · {brand.branch}</p>
      <p>Último respaldo · {data.backup || "Sin información verificable"}</p>
    </section>
  );
}
function Future({ module, title }: { module: string; title: string }) {
  return (
    <>
      <Heading
        title={title}
        sub={
          module === "settings"
            ? "Preferencias del entorno local"
            : "Próximamente"
        }
      />
      {module === "settings" && <SystemInfo />}
      <section className="panel">
        <h2>
          {module === "settings"
            ? "Español (Perú) · Sol peruano (S/)"
            : "Módulo en preparación"}
        </h2>
        <p>
          {module === "settings"
            ? "Impresora SEWOO LK-B24 · 203 DPI · 63,4 × 15,5 mm. Las preferencias aún no son editables."
            : "Las operaciones de este módulo todavía no están disponibles."}
        </p>
      </section>
    </>
  );
}
export function App() {
  const { pathname } = useLocation();
  const [small, setSmall] = useState(
    () => localStorage.getItem("compact") === "1",
  );
  const [open, setOpen] = useState(false);
  const [toast, setToast] = useState("");
  const module = pathname.split("/")[1];
  const title =
    groups.flatMap((g) => g[1]).find(([path]) => path === module)?.[1] ||
    "Dashboard";
  useEffect(() => {
    setOpen(false);
    window.scrollTo(0, 0);
    document.title = title + " · " + brand.name;
  }, [pathname, title]);
  useEffect(() => {
    let timeout: number;
    function listen(e: Event) {
      setToast((e as CustomEvent).detail);
      clearTimeout(timeout);
      timeout = window.setTimeout(() => setToast(""), 3200);
    }
    window.addEventListener("toast", listen);
    return () => {
      window.removeEventListener("toast", listen);
      clearTimeout(timeout);
    };
  }, []);
  return (
    <div
      className={"shell " + (small ? "compact " : "") + (open ? "opened" : "")}
      onKeyDown={(e) => {
        if (e.key === "Escape") setOpen(false);
      }}
    >
      {open && (
        <button
          aria-label="Cerrar menú"
          className="veil"
          onClick={() => setOpen(false)}
        />
      )}
      <aside>
        <Link className="logo" to="/dashboard" aria-label={brand.name}>
          <img src={brand.logo} alt="" />
          <span>
            {brand.name}
            <small>{brand.branch}</small>
          </span>
        </Link>
        <nav>
          {groups.map(([group, links]) => (
            <div key={group}>
              <h3>{group}</h3>
              {links.map(([path, name, Icon]) => (
                <NavLink
                  title={name}
                  key={path}
                  to={"/" + path}
                  onClick={() => setOpen(false)}
                >
                  <Icon />
                  <span>{name}</span>
                </NavLink>
              ))}
            </div>
          ))}
        </nav>
        <div className="office">
          <Store />
          <span>
            {brand.branch}
            <small>Perú · PEN</small>
          </span>
        </div>
      </aside>
      <div className="workspace">
        <header>
          <button
            className="fold"
            aria-label="Plegar navegación"
            onClick={() => {
              localStorage.setItem("compact", small ? "0" : "1");
              setSmall(!small);
            }}
          >
            <PanelLeft />
          </button>
          <button
            className="burger"
            aria-label="Menú"
            aria-expanded={open}
            onClick={() => setOpen(!open)}
          >
            {open ? <X /> : <Menu />}
          </button>
          <Link to="/dashboard">Inicio</Link>
          <ChevronRight />
          <strong>{title}</strong>
          <Link to="/settings" className="profile" title="Configuración local">
            <img src={brand.logo} alt={brand.name} /> {brand.branch}
          </Link>
        </header>
        <main>
          <Suspense fallback={<p>Cargando panel…</p>}>
            <Routes>
              <Route path="/dashboard" element={<Dashboard />} />
              <Route path="/products" element={<Catalog />} />
              <Route path="/products/new" element={<Editor />} />
              <Route path="/products/import" element={<ImportExcel />} />
              <Route path="/products/:code" element={<Detail />} />
              <Route path="/products/:code/edit" element={<Editor edit />} />
              <Route path="/labels" element={<Labels />} />
              <Route path="/inventory/import" element={<Opening />} />
              <Route path="/inventory" element={<Inventory />} />
              <Route
                path="/inventory/movements"
                element={<Inventory history />}
              />
              <Route path="/purchases" element={<PurchaseList />} />
              <Route path="/suppliers" element={<Suppliers />} />
              <Route
                path="/purchases/new"
                element={<PurchaseEditor key="manual" />}
              />
              <Route
                path="/purchases/import"
                element={<PurchaseEditor key="upload" upload />}
              />
              <Route path="/purchases/:id" element={<PurchaseDetail />} />
              <Route
                path="/analytics/inventory"
                element={<StockReport aging />}
              />
              <Route path="/analytics/*" element={<Analytics />} />
              <Route path="/replenishment" element={<StockReport />} />
              <Route path="/sales" element={<Sales />} />
              <Route path="/sales/new" element={<NewSale />} />
              <Route path="/sales/import" element={<SalesImport />} />
              <Route path="/sales/:id/edit" element={<EditSalePage />} />
              <Route path="/sales/:id" element={<SaleDetail />} />
              {["settings"].map((path) => (
                <Route
                  key={path}
                  path={"/" + path}
                  element={<Future module={module} title={title} />}
                />
              ))}
              <Route path="*" element={<Navigate to="/dashboard" replace />} />
            </Routes>
          </Suspense>
        </main>
      </div>
      {toast && (
        <div role="status" className="toast">
          <CheckCircle2 />
          {toast}
        </div>
      )}
    </div>
  );
}
