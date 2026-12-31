import { useState } from "react";
import {
  Link,
  useNavigate,
  useParams,
  useSearchParams,
} from "react-router-dom";
import { useMutation } from "@tanstack/react-query";
import { Plus, FileUp, Tags, Truck } from "lucide-react";
import {
  money,
  request,
  useRead,
  useSave,
  notify,
  type Copies,
} from "../../api";
import {
  Heading,
  Empty,
  Pager,
  Load,
  Modal,
  ErrorBox,
} from "../../components/ui";
import { SupplierForm, SupplierSelect } from "./suppliers";
import {
  statuses,
  headerFields,
  type Order,
  type Supplier,
  type Summary,
} from "./types";
import { PurchaseEditor } from "./editor";

export function Suppliers() {
  const [page, setPage] = useState(1);
  const [q, set] = useState("");
  const [seed, edit] = useState<Partial<Supplier> | null>(null);
  const { data, error } = useRead<Supplier[]>(
    "/suppliers?page=" + page + "&q=" + encodeURIComponent(q),
  );
  return (
    <>
      <Heading title="Proveedores" sub="Directorio de empresas emisoras.">
        <button className="primary" onClick={() => edit({})}>
          <Plus />
          Nuevo proveedor
        </button>
      </Heading>
      <section className="panel">
        <input
          placeholder="RUC o razón social"
          aria-label="Buscar proveedor"
          className="mb-5"
          value={q}
          onChange={(e) => {
            set(e.target.value);
            setPage(1);
          }}
        />
        {!data ? (
          <Load error={error} />
        ) : !data.length ? (
          <Empty>Sin proveedores para mostrar.</Empty>
        ) : (
          <div className="scroll">
            <table>
              <thead>
                <tr>
                  {[
                    "RUC",
                    "Razón social",
                    "Nombre comercial",
                    "Contacto",
                    "Estado",
                    "Acciones",
                  ].map((h) => (
                    <th key={h}>{h}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {data.map((s) => (
                  <tr key={s.id}>
                    <td>{s.ruc}</td>
                    <td>{s.name}</td>
                    <td>{s.trade_name}</td>
                    <td>{s.contact}</td>
                    <td>{s.active ? "Activo" : "Inactivo"}</td>
                    <td>
                      <button onClick={() => edit(s)}>Editar</button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
        <Pager page={page} set={setPage} next={data?.length === 25} />
      </section>
      {seed && (
        <SupplierForm
          seed={seed}
          close={() => edit(null)}
          done={() => setPage(1)}
        />
      )}
    </>
  );
}
export function Orders({ rows }: { rows: Summary[] }) {
  return rows.length ? (
    <div className="scroll">
      <table>
        <thead>
          <tr>
            {[
              "Comprobante",
              "Emisión",
              "Proveedor",
              "Unidades",
              "Total",
              "Estado",
            ].map((k) => (
              <th key={k}>{k}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((r) => (
            <tr key={r.id}>
              <td>
                <Link className="textlink" to={"/purchases/" + r.id}>
                  {r.series}-{r.number}
                </Link>
              </td>
              <td>{r.issued}</td>
              <td>{r.supplier}</td>
              <td>{r.units}</td>
              <td>{money(r.total)}</td>
              <td>
                <span
                  className={
                    "badge " +
                    (r.status === "CONFIRMED"
                      ? ""
                      : r.status === "CANCELLED"
                        ? "off"
                        : "amber")
                  }
                >
                  {statuses[r.status]}
                </span>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  ) : (
    <Empty>Sin compras para mostrar.</Empty>
  );
}
export function PurchaseList() {
  const [params, set] = useSearchParams();
  const page = Number(params.get("page")) || 1;
  function change(key: string, value: string) {
    const next = new URLSearchParams(params);
    if (key !== "page") next.delete("page");
    if (value) next.set(key, value);
    else next.delete(key);
    set(next);
  }
  const { data, error } = useRead<Summary[]>("/purchases?" + params);
  return (
    <>
      <Heading
        title="Compras"
        sub="Revisa comprobantes, concilia variantes y registra las entradas."
      >
        <Link className="btn" to="/suppliers">
          <Truck />
          Proveedores
        </Link>
        <Link className="btn" to="/purchases/new">
          <Plus />
          Compra manual
        </Link>
        <Link className="btn primary" to="/purchases/import">
          <FileUp />
          Importar factura
        </Link>
      </Heading>
      <section className="panel">
        <div className="actions mb-5">
          <SupplierSelect
            value={params.get("supplier_id") || ""}
            onChange={(v) => change("supplier_id", v)}
          />
          <select
            aria-label="Estado"
            value={params.get("status") || ""}
            onChange={(e) => change("status", e.target.value)}
          >
            <option value="">Todos los estados</option>
            {Object.entries(statuses).map(([k, v]) => (
              <option value={k} key={k}>
                {v}
              </option>
            ))}
          </select>
          {["since", "until"].map((k, i) => (
            <label key={k}>
              {i ? "Hasta" : "Desde"}
              <input
                type="date"
                value={params.get(k) || ""}
                onChange={(e) => change(k, e.target.value)}
              />
            </label>
          ))}
        </div>
        {data ? <Orders rows={data} /> : <Load error={error} />}
        <Pager
          page={page}
          next={data?.length === 25}
          set={(n) => change("page", String(n))}
        />
      </section>
    </>
  );
}
export function PurchaseDetail() {
  const { id } = useParams();
  const path = "/purchases/" + id;
  const { data: d, error } = useRead<Order>(path);
  const [edit, set] = useState(false);
  const [modal, show] = useState("");
  const nav = useNavigate();
  const save = useSave(
    (action: string) =>
      request<Order>(path + "/" + action, {
        version: d?.version,
        reviewed: true,
      }),
    () => {
      show("");
      notify("Compra actualizada");
    },
  );
  const labels = useMutation({
    mutationFn: () => request<{ copies: Copies }>(path + "/labels", {}, "POST"),
    onSuccess: (state) => nav("/labels", { state }),
  });
  if (!d) return <Load error={error} />;
  if (edit) return <PurchaseEditor current={d} finish={() => set(false)} />;
  const active = d.status === "CONFIRMED";
  const pending = !active && d.status !== "CANCELLED";
  return (
    <>
      <Heading
        title={d.series + "-" + d.number}
        sub={d.supplier.name + " · " + statuses[d.status] + " · " + d.source}
      >
        <Link to="/purchases" className="btn">
          Todas las compras
        </Link>
        {d.status !== "CANCELLED" && (
          <button onClick={() => show("cancel")}>Anular</button>
        )}
        {pending && (
          <>
            <button onClick={() => set(true)}>Editar revisión</button>
            <button className="primary" onClick={() => show("confirm")}>
              Confirmar compra
            </button>
          </>
        )}
        {active && (
          <button className="primary" onClick={() => labels.mutate()}>
            <Tags />
            Preparar etiquetas
          </button>
        )}
      </Heading>
      <ErrorBox error={labels.error} />
      <section className="panel mb-5">
        <h2>
          {d.items.reduce((n, i) => n + i.quantity, 0)} unidades ·{" "}
          {money(d.total)}
        </h2>
        <dl className="invoice-grid">
          {(Object.keys(headerFields) as (keyof typeof headerFields)[]).map(
            (k) => (
              <div key={k}>
                <dt>{headerFields[k]}</dt>
                <dd>
                  {["discount", "subtotal", "tax", "total"].includes(k)
                    ? money(d[k])
                    : d[k] || "—"}
                </dd>
              </div>
            ),
          )}
        </dl>
        {d.trace && (
          <details>
            <summary>Extracción original</summary>
            <pre className="whitespace-pre-wrap wrap-anywhere text-xs">
              {d.trace}
            </pre>
          </details>
        )}
      </section>
      <section className="panel">
        <h2 className="mb-4">Distribución por variante</h2>
        <div className="scroll">
          <table>
            <thead>
              <tr>
                {[
                  "Línea",
                  "Referencia",
                  "Descripción",
                  "Unidades",
                  "Costo",
                  "Base",
                  "Distribución",
                ].map((h) => (
                  <th key={h}>{h}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {d.items.map((r, i) => (
                <tr key={i}>
                  <td>{i + 1}</td>
                  <td>{r.sku}</td>
                  <td>
                    {r.brand} {r.model} {r.color} {r.size}
                    <small>{r.description}</small>
                  </td>
                  <td>{r.quantity}</td>
                  <td>{r.cost}</td>
                  <td>{money(r.base)}</td>
                  <td>
                    {r.allocations
                      .map((a) => a.code + " × " + a.quantity)
                      .join(" · ") || "Pendiente"}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
      {modal && (
        <Modal
          title={modal === "confirm" ? "Confirmar entrada" : "Anular compra"}
          close={() => show("")}
        >
          <p>
            {modal === "confirm"
              ? "Declaro que verifiqué el documento original, importes y variantes. Se registrarán las entradas en inventario."
              : active
                ? "Esta acción descontará las unidades de la compra."
                : "Se cerrará este borrador."}
          </p>
          <ErrorBox error={save.error} />
          <button
            disabled={save.isPending}
            className="primary mt-4"
            onClick={() => save.mutate(modal)}
          >
            {modal === "confirm"
              ? "Verifiqué los datos y confirmo"
              : "Confirmar anulación"}
          </button>
        </Modal>
      )}
    </>
  );
}
