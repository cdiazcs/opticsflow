import { useState } from "react";
import { Link } from "react-router-dom";
import {
  BarChart,
  Bar,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { useRead } from "../../api";
import { Heading, Empty, Load, Pager } from "../../components/ui";
import { useFilters, Export, options, type Report } from "./reports";
import { pen } from "../sales/views";
type StockRow = {
  selling_days: number;
  target: number | null;
  code: string;
  brand: string;
  model: string;
  stock: number | null;
  age: number | null;
  days_idle: number | null;
  days_since_sale: number | null;
  band: string;
  turnover: number | null;
  u30: number;
  u60: number;
  u90: number;
  units: number;
  coverage: number | null;
  reorder: number;
  daily: number;
  position: number | null;
  suggested: number | null;
  investment: number | null;
  priority: string;
  reason: string;
  supplier: string;
  unit_cost: number | null;
};
export function StockReport({ aging = false }: { aging?: boolean }) {
  const { q, change } = useFilters();
  const [selected, set] = useState<Record<string, number>>({});
  const [known, remember] = useState<Record<string, StockRow>>({});
  const selectedRows = Object.entries(selected).filter(
    ([, quantity]) => quantity > 0,
  );
  const proposal = selectedRows.map(([code, quantity]) => ({
    code,
    quantity,
    cost: known[code]?.unit_cost,
  }));
  const budget =
    proposal.length && proposal.every((r) => r.cost != null)
      ? proposal.reduce((sum, r) => sum + r.cost! * r.quantity, 0)
      : null;
  function apply(k: string, v: string) {
    if (k !== "page") set({});
    change(k, v);
  }
  const name = aging ? "inventory-aging" : "replenishment";
  const { data, error } = useRead<Report<StockRow>>(
    (aging ? "/analytics/inventory-aging?" : "/replenishment?") +
      new URLSearchParams(q),
  );
  const page = Number(q.page || 1);
  return (
    <>
      <Heading
        title={aging ? "Antigüedad de inventario" : "Reposición sugerida"}
        sub={
          aging
            ? "Días desde la primera entrada, última venta y último movimiento."
            : "Simulación de cobertura. Ajustar o exportar no genera órdenes de compra."
        }
      >
        <Export name={name} q={q} selection={selected} />
      </Heading>
      <section className="panel mb-5">
        <div className="actions">
          {["brand", "category", "model", "code"].map((k, i) => (
            <input
              key={k}
              value={q[k] || ""}
              className="w-36"
              placeholder={["Marca", "Categoría", "Modelo", "Código"][i]}
              aria-label={k}
              onChange={(e) => apply(k, e.target.value)}
            />
          ))}
          <select
            aria-label="Ordenar por"
            value={q.sort || ""}
            onChange={(e) => apply("sort", e.target.value)}
          >
            {options(
              aging
                ? {
                    "": "Código",
                    stock: "Stock",
                    age: "Antigüedad",
                    days_since_sale: "Sin ventas",
                  }
                : {
                    "": "Código",
                    stock: "Stock",
                    units: "Unidades",
                    coverage: "Cobertura",
                    suggested: "Sugerencia",
                    investment: "Inversión",
                  },
            )}
          </select>
          <button
            onClick={() => apply("desc", q.desc === "false" ? "true" : "false")}
          >
            {q.desc === "false" ? "Ascendente" : "Descendente"}
          </button>
        </div>
        {aging ? (
          <div className="actions mt-4">
            <label>
              Días mínimos sin movimientos
              <input
                type="number"
                min="0"
                value={q.idle || "0"}
                onChange={(e) => apply("idle", e.target.value)}
              />
            </label>
            <label>
              <input
                type="checkbox"
                checked={q.verified === "true"}
                onChange={(e) => apply("verified", String(e.target.checked))}
              />{" "}
              Historial completo para rotación de 30 días
            </label>
            <label>
              Intervalos en días
              <input
                value={q.cutoffs || "30,60,90,180,365"}
                onChange={(e) => apply("cutoffs", e.target.value)}
              />
            </label>
            <Export name="inventory" q={q} />
            <Link className="textlink" to="/analytics">
              Volver a analítica
            </Link>
          </div>
        ) : (
          <>
            <div className="invoice-grid">
              <label>
                Agrupación
                <select
                  value={q.group || "code"}
                  onChange={(e) => apply("group", e.target.value)}
                >
                  {options({
                    code: "Variante",
                    brand: "Marca",
                    model: "Modelo",
                    category: "Categoría",
                    color: "Color",
                    material: "Material",
                    supplier: "Proveedor",
                    price_band: "Rango de precio",
                    size: "Calibre",
                  })}
                </select>
              </label>
              <label>
                Ventana
                <select
                  value={q.window || "30"}
                  onChange={(e) => apply("window", e.target.value)}
                >
                  {["30", "60", "90"].map((n) => (
                    <option value={n} key={n}>
                      {n} días
                    </option>
                  ))}
                </select>
              </label>
              {Object.entries({
                lead: ["Entrega (días)", "7"],
                review: ["Revisión (días)", "14"],
                safety: ["Stock de seguridad", "1"],
                pack: ["Múltiplo de compra", "1"],
                pending: ["En tránsito confirmado", "0"],
              }).map(([k, [v, n]]) => (
                <label key={k}>
                  {v}
                  <input
                    type="number"
                    min={k === "pack" ? 1 : 0}
                    disabled={k === "pending" && !q.code}
                    value={q[k] || n}
                    onChange={(e) => apply(k, e.target.value)}
                  />
                </label>
              ))}
            </div>
            <label className="actions">
              <input
                type="checkbox"
                checked={q.verified === "true"}
                onChange={(e) => apply("verified", String(e.target.checked))}
              />
              Verifiqué que el período tenga datos completos y disponibilidad
              conocida
            </label>
          </>
        )}
        {data && (
          <p className="quality">
            {data.since} — {data.until} · {data.warnings.join(" ")}
          </p>
        )}
      </section>
      {!data ? (
        <Load error={error} />
      ) : (
        <section className="panel">
          {aging && (
            <>
              <h2>Antigüedad desde la primera entrada (días)</h2>
              <ResponsiveContainer width="100%" height={230}>
                <BarChart
                  data={Object.entries(data.ages).map(([name, n]) => ({
                    name,
                    Variantes: n,
                  }))}
                >
                  <XAxis dataKey="name" />
                  <YAxis allowDecimals={false} />
                  <Tooltip />
                  <Bar dataKey="Variantes" fill="#00796b" maxBarSize={52} />
                </BarChart>
              </ResponsiveContainer>
            </>
          )}
          {!aging && (
            <p>
              {Object.keys(selected).length
                ? Object.keys(selected).length + " seleccionadas para exportar"
                : "Se exportará el informe completo. Selecciona filas para ajustar cantidades."}
            </p>
          )}
          {!aging && (
            <div className="actions mt-4">
              <strong>Presupuesto · {pen(budget)}</strong>
              {q.group && q.group !== "code" ? (
                <p>
                  Surtido orientativo. Elige variantes antes de crear una
                  compra.
                </p>
              ) : (
                proposal.length > 0 &&
                proposal.every(
                  (r) =>
                    Number.isSafeInteger(r.quantity) && r.quantity <= 1000000,
                ) && (
                  <Link
                    className="btn primary"
                    to="/purchases/new"
                    state={{ proposal }}
                  >
                    Crear borrador de compra
                  </Link>
                )
              )}
              <p>
                Incluye solo pedidos confirmados aún no recibidos. El borrador
                requiere revisar proveedor, costos e impuestos.
              </p>
            </div>
          )}
          {!data.items.length ? (
            <Empty>Sin variantes activas para estos filtros.</Empty>
          ) : (
            <div className="scroll mt-4">
              <table>
                <thead>
                  <tr>
                    {(aging
                      ? [
                          "Variante",
                          "Stock",
                          "Primera entrada",
                          "Sin venta",
                          "Sin movimiento",
                          "Intervalo sin venta",
                          "Rotación",
                        ]
                      : [
                          "Elegir",
                          "Marca y modelo",
                          "Stock",
                          "30 d",
                          "60 d",
                          "90 d",
                          "Cobertura (d)",
                          "Sugerencia",
                          "Prioridad",
                          "Inversión",
                          "Motivo",
                        ]
                    ).map((h) => (
                      <th key={h}>{h}</th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {data.items.map((r) => (
                    <tr key={r.code}>
                      {!aging && (
                        <td>
                          <input
                            type="checkbox"
                            aria-label={"Elegir " + r.code}
                            checked={Object.hasOwn(selected, r.code)}
                            onChange={(e) => {
                              remember({ ...known, [r.code]: r });
                              const next = { ...selected };
                              if (e.target.checked)
                                next[r.code] = r.suggested ?? 0;
                              else delete next[r.code];
                              set(next);
                            }}
                          />
                        </td>
                      )}
                      <td>
                        {r.brand} {r.model}
                        <small>
                          {r.code} · {r.supplier || "Sin proveedor"}
                        </small>
                      </td>
                      <td>{r.stock ?? "—"}</td>
                      {aging ? (
                        <>
                          <td>{r.age ?? "—"}</td>
                          <td>{r.days_since_sale ?? "—"}</td>
                          <td>{r.days_idle ?? "—"}</td>
                          <td>{r.band}</td>
                          <td>{r.turnover ?? "—"}</td>
                        </>
                      ) : (
                        <>
                          <td>{r.u30}</td>
                          <td>{r.u60}</td>
                          <td>{r.u90}</td>
                          <td>{r.coverage ?? "—"}</td>
                          <td>
                            {Object.hasOwn(selected, r.code) ? (
                              <input
                                className="w-24"
                                aria-label={"Ajustar " + r.code}
                                type="number"
                                min="0"
                                value={selected[r.code]}
                                onChange={(e) =>
                                  set({
                                    ...selected,
                                    [r.code]: Number(e.target.value),
                                  })
                                }
                              />
                            ) : (
                              (r.suggested ?? "—")
                            )}
                          </td>
                          <td>
                            <span
                              className={"badge " + ("priority-" + r.priority)}
                            >
                              {
                                (
                                  {
                                    Alta: "Urgente",
                                    Media: "Próxima",
                                    Baja: "Suficiente",
                                    Lenta: "Baja rotación",
                                    Revisar: "Insuficiente",
                                  } as Record<string, string>
                                )[r.priority]
                              }
                            </span>
                          </td>
                          <td>
                            {pen(
                              Object.hasOwn(selected, r.code) &&
                                r.unit_cost != null
                                ? r.unit_cost * selected[r.code]
                                : r.investment,
                            )}
                          </td>
                          <td>
                            {r.reason}
                            <small>
                              {r.selling_days} días con ventas · Objetivo{" "}
                              {r.target ?? "—"} · Demanda {r.daily ?? "—"}/día ·
                              Punto {r.reorder ?? "—"} · Posición{" "}
                              {r.position ?? "—"}
                            </small>
                          </td>
                        </>
                      )}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
          <Pager
            page={page}
            next={page * 25 < data.total}
            set={(n) => apply("page", String(n))}
          />
        </section>
      )}
    </>
  );
}
