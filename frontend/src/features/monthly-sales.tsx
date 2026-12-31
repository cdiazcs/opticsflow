import { useState } from "react";
import { useNavigate } from "react-router-dom";
import {
  BarChart,
  Bar,
  Cell,
  XAxis,
  YAxis,
  Tooltip,
  ResponsiveContainer,
} from "recharts";
import { useRead, money } from "../api";
import { Load } from "../components/ui";
type Stats = {
  net: number | null;
  documents: number | null;
  units: number | null;
  ticket: number | null;
  variation: number | null;
  month: number;
};
const names = [
  "Ene",
  "Feb",
  "Mar",
  "Abr",
  "May",
  "Jun",
  "Jul",
  "Ago",
  "Sep",
  "Oct",
  "Nov",
  "Dic",
];
export function MonthlySales() {
  const [year, setYear] = useState(new Date().getFullYear()),
    [branch, setBranch] = useState(""),
    [source, setSource] = useState(""),
    [metric, setMetric] = useState("net");
  const nav = useNavigate();
  const { data, error } = useRead<{
    months: Stats[];
    summary: Stats;
    best: number | null;
  }>(
    "/analytics/monthly?" +
      new URLSearchParams({ year: String(year), branch, source }),
  );
  const cash = (n: number | null) =>
    n == null ? "Sin datos" : money(String(n / 100));
  return (
    <section className="panel">
      <h2>Ventas mensuales</h2>
      <div className="actions">
        <label>
          Año
          <input
            aria-label="Año de ventas"
            type="number"
            min="1900"
            max="9999"
            value={year}
            onChange={(e) => setYear(Number(e.target.value))}
          />
        </label>
        <label>
          Sucursal
          <input value={branch} onChange={(e) => setBranch(e.target.value)} />
        </label>
        <label>
          Origen
          <select value={source} onChange={(e) => setSource(e.target.value)}>
            <option value="">Todas</option>
            <option value="HISTORICAL">Históricas</option>
            <option value="OPERATIONAL">Operativas</option>
          </select>
        </label>
        <label>
          Indicador
          <select value={metric} onChange={(e) => setMetric(e.target.value)}>
            {Object.entries({
              net: "Monto total vendido (S/)",
              documents: "Cantidad de ventas",
              units: "Unidades vendidas",
              ticket: "Ticket promedio",
            }).map(([k, v]) => (
              <option key={k} value={k}>
                {v}
              </option>
            ))}
          </select>
        </label>
      </div>
      {!data ? (
        <Load error={error} />
      ) : (
        <>
          <div className="invoice-grid">
            {[
              ["Ventas totales del año", cash(data.summary.net)],
              [
                "Cantidad total de ventas",
                data.summary.documents ?? "Sin datos",
              ],
              ["Ticket promedio", cash(data.summary.ticket)],
              [
                "Mes con mayores ventas",
                data.best ? names[data.best - 1] : "Sin datos",
              ],
            ].map(([k, v]) => (
              <article className="panel" key={k}>
                <small>{k}</small>
                <h3>{v}</h3>
              </article>
            ))}
          </div>
          <div style={{ height: 320, width: "100%" }}>
            <ResponsiveContainer>
              <BarChart
                data={data.months.map((m) => ({
                  ...m,
                  name: names[m.month - 1],
                  value:
                    metric === "net" || metric === "ticket"
                      ? m[metric] == null
                        ? null
                        : m[metric] / 100
                      : m[metric as "units" | "documents"],
                }))}
              >
                <XAxis dataKey="name" interval={0} />
                <YAxis />
                <Tooltip
                  content={({ active, payload }) => {
                    const m = payload?.[0]?.payload as Stats | undefined;
                    return active && m ? (
                      <div className="panel">
                        {names[m.month - 1]} {year}
                        <p>Ventas {cash(m.net)}</p>
                        <p>
                          Operaciones {m.documents ?? "Sin datos"} · Unidades{" "}
                          {m.units ?? "Sin datos"}
                        </p>
                        <p>
                          Ticket {cash(m.ticket)} · Variación{" "}
                          {m.variation == null
                            ? "Sin datos"
                            : m.variation + " %"}
                        </p>
                      </div>
                    ) : null;
                  }}
                />
                <Bar
                  dataKey="value"
                  fill="#5555ee"
                  radius={[6, 6, 0, 0]}
                  onClick={(_, index) => {
                    const m = data.months[index];
                    const month = String(m.month).padStart(2, "0");
                    const end = new Date(year, m.month, 0).getDate();
                    nav(
                      "/sales?" +
                        new URLSearchParams({
                          since: year + "-" + month + "-01",
                          until: year + "-" + month + "-" + end,
                          branch,
                          source,
                        }),
                    );
                  }}
                >
                  {data.months.map((m) => (
                    <Cell
                      key={m.month}
                      fill={m.month === data.best ? "#3730a3" : "#6366f1"}
                    />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
          <div className="actions">
            {data.months
              .filter((m) => m.net == null)
              .map((m) => (
                <small key={m.month}>{names[m.month - 1]} · Sin datos</small>
              ))}
          </div>
        </>
      )}
    </section>
  );
}
