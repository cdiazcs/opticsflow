import { useState } from "react";
import { Link, NavLink, useLocation, useSearchParams } from "react-router-dom";
import { useMutation } from "@tanstack/react-query";
import {
  Bar,
  Line,
  ComposedChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { Download, ArrowUpRight } from "lucide-react";
import { request, useRead } from "../../api";
import { Heading, Load, Empty, Pager, ErrorBox } from "../../components/ui";
import { pen } from "../sales/views";
export type Query = Record<string, string>;
type Stats = Record<string, number | null>;
export type Report<T> = {
  items: T[];
  customers: { label: string; revenue: number }[];
  methods: { label: string; documents: number }[];
  slow: { label: string; days: number }[];
  summary: Stats;
  inventory: Stats;
  warnings: string[];
  since: string;
  until: string;
  total: number;
  ages: Record<string, number>;
  bands: Record<string, number>;
};
type Row = {
  label: string;
  period: string;
  units: number | null;
  net: number | null;
  documents: number;
  revenue: number;
  costs: number | null;
  margin: number | null;
  margin_pct: number | null;
  abc?: string;
  cumulative?: number;
};
const ranges = {
  today: "Hoy",
  "7": "Últimos 7 días",
  "30": "Últimos 30 días",
  "60": "Últimos 60 días",
  "90": "Últimos 90 días",
  month: "Mes actual",
  previous: "Mes anterior",
  bimester: "Bimestre actual",
  quarter: "Trimestre actual",
  semester: "Semestre actual",
  year: "Año actual",
  custom: "Personalizado",
};
export const dimensions = {
  code: "Variante",
  brand: "Marca",
  model: "Modelo",
  color: "Color",
  category: "Categoría",
  material: "Material",
  size: "Calibre",
  price: "Rango de precio",
  supplier: "Proveedor",
};
export const options = (values: Query) =>
  Object.entries(values).map(([k, v]) => (
    <option value={k} key={k}>
      {v}
    </option>
  ));
export function Export({
  name,
  q,
  selection = {},
}: {
  name: string;
  q: Query;
  selection?: Record<string, number>;
}) {
  const download = useMutation({
    mutationFn: async (format: string) => {
      const blob = await request<Blob>(
        "/analytics/export",
        { report: name, filters: q, format, selection },
        "POST",
        undefined,
        true,
      );
      const a = document.createElement("a");
      a.href = URL.createObjectURL(blob);
      a.download = name + "." + format;
      a.click();
      setTimeout(() => URL.revokeObjectURL(a.href), 20000);
    },
  });
  return (
    <div className="actions">
      <button
        disabled={download.isPending}
        onClick={() => download.mutate("xlsx")}
      >
        <Download />
        Excel
      </button>
      <button
        disabled={download.isPending}
        onClick={() => download.mutate("csv")}
      >
        CSV
      </button>
      <ErrorBox error={download.error} />
    </div>
  );
}
export function useFilters() {
  const [params, set] = useSearchParams();
  const q = Object.fromEntries(params);
  function change(k: string, v: string) {
    const next = new URLSearchParams(params);
    next.delete("page");
    if (v) next.set(k, v);
    else next.delete(k);
    if (k === "period" && v !== "custom") {
      next.delete("since");
      next.delete("until");
    }
    set(next, { replace: true });
  }
  return { q, change };
}
export function Filters({
  q,
  change,
  compact = false,
}: {
  q: Query;
  change: (k: string, v: string) => void;
  compact?: boolean;
}) {
  return (
    <div className="actions">
      <select
        aria-label="Período"
        value={q.period || "30"}
        onChange={(e) => change("period", e.target.value)}
      >
        {options(ranges)}
      </select>
      {q.period === "custom" &&
        ["since", "until"].map((k) => (
          <input
            aria-label={k === "since" ? "Desde" : "Hasta"}
            type="date"
            key={k}
            value={q[k] || ""}
            onChange={(e) => change(k, e.target.value)}
          />
        ))}
      {!compact && (
        <>
          <select
            aria-label="Origen"
            value={q.source || ""}
            onChange={(e) => change("source", e.target.value)}
          >
            {options({
              "": "Todos los orígenes",
              OPERATIONAL: "Solo operativas",
              HISTORICAL: "Solo históricas",
              LINKED: "Con producto identificado",
              UNLINKED: "Sin producto identificado",
            })}
          </select>
          {Object.entries({
            branch: "Sucursal",
            brand: "Marca",
            model: "Modelo",
            category: "Categoría",
          }).map(([k, v]) => (
            <input
              className="w-32"
              key={k}
              aria-label={v}
              placeholder={v}
              value={q[k] || ""}
              onChange={(e) => change(k, e.target.value)}
            />
          ))}
        </>
      )}
    </div>
  );
}
export function KPIs({ q, compact = false }: { q: Query; compact?: boolean }) {
  const { data: d, error } = useRead<Report<Row>>(
    "/analytics/summary?" + new URLSearchParams(q),
  );
  if (!d) return <Load error={error} />;
  const s = d.summary,
    i = d.inventory;
  const metrics = [
    ["Ventas netas", pen(s.net)],
    ["Unidades netas", s.units],
    ["Ticket promedio", pen(s.ticket)],
    ["Margen bruto", pen(s.margin)],
    ["Documentos", s.documents],
    ["Documentos con costo completo", s.covered],
    ["Compras confirmadas PEN", pen(s.purchases)],
    ["Sin movimiento ≥ 90 días", i.idle],
    ["Costo conocido · " + i.cost_coverage + " variantes", pen(i.known_value)],
    ["Ventas brutas sin impuesto", pen(s.gross)],
    ["Descuentos", pen(s.discounts)],
    ["Reversiones", pen(s.refunds)],
    ["Cobros registrados", pen(s.paid)],
    ["Saldo original", pen(s.due)],
    ["Costo histórico", pen(s.costs)],
    ["Margen bruto %", s.margin_pct == null ? null : s.margin_pct + " %"],
    ["Stock verificado", i.available],
    ["Valor potencial", pen(i.potential)],
    ["Valor al último costo estimado", pen(i.estimated_value)],
    ["Stock crítico", i.critical],
    ["Agotados", i.depleted],
    ["Sin conteo", i.unknown],
    ["Reposición estimada · variantes evaluables", i.suggested],
  ];
  return (
    <>
      <div className="kpis">
        {metrics
          .filter(
            (_, index) =>
              !compact ||
              [0, 1, 2, 3, 4, 5, 6, 7, 14, 15, 16, 17, 18, 19, 20, 21].includes(
                index,
              ),
          )
          .map(([label, v]) => (
            <div key={label}>
              <small>{label}</small>
              <strong>{v ?? "Sin datos"}</strong>
            </div>
          ))}
      </div>
      <p>
        {d.since} — {d.until} · {s.days_with_sales} días con documentos ·{" "}
        {s.variation == null
          ? "Sin comparación suficiente"
          : s.variation +
            " % frente a " +
            s.previous_since +
            " — " +
            s.previous_until}
      </p>
      {!compact && (
        <div className="charts mt-4">
          <Breakdown
            title="Compras y ventas del período (S/)"
            values={[
              ["Compras", s.purchases],
              ["Ventas", s.net],
              ["Ventas anteriores", s.previous],
            ].map(([name, n]) => ({
              name: String(name),
              value: n == null ? null : Number(n) / 100,
            }))}
          />
          <Breakdown
            title="Ventas por cliente registrado (S/)"
            values={(d.customers || []).map((c) => ({
              name: c.label,
              value: c.revenue / 100,
            }))}
          />
          <Breakdown
            title="Documentos por método de pago"
            values={d.methods.map((m) => ({
              name: m.label,
              value: m.documents,
            }))}
          />
          <Breakdown
            title="Variantes por disponibilidad"
            values={[
              { name: "Sin conteo", value: i.unknown },
              { name: "Agotadas", value: i.depleted },
              { name: "Críticas", value: i.critical },
              {
                name: "Otras",
                value:
                  Number(i.tracked) - Number(i.depleted) - Number(i.critical),
              },
            ]}
          />
          <Breakdown
            title="Días sin venta · stock positivo"
            values={d.slow.map((r) => ({ name: r.label, value: r.days }))}
          />
        </div>
      )}
      {d.warnings.length > 0 && (
        <p className="quality">{d.warnings.join(" ")}</p>
      )}
    </>
  );
}
function Breakdown({
  title,
  values,
}: {
  title: string;
  values: { name: string; value: number | null }[];
}) {
  return (
    <section className="panel">
      <h2>{title}</h2>
      {values.some((i) => i.value != null) ? (
        <ResponsiveContainer width="100%" height={210}>
          <ComposedChart data={values}>
            <XAxis dataKey="name" />
            <YAxis />
            <Tooltip />
            <Bar
              dataKey="value"
              name={title}
              fill="var(--brand)"
              maxBarSize={45}
            />
          </ComposedChart>
        </ResponsiveContainer>
      ) : (
        <Empty>Sin información suficiente.</Empty>
      )}
    </section>
  );
}
export function DashboardSales() {
  const { q, change } = useFilters();
  return (
    <section className="panel mb-5">
      <div className="actions justify-between">
        <h2>Ventas del período</h2>
        <div className="actions">
          <Filters q={q} change={change} />
          <Link
            className="textlink actions"
            to={"/analytics?" + new URLSearchParams(q)}
          >
            Analítica <ArrowUpRight />
          </Link>
        </div>
      </div>
      <KPIs q={q} compact />
    </section>
  );
}
export function Chart({
  rows,
  metric = "revenue",
  pareto = false,
  trend = false,
}: {
  rows: Row[];
  metric?: string;
  pareto?: boolean;
  trend?: boolean;
}) {
  if (!rows.length)
    return <Empty>Sin registros para el período seleccionado.</Empty>;
  const data = rows.map((r) => ({
    name: r.label || r.period,
    Unidades: r.units,
    Margen: r.margin == null ? null : r.margin / 100,
    Importe:
      (trend ? r.net : r.revenue) == null
        ? null
        : Number(trend ? r.net : r.revenue) / 100,
    Acumulado: r.cumulative,
  }));
  return (
    <div className="chart">
      <ResponsiveContainer width="100%" height={260}>
        <ComposedChart data={data} margin={{ left: 0, right: 8, bottom: 5 }}>
          <CartesianGrid stroke="#e8eef2" vertical={false} />
          <XAxis
            dataKey="name"
            axisLine={false}
            tickLine={false}
            tickFormatter={(s) => String(s).slice(0, 13)}
          />
          <YAxis width={62} axisLine={false} tickLine={false} />
          <YAxis
            yAxisId="right"
            orientation="right"
            width={48}
            domain={pareto ? [0, 100] : [0, "auto"]}
            axisLine={false}
            tickLine={false}
          />
          <Tooltip />
          <Legend />
          <Bar
            dataKey={
              pareto && metric === "units"
                ? "Unidades"
                : metric === "margin" && !trend
                  ? "Margen"
                  : "Importe"
            }
            name={
              pareto && metric === "units"
                ? "Unidades"
                : metric === "margin" && !trend
                  ? "Margen (S/)"
                  : "Importe (S/)"
            }
            fill="#008578"
            maxBarSize={40}
            radius={[5, 5, 0, 0]}
            isAnimationActive={false}
          />
          <Line
            yAxisId="right"
            dataKey={pareto ? "Acumulado" : "Unidades"}
            name={pareto ? "Acumulado (%)" : "Unidades"}
            stroke="#34578a"
            strokeWidth={2.5}
            isAnimationActive={false}
          />
        </ComposedChart>
      </ResponsiveContainer>
    </div>
  );
}
function Mini({ title, name, q }: { title: string; name: string; q: Query }) {
  const { data, error } = useRead<Report<Row>>(
    "/analytics/" +
      name +
      "?" +
      new URLSearchParams({ ...q, size: "10", page: "1" }),
  );
  return (
    <section className="panel">
      <h2>{title}</h2>
      {data ? (
        <Chart
          rows={data.items}
          metric={q.metric}
          trend={name === "sales-trend"}
        />
      ) : (
        <Load error={error} />
      )}
    </section>
  );
}
export function Analytics() {
  const route = useLocation().pathname.split("/")[2] || "";
  const { q, change } = useFilters();
  const [abc, setABC] = useState(false);
  const trend = !route;
  const name = trend
    ? "sales-trend"
    : abc
      ? "abc"
      : route === "profitability"
        ? "profitability"
        : route === "brands"
          ? "top-brands"
          : "top-products";
  const dim = route === "brands" ? "brand" : q.dimension || "code";
  const filter: Query = {
    ...q,
    grain: q.grain || "day",
    dimension: dim,
    metric: q.metric || (route === "profitability" ? "margin" : "revenue"),
  };
  const { data, error } = useRead<Report<Row>>(
    "/analytics/" + name + "?" + new URLSearchParams(filter),
  );
  const shared = Object.fromEntries(
    Object.entries(q).filter(([k]) =>
      [
        "period",
        "since",
        "until",
        "source",
        "branch",
        "brand",
        "model",
        "category",
      ].includes(k),
    ),
  );
  return (
    <>
      <Heading
        title="Analítica comercial"
        sub="Ventas por fecha de emisión y devoluciones atribuidas a su venta original."
      >
        <Export name={name} q={filter} />
      </Heading>
      <nav className="actions mb-5">
        {Object.entries({
          "": "Resumen",
          products: "Productos",
          brands: "Marcas",
          profitability: "Rentabilidad",
        }).map(([k, v]) => (
          <NavLink
            className="btn"
            key={k}
            end
            to={
              "/analytics" +
              (k ? "/" + k : "") +
              "?" +
              new URLSearchParams(shared)
            }
          >
            {v}
          </NavLink>
        ))}
        <Link className="btn" to="/analytics/inventory">
          Antigüedad
        </Link>
      </nav>
      <section className="panel mb-5">
        <Filters q={q} change={change} />
        {trend && (
          <>
            <label className="actions">
              <input
                type="checkbox"
                checked={q.verified === "true"}
                onChange={(e) => change("verified", String(e.target.checked))}
              />
              Verifiqué las ventas y la disponibilidad global de los últimos 30
              días para estimar reposición
            </label>
            <KPIs q={{ ...shared, verified: q.verified || "false" }} />
          </>
        )}
      </section>
      <section className="panel mb-5">
        <div className="actions justify-between">
          <h2>
            {trend
              ? "Evolución de ventas"
              : abc
                ? "Pareto ABC"
                : "Ranking por " +
                  dimensions[dim as keyof typeof dimensions].toLowerCase()}
          </h2>
          {trend ? (
            <select
              aria-label="Agrupación temporal"
              value={filter.grain}
              onChange={(e) => change("grain", e.target.value)}
            >
              {options({
                day: "Diaria",
                week: "Semanal",
                month: "Mensual",
                bimester: "Bimestral",
                year: "Anual",
              })}
            </select>
          ) : (
            <div className="actions">
              {route !== "brands" && (
                <select
                  aria-label="Dimensión"
                  value={dim}
                  onChange={(e) => change("dimension", e.target.value)}
                >
                  {options(dimensions)}
                </select>
              )}
              <select
                aria-label="Ordenar por"
                value={filter.metric}
                onChange={(e) => change("metric", e.target.value)}
              >
                {options({
                  revenue: "Ingresos",
                  units: "Unidades",
                  margin: "Margen bruto",
                })}
              </select>
              <label className="actions">
                <input
                  type="checkbox"
                  checked={abc}
                  onChange={(e) => setABC(e.target.checked)}
                />
                ABC
              </label>
              {abc &&
                ["a", "b"].map((k, i) => (
                  <label key={k}>
                    {k.toUpperCase()} %
                    <input
                      className="w-24"
                      type="number"
                      value={q[k] || (i ? "95" : "80")}
                      onChange={(e) => change(k, e.target.value)}
                    />
                  </label>
                ))}
            </div>
          )}
        </div>
        {!data ? (
          <Load error={error} />
        ) : (
          <>
            <Chart
              rows={data.items}
              trend={trend}
              metric={filter.metric}
              pareto={abc && !trend}
            />
            {!trend && <p className="quality">{data.warnings.join(" ")}</p>}
            <div className="scroll">
              <table>
                <thead>
                  <tr>
                    {(trend
                      ? ["Período", "Documentos", "Unidades", "Neto"]
                      : [
                          "Grupo",
                          "Unidades",
                          "Ingresos",
                          "Costo",
                          "Margen",
                          "Margen %",
                          "ABC",
                        ]
                    ).map((h) => (
                      <th key={h}>{h}</th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {data.items.map((r, i) => (
                    <tr key={i}>
                      <td>{r.period || r.label}</td>
                      {trend && <td>{r.documents}</td>}
                      <td>{r.units ?? "—"}</td>
                      <td>{pen(trend ? r.net : r.revenue)}</td>
                      {!trend && (
                        <>
                          <td>{pen(r.costs)}</td>
                          <td>{pen(r.margin)}</td>
                          <td>{r.margin_pct ?? "—"}</td>
                          <td>{r.abc || "—"}</td>
                        </>
                      )}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <Pager
              page={Number(q.page || 1)}
              next={Number(q.page || 1) * 25 < data.total}
              set={(p) => change("page", String(p))}
            />
          </>
        )}
      </section>
      {trend && (
        <div className="charts">
          <Mini
            title="Comparación mensual"
            name="sales-trend"
            q={{ ...shared, grain: "month" }}
          />
          <Mini
            title="Diez marcas por ingresos"
            name="top-brands"
            q={{ ...shared, metric: "revenue" }}
          />
          <Mini
            title="Diez variantes por ingresos"
            name="top-products"
            q={{ ...shared, metric: "revenue" }}
          />
          <Mini
            title="Diez modelos por unidades"
            name="top-products"
            q={{ ...shared, dimension: "model", metric: "units" }}
          />
          <Mini
            title="Mayor margen conocido"
            name="profitability"
            q={{ ...shared, metric: "margin" }}
          />
          <Mini title="Categorías" name="categories" q={shared} />
          <Mini
            title="Rangos de precio (S/)"
            name="top-products"
            q={{ ...shared, dimension: "price" }}
          />
        </div>
      )}
    </>
  );
}
