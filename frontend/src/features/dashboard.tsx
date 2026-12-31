import { MonthlySales } from "./monthly-sales";
import { DashboardSales } from "./analytics/reports";
import { PurchaseMetrics } from "./purchases/metrics";
import { Link } from "react-router-dom";
import {
  Plus,
  FileUp,
  Tags,
  Boxes,
  Glasses,
  Layers3,
  ArrowUpRight,
  AlertCircle,
  ArrowRight,
  Box,
  type LucideIcon,
} from "lucide-react";
import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  ResponsiveContainer,
  PieChart,
  Pie,
  Tooltip,
} from "recharts";
import { useRead } from "../api";
import { Heading, Load, Empty } from "../components/ui";
import { Movements, type Movement } from "./inventory";
type Group = { name: string; total: number };
type Summary = {
  total: number;
  brands: number;
  active: number;
  stock: number;
  issues: number;
  pending: number;
  by_category: Group[];
  by_brand: Group[];
  latest: { codigo: string; marca: string; modelo: string }[];
  recent: Movement[];
};
const colors = [
  "#008678",
  "#284a65",
  "#efae57",
  "#56b3aa",
  "#957ec6",
  "#8197a4",
  "#cc7864",
  "#b8d6df",
];
function Breakdown({
  groups,
  brands,
  total,
}: {
  groups: Group[];
  brands?: boolean;
  total: number;
}) {
  const rest = total - groups.reduce((n, g) => n + g.total, 0);
  const data = [
    ...groups,
    ...(rest ? [{ name: "Otras", total: rest }] : []),
  ].map((g, i) => ({ ...g, fill: colors[i] || "#b5bcca" }));
  return (
    <section className="panel">
      <h2>{brands ? "Productos por marca" : "Distribución por categoría"}</h2>
      <p>Variantes del catálogo</p>
      {!total ? (
        <Empty>Registra productos para ver la distribución.</Empty>
      ) : brands ? (
        <div className="chart">
          <ResponsiveContainer
            width="100%"
            height={Math.max(200, groups.length * 34)}
          >
            <BarChart
              layout="vertical"
              data={groups}
              margin={{ right: 38, left: 6 }}
            >
              <XAxis type="number" hide allowDecimals={false} />
              <YAxis
                type="category"
                dataKey="name"
                width={100}
                tickLine={false}
                axisLine={false}
                tickFormatter={(s) => String(s).slice(0, 12)}
              />
              <Tooltip cursor={false} />
              <Bar
                isAnimationActive={false}
                name="Variantes"
                dataKey="total"
                fill="#008678"
                radius={[0, 5, 5, 0]}
                barSize={16}
                label={{ position: "right" }}
              />
            </BarChart>
          </ResponsiveContainer>
        </div>
      ) : (
        <div className="donut">
          <div className="relative">
            <PieChart width={176} height={176}>
              <Pie
                data={data}
                dataKey="total"
                innerRadius={59}
                outerRadius={82}
                paddingAngle={1}
                isAnimationActive={false}
              />
              <Tooltip />
            </PieChart>
            <strong>
              {total}
              <small>Variantes</small>
            </strong>
          </div>
          <ul>
            {data.map((g, i) => (
              <li key={i}>
                <i style={{ background: g.fill }} />
                {g.name}
                <b>{g.total}</b>
              </li>
            ))}
          </ul>
        </div>
      )}
    </section>
  );
}
export default function Dashboard() {
  const { data: d, error } = useRead<Summary>("/dashboard/summary");
  const metrics: [string, number, string, LucideIcon, string][] = d
    ? [
        [
          "Productos activos",
          d.active,
          d.total - d.active + " desactivados",
          Glasses,
          "products?status=active",
        ],
        [
          "Total de variantes",
          d.total,
          "Catálogo completo",
          Layers3,
          "products",
        ],
        [
          "Marcas registradas",
          d.brands,
          "Todas las categorías",
          Box,
          "products",
        ],
        ["Stock disponible", d.stock, "Unidades activas", Boxes, "inventory"],
      ]
    : [];
  return (
    <>
      <Heading
        title="Resumen general"
        sub="Consulta el estado de tu catálogo e inventario."
      >
        <Link className="btn" to="/products/import">
          <FileUp />
          Importar Excel
        </Link>
        <Link className="btn primary" to="/products/new">
          <Plus />
          Registrar montura
        </Link>
      </Heading>
      {!d ? (
        <Load error={error} />
      ) : (
        <>
          <div className="metrics">
            {metrics.map(([label, n, detail, Icon, to]) => (
              <Link key={label} to={"/" + to} className="panel">
                <div className="flex justify-between items-center">
                  <span className="tile">
                    <Icon />
                  </span>
                  <ArrowUpRight />
                </div>
                <p>{label}</p>
                <strong>{n.toLocaleString("es-PE")}</strong>
                <small>{detail}</small>
              </Link>
            ))}
          </div>
          <MonthlySales />
          <DashboardSales />
          <div className="shortcuts">
            <Link to="/labels">
              <Tags />
              Generar etiquetas
              <ArrowRight />
            </Link>
            <Link to="/inventory">
              <Boxes />
              Consultar inventario
              <ArrowRight />
            </Link>
            <Link to="/products">
              <AlertCircle />
              {d.issues} con problemas de impresión · {d.pending} por revisar
              <ArrowRight />
            </Link>
          </div>
          <div className="charts">
            <Breakdown groups={d.by_brand} total={d.total} brands />
            <Breakdown groups={d.by_category} total={d.total} />
          </div>
          <section className="panel mb-5">
            <div className="flex flex-wrap justify-between gap-2 mb-3">
              <h2>Variantes recientes</h2>
              <Link className="textlink" to="/products">
                Ver catálogo →
              </Link>
            </div>
            {d.latest.length ? (
              <div className="latest">
                {d.latest.map((p) => (
                  <Link key={p.codigo} to={"/products/" + p.codigo}>
                    <Glasses />
                    <span>
                      {p.marca} · {p.modelo}
                      <small>{p.codigo}</small>
                    </span>
                  </Link>
                ))}
              </div>
            ) : (
              <Empty>Todavía no hay productos registrados.</Empty>
            )}
          </section>
          <section className="panel">
            <div className="flex flex-wrap justify-between gap-2 mb-3">
              <h2>Últimos movimientos</h2>
              <Link className="textlink" to="/inventory/movements">
                Ver historial →
              </Link>
            </div>
            <Movements rows={d.recent} />
          </section>
          <PurchaseMetrics />
        </>
      )}
    </>
  );
}
