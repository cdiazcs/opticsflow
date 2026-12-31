import { Link } from "react-router-dom";
import { useRead, money } from "../../api";
import { Load } from "../../components/ui";
import type { Summary } from "./types";
import { Orders } from "./views";

type Stats = {
  month: string;
  amount: string;
  units: number;
  purchases: number;
  suppliers: number;
  states: Record<string, number>;
  latest: Summary[];
  monthly: { amount: string; period: string }[];
  by_supplier: { amount: string; name: string; n: number }[];
};
export function PurchaseMetrics() {
  const { data: d, error } = useRead<Stats>("/dashboard/purchases");
  if (!d) return <Load error={error} />;
  return (
    <section className="panel mt-5">
      <div className="actions justify-between">
        <h2>Compras · {d.month}</h2>
        <Link className="textlink" to="/purchases">
          Ver compras →
        </Link>
      </div>
      <div className="invoice-grid">
        {[
          ["Confirmadas del mes", d.purchases],
          ["Importe del mes", money(d.amount)],
          ["Unidades adquiridas", d.units],
          ["Proveedores", d.suppliers],
          ["Por revisar", d.states.PENDING_REVIEW || 0],
          ["Borradores", d.states.DRAFT || 0],
          ["Anuladas", d.states.CANCELLED || 0],
        ].map(([label, value]) => (
          <div key={label}>
            <p>{label}</p>
            <strong>{value}</strong>
          </div>
        ))}
      </div>
      <Orders rows={d.latest} />
      {!!d.monthly.length && (
        <div className="charts mt-5">
          <div>
            <b>Por proveedor · confirmadas</b>
            {d.by_supplier.map((s, i) => (
              <p key={i}>
                {s.name} · {s.n} · {money(s.amount)}
              </p>
            ))}
          </div>
          <div>
            <b>Evolución mensual</b>
            {d.monthly.map((m) => (
              <p key={m.period}>
                {m.period} · {money(m.amount)}
              </p>
            ))}
          </div>
        </div>
      )}
    </section>
  );
}
