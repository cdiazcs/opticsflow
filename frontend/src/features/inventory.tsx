import { Template } from "./opening";
import { Export } from "./analytics/reports";
import { useRef, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { History, Plus, Boxes } from "lucide-react";
import { money, request, useRead, useSave, notify, type Product } from "../api";
import { Empty, ErrorBox, Heading, Load, Modal, Pager } from "../components/ui";
const kinds = {
  INITIAL_STOCK: "Inventario inicial",
  ADJUSTMENT_IN: "Ajuste de entrada",
  ADJUSTMENT_OUT: "Ajuste de salida",
  RETURN_IN: "Devolución recibida",
  RETURN_OUT: "Devolución entregada",
};
export type Movement = {
  id: number;
  codigo: string;
  kind: keyof typeof kinds | "PURCHASE" | "SALE";
  quantity: number;
  reason: string;
  balance: number;
  created_at: string;
};
type Stock = Pick<
  Product,
  "codigo" | "marca" | "modelo" | "color" | "talla" | "active"
> & {
  balance: number;
  cost: number | null;
  investment: string | null;
  potential: string;
};
export function Movements({ rows }: { rows: Movement[] }) {
  return rows.length ? (
    <div className="scroll">
      <table>
        <thead>
          <tr>
            {[
              "Fecha",
              "Código",
              "Movimiento",
              "Motivo",
              "Unidades",
              "Saldo",
            ].map((s) => (
              <th key={s}>{s}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((m) => (
            <tr key={m.id}>
              <td>{new Date(m.created_at).toLocaleString("es-PE")}</td>
              <td>{m.codigo}</td>
              <td>
                {m.kind === "SALE"
                  ? "Venta"
                  : m.kind === "PURCHASE"
                    ? "Compra"
                    : kinds[m.kind]}
              </td>
              <td>{m.reason}</td>
              <td>
                {m.kind === "SALE" || m.kind.endsWith("OUT") ? "−" : "+"}
                {m.quantity}
              </td>
              <td>{m.balance}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  ) : (
    <Empty>Aún no hay movimientos de inventario.</Empty>
  );
}
function Move({
  code,
  close,
  initial,
}: {
  initial: string;
  code: string;
  close: () => void;
}) {
  const key = useRef(crypto.randomUUID());
  const save = useSave(
    (body: {
      kind: string;
      code: string;
      quantity: number;
      reason: string;
      key: string;
    }) => {
      const { kind, ...rest } = body;
      return kind === "COUNT"
        ? request("/inventory/counts", rest)
        : request("/inventory/movements", body);
    },
    () => {
      notify("Movimiento registrado");
      close();
    },
  );
  return (
    <Modal title="Registrar movimiento" close={close}>
      <form
        onChange={() => {
          key.current = crypto.randomUUID();
        }}
        onSubmit={(e) => {
          e.preventDefault();
          const data = Object.fromEntries(new FormData(e.currentTarget));
          save.mutate({
            code: String(data.code),
            reason: String(data.reason),
            kind: String(data.kind),
            quantity: Number(data.quantity),
            key: key.current,
          });
        }}
      >
        <fieldset className="grid gap-4" disabled={save.isPending}>
          <label>
            Código
            <input name="code" required defaultValue={code} />
          </label>
          <label>
            Movimiento
            <select name="kind" defaultValue={initial}>
              <option value="COUNT">Conteo físico por diferencia</option>
              {Object.entries(kinds).map(([k, v]) => (
                <option value={k} key={k}>
                  {v}
                </option>
              ))}
            </select>
          </label>
          <label>
            Unidades físicas
            <input name="quantity" type="number" min="0" required />
          </label>
          <label>
            Motivo
            <input required name="reason" />
          </label>
          <ErrorBox error={save.error} />
          <button className="primary">Confirmar movimiento</button>
        </fieldset>
      </form>
    </Modal>
  );
}
export function Inventory({ history = false }: { history?: boolean }) {
  const options = [
    "Marca",
    "Modelo",
    "Color",
    "Talla",
    "Stock",
    "Costo unitario",
    "Costo total",
    "Venta potencial",
  ];
  const [columns, setColumns] = useState<string[]>(
    () =>
      JSON.parse(localStorage.getItem("inventoryColumns") || "null") ?? options,
  );

  const [params, set] = useSearchParams();
  const [initial, kind] = useState("INITIAL_STOCK");
  const [code, move] = useState<string | null>(null);
  const page = Number(params.get("page")) || 1;
  const filter = params.get("code") || "";
  const query = useRead<Movement[] | Stock[] | Stock>(
    history
      ? "/inventory/movements?" + params
      : filter
        ? "/inventory/" + encodeURIComponent(filter.trim())
        : "/inventory?page=" + page,
  );
  const rows = query.data
    ? Array.isArray(query.data)
      ? query.data
      : [query.data]
    : [];
  return (
    <>
      <Heading
        title={history ? "Movimientos" : "Inventario"}
        sub={
          history
            ? "Kardex de entradas, salidas y saldos por variante."
            : "Unidades físicas por variante del catálogo."
        }
      >
        <Link
          className="btn"
          to={history ? "/inventory" : "/inventory/movements"}
        >
          {history ? <Boxes /> : <History />}
          {history ? "Ver inventario" : "Movimientos"}
        </Link>
        <button className="primary" onClick={() => move(filter)}>
          <Plus />
          Registrar movimiento
        </button>
      </Heading>
      {!history && (
        <div className="actions mb-4">
          <Link className="btn" to="/inventory/import">
            Importar inventario desde Excel
          </Link>
          <Template />
          {Object.entries({
            ADJUSTMENT_IN: "Registrar entrada",
            ADJUSTMENT_OUT: "Registrar salida",
            COUNT: "Realizar conteo físico",
          }).map(([k, v]) => (
            <button
              key={k}
              onClick={() => {
                kind(k);
                move(filter);
              }}
            >
              {v}
            </button>
          ))}
          <Link className="btn" to="/inventory/movements">
            Consultar Kardex
          </Link>
          Exportar inventario <Export name="inventory" q={{}} />
        </div>
      )}
      <section className="panel">
        {!history && (
          <details>
            <summary>Columnas</summary>
            {options.map((k) => (
              <label className="mr-3" key={k}>
                <input
                  type="checkbox"
                  checked={columns.includes(k)}
                  onChange={() => {
                    const next = columns.includes(k)
                      ? columns.filter((c) => c !== k)
                      : [...columns, k];
                    setColumns(next);
                    localStorage.setItem(
                      "inventoryColumns",
                      JSON.stringify(next),
                    );
                  }}
                />
                {k}
              </label>
            ))}
          </details>
        )}
        <form
          className="actions mb-5"
          onSubmit={(e) => {
            e.preventDefault();
            set({
              code: String(new FormData(e.currentTarget).get("code")).trim(),
            });
          }}
        >
          <input
            name="code"
            aria-label="Código"
            placeholder="Código exacto"
            defaultValue={filter}
            key={filter}
          />
          <button>Consultar</button>
          {filter && (
            <button type="button" onClick={() => set({})}>
              Ver todos
            </button>
          )}
        </form>
        {!query.data ? (
          <Load error={query.error} />
        ) : history ? (
          <Movements rows={rows as Movement[]} />
        ) : !rows.length ? (
          <Empty>Registra una variante para asignar existencias.</Empty>
        ) : (
          <div className="scroll">
            <table>
              <thead>
                <tr>
                  {["Código", ...columns, "Acciones"].map((k) => (
                    <th key={k}>{k}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {(rows as Stock[]).map((r) => (
                  <tr key={r.codigo}>
                    <td>
                      <Link className="textlink" to={"/products/" + r.codigo}>
                        {r.codigo}
                      </Link>
                    </td>
                    {columns.map((k) => (
                      <td key={k}>
                        {
                          (
                            {
                              Marca: r.marca,
                              Modelo: r.modelo,
                              Color: r.color,
                              Talla: r.talla,
                              Stock: r.balance,
                              "Costo unitario":
                                r.cost == null
                                  ? "—"
                                  : money(String(r.cost / 100)),
                              "Costo total":
                                r.investment == null
                                  ? "—"
                                  : money(r.investment),
                              "Venta potencial": money(r.potential),
                            } as Record<string, string | number>
                          )[k]
                        }
                      </td>
                    ))}
                    <td>
                      <div className="actions">
                        <button
                          disabled={!r.active}
                          onClick={() => move(r.codigo)}
                        >
                          Mover
                        </button>
                        <Link
                          className="textlink"
                          to={"/inventory/movements?code=" + r.codigo}
                        >
                          Kardex
                        </Link>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
        <Pager
          page={page}
          next={rows.length === 25}
          set={(n) => set({ page: String(n), code: filter })}
        />
      </section>
      {code !== null && (
        <Move
          initial={initial}
          code={code}
          close={() => {
            kind("INITIAL_STOCK");
            move(null);
          }}
        />
      )}
    </>
  );
}
