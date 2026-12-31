import { brand } from "../../brand";
import { useState, useRef } from "react";
import {
  Link,
  useNavigate,
  useParams,
  useSearchParams,
} from "react-router-dom";
import { ScanBarcode, FileUp, Plus, Trash2 } from "lucide-react";
import {
  request,
  useSave,
  useRead,
  notify,
  money,
  type Product,
  type Page,
} from "../../api";
import {
  Heading,
  Empty,
  ErrorBox,
  Load,
  Pager,
  Modal,
} from "../../components/ui";
export const pen = (n: number | null | undefined) =>
  n == null ? "Sin datos" : money(String(n / 100));
const states = {
  DRAFT: "Borrador",
  CONFIRMED: "Confirmada",
  PARTIALLY_RETURNED: "Devolución parcial",
  RETURNED: "Devuelta",
  CANCELLED: "Anulada",
};
const payments = {
  UNKNOWN: "Desconocido",
  UNPAID: "Pendiente",
  PAID: "Pagado",
  PARTIAL: "Parcial",
};
type Sale = {
  method?: string;
  customer?: string;
  cancel_reason?: string;
  id: string;
  document: string;
  doc_type: string;
  branch: string;
  issued: string;
  total: number;
  refunded: number;
  paid: number | null;
  balance: number | null;
  source: string;
  status: keyof typeof states;
  payment_status: keyof typeof payments;
  items: {
    code: string;
    brand: string;
    model: string;
    quantity: number;
    returned: number;
    net: number;
    refund: number;
  }[];
  returns: {
    reason?: string;
    code: string;
    quantity: number;
    created: string;
    restock: boolean;
  }[];
};
const source = (s: string) => (s === "OPERATIONAL" ? "Operativa" : "Histórica");
export function Sales() {
  const [params, set] = useSearchParams();
  const download = useSave(
    () =>
      request<Blob>(
        "/sales?export=true&" + params,
        undefined,
        "GET",
        undefined,
        true,
      ),
    (blob) => {
      const a = document.createElement("a");
      a.href = URL.createObjectURL(blob);
      a.download = "ventas.xlsx";
      a.click();
      setTimeout(() => URL.revokeObjectURL(a.href), 10000);
    },
  );
  const { data, error } = useRead<Sale[]>("/sales?" + params);
  const page = Number(params.get("page") || 1);
  function change(k: string, v: string) {
    const next = new URLSearchParams(params);
    next.delete("page");
    if (v) next.set(k, v);
    else next.delete(k);
    set(next, { replace: true });
  }
  return (
    <>
      <Heading
        title="Ventas"
        sub="Registro interno de operaciones y reportes históricos."
      >
        <button
          disabled={download.isPending}
          onClick={() => download.mutate(undefined)}
        >
          Exportar ventas
        </button>
        <ErrorBox error={download.error} />
        <Link className="btn" to="/sales/import">
          <FileUp />
          Importar reporte
        </Link>
        <Link className="btn primary" to="/sales/new">
          <Plus />
          Nueva venta
        </Link>
      </Heading>
      <section className="panel">
        <div className="actions mb-4">
          <select
            aria-label="Origen"
            value={params.get("source") || ""}
            onChange={(e) => change("source", e.target.value)}
          >
            <option value="">Todos los orígenes</option>
            <option value="OPERATIONAL">Operativa</option>
            <option value="HISTORICAL">Histórica</option>
          </select>
          <select
            aria-label="Estado"
            value={params.get("status") || ""}
            onChange={(e) => change("status", e.target.value)}
          >
            <option value="">Todos los estados</option>
            {Object.entries(states).map(([k, v]) => (
              <option value={k} key={k}>
                {v}
              </option>
            ))}
          </select>
          {Object.entries({
            branch: "Sucursal",
            brand: "Marca",
            model: "Modelo",
            category: "Categoría",
            since: "Desde",
            until: "Hasta",
          }).map(([k, v]) => (
            <label key={k}>
              {v}
              <input
                className="w-36"
                type={["since", "until"].includes(k) ? "date" : "text"}
                value={params.get(k) || ""}
                onChange={(e) => change(k, e.target.value)}
              />
            </label>
          ))}
        </div>
        {!data ? (
          <Load error={error} />
        ) : !data.length ? (
          <Empty>Sin ventas para estos filtros.</Empty>
        ) : (
          <div className="scroll">
            <table>
              <thead>
                <tr>
                  {[
                    "Documento",
                    "Emisión",
                    "Sucursal",
                    "Origen",
                    "Estado",
                    "Total original",
                    "Cobrado",
                    "Saldo original",
                  ].map((h) => (
                    <th key={h}>{h}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {data.map((s) => (
                  <tr key={s.id}>
                    <td>
                      <Link className="textlink" to={"/sales/" + s.id}>
                        {s.document}
                      </Link>
                    </td>
                    <td>{s.issued}</td>
                    <td>{s.branch}</td>
                    <td>{source(s.source)}</td>
                    <td>
                      <span
                        className={
                          "badge " + (s.status === "CONFIRMED" ? "" : "off")
                        }
                      >
                        {states[s.status]}
                      </span>
                    </td>
                    <td>{pen(s.total)}</td>
                    <td>{pen(s.paid)}</td>
                    <td>{pen(s.balance)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
        <Pager
          page={page}
          next={data?.length === 25}
          set={(n) => change("page", String(n))}
        />
      </section>
    </>
  );
}
type Entry = {
  code: string;
  name: string;
  quantity: number;
  price: string;
  discount: string;
  cost: string;
  supplier: string;
  material: string;
};
export function NewSale() {
  const [q, set] = useState("");
  const [problem, show] = useState("");
  const [items, update] = useState<Entry[]>([]);
  const [tax, setTax] = useState("");
  const cents = (n: string) =>
    /^\d{1,10}([.,]\d{1,2})?$/.test(n)
      ? Number(
          n.replace(",", ".").split(".")[0] +
            (n.split(/[.,]/)[1] || "").padEnd(2, "0"),
        )
      : NaN;
  const subtotal = items.reduce((n, i) => n + cents(i.price) * i.quantity, 0);
  const discounts = items.reduce((n, i) => n + cents(i.discount), 0);
  const total = subtotal - discounts + cents(tax);
  const amount = (v: number) =>
    Number.isSafeInteger(v) && v >= 0 ? pen(v) : "—";
  const { data, error } = useRead<Page>(
    "/products?page_size=6&q=" + encodeURIComponent(q),
  );
  const nav = useNavigate();
  const save = useSave(
    (body: object) => request<Sale>("/sales", body),
    (r) => nav("/sales/" + r.id),
  );
  function add(p: Product) {
    if (!p.active) {
      show("Variante desactivada");
      return;
    }
    update((old) =>
      old.some((i) => i.code === p.codigo)
        ? old.map((i) =>
            i.code === p.codigo ? { ...i, quantity: i.quantity + 1 } : i,
          )
        : [
            ...old,
            {
              code: p.codigo,
              name: [p.marca, p.modelo, p.color, p.talla].join(" "),
              quantity: 1,
              price: p.precio,
              discount: "0",
              cost: "",
              supplier: "",
              material: "",
            },
          ],
    );
    set("");
    show("");
  }
  async function scan() {
    try {
      add(await request<Product>("/products/" + encodeURIComponent(q.trim())));
    } catch {
      show("Verifica el código y la conexión.");
    }
  }
  return (
    <>
      <Heading
        title="Nueva venta"
        sub="Documento interno en soles. La salida se realiza al confirmar."
      >
        <Link className="btn" to="/sales">
          Volver a ventas
        </Link>
      </Heading>
      <section className="panel mb-5">
        <h2>Buscar variante</h2>
        <form
          className="actions my-4"
          onSubmit={(e) => {
            e.preventDefault();
            void scan();
          }}
        >
          <ScanBarcode />
          <input
            autoFocus
            className="flex-1"
            aria-label="Escanear o buscar"
            placeholder="Escanea el código o escribe una marca o modelo"
            value={q}
            onChange={(e) => set(e.target.value)}
          />
          <button disabled={!q}>Agregar código</button>
        </form>
        {problem && <p role="alert">{problem}</p>}
        <ErrorBox error={error} />
        <div className="actions">
          {data?.items.map((p) => (
            <button key={p.codigo} onClick={() => add(p)}>
              <Plus />
              {p.codigo} · {p.marca} {p.modelo} {p.color} {p.talla}
            </button>
          ))}
        </div>
      </section>
      <form
        className="panel"
        onSubmit={(e) => {
          e.preventDefault();
          save.mutate({
            ...Object.fromEntries(new FormData(e.currentTarget)),
            items: items.map((i) => ({
              code: i.code,
              price: i.price,
              quantity: i.quantity,
              discount: i.discount,
              cost: i.cost,
              material: i.material,
              supplier: i.supplier,
            })),
          });
        }}
      >
        <h2>Documento y cobro</h2>
        <div className="invoice-grid">
          <label>
            Método de pago
            <select name="method">
              <option value="">Sin informar</option>
              {[
                "Efectivo",
                "Yape",
                "Plin",
                "Tarjeta",
                "Transferencia",
                "Mixto",
              ].map((m) => (
                <option key={m}>{m}</option>
              ))}
            </select>
          </label>
          <label>
            Cliente opcional · alias
            <input name="customer" maxLength={160} />
          </label>
        </div>
        <p>
          Subtotal {amount(subtotal)} · Descuento {amount(discounts)} · Total{" "}
          {amount(total)}
        </p>
        <p>
          Verifica los precios sin impuestos. Ingresa el impuesto total por
          separado. Deja vacío lo desconocido.
        </p>
        <div className="invoice-grid">
          {Object.entries({
            document: "Número de documento",
            doc_type: "Tipo",
            issued: "Fecha de emisión",
            branch: "Sucursal",
            external_ref: "Referencia externa",
            tax: "Impuesto total",
            paid: "Cobrado",
          }).map(([k, v]) => (
            <label key={k}>
              {v}
              <input
                name={k}
                onChange={(e) => {
                  if (k === "tax") setTax(e.target.value);
                }}
                type={k === "issued" ? "date" : "text"}
                defaultValue={
                  k === "branch"
                    ? brand.branch
                    : k === "doc_type"
                      ? "INTERNO"
                      : k === "issued"
                        ? new Intl.DateTimeFormat("sv-SE", {
                            timeZone: "America/Lima",
                          }).format(new Date())
                        : ""
                }
                required={!["paid", "external_ref"].includes(k)}
              />
            </label>
          ))}
        </div>
        {items.map((i) => (
          <div className="sale-line" key={i.code}>
            <div className="actions justify-between">
              <strong>
                {i.name} · {i.code}
              </strong>
              <button
                type="button"
                aria-label="Quitar"
                onClick={() => update(items.filter((x) => x !== i))}
              >
                <Trash2 />
              </button>
            </div>
            <div className="invoice-grid">
              {Object.entries({
                quantity: "Unidades",
                price: "Precio unitario",
                discount: "Descuento de línea",
                cost: "Costo histórico unitario",
                supplier: "Proveedor de origen",
                material: "Material",
              }).map(([k, v]) => (
                <label key={k}>
                  {v}
                  <input
                    type={k === "quantity" ? "number" : "text"}
                    min={1}
                    required={["price", "quantity"].includes(k)}
                    value={i[k as keyof Entry]}
                    onChange={(e) =>
                      update(
                        items.map((x) =>
                          x === i
                            ? {
                                ...x,
                                [k]:
                                  k === "quantity"
                                    ? Number(e.target.value)
                                    : e.target.value,
                              }
                            : x,
                        ),
                      )
                    }
                  />
                </label>
              ))}
            </div>
          </div>
        ))}
        <ErrorBox error={save.error} />
        <button className="primary" disabled={!items.length || save.isPending}>
          Guardar borrador
        </button>
      </form>
    </>
  );
}
export function SaleDetail() {
  const { id } = useParams();
  const path = "/sales/" + id;
  const { data: s, error } = useRead<Sale>(path);
  const [action, set] = useState("");
  const key = useRef("");
  const save = useSave(
    (body: object) => request(path + "/" + action, body),
    () => {
      set("");
      notify("Operación registrada");
    },
  );
  if (!s) return <Load error={error} />;
  const live = s.source === "OPERATIONAL";
  return (
    <>
      <Heading
        title={s.doc_type + " · " + s.document}
        sub={[s.issued, s.branch, source(s.source), states[s.status]].join(
          " · ",
        )}
      >
        <Link className="btn" to="/sales">
          Ver ventas
        </Link>
        {live && ["CONFIRMED", "DRAFT"].includes(s.status) && (
          <button onClick={() => set("cancel")}>Anular venta</button>
        )}
        {live && s.status === "DRAFT" && (
          <button className="primary" onClick={() => set("confirm")}>
            Confirmar venta
          </button>
        )}
        {live && ["CONFIRMED", "PARTIALLY_RETURNED"].includes(s.status) && (
          <button
            className="primary"
            onClick={() => {
              key.current = crypto.randomUUID();
              set("returns");
            }}
          >
            Registrar devolución
          </button>
        )}
      </Heading>
      <section className="panel">
        <h2>
          {s.status === "CANCELLED" ? "Anulada" : pen(s.total - s.refunded)} ·{" "}
          {payments[s.payment_status]}
        </h2>
        <p>
          {s.method || "Método sin informar"} · {s.customer} {s.cancel_reason} ·
          Total original {pen(s.total)} · Cobrado {pen(s.paid)} · Saldo original{" "}
          {pen(s.balance)} · Revertido {pen(s.refunded)}
        </p>
        {!s.items.length ? (
          <Empty>Documento agregado sin líneas de producto.</Empty>
        ) : (
          <div className="scroll mt-5">
            <table>
              <thead>
                <tr>
                  {[
                    "Código",
                    "Producto",
                    "Vendidas",
                    "Devueltas",
                    "Neto de línea",
                  ].map((k) => (
                    <th key={k}>{k}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {s.items.map((i) => (
                  <tr key={i.code}>
                    <td>{i.code}</td>
                    <td>
                      {i.brand} {i.model}
                    </td>
                    <td>{i.quantity}</td>
                    <td>{i.returned}</td>
                    <td>{pen(i.net - i.refund)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
        {s.returns.map((r, i) => (
          <p key={i}>
            {r.created} · {r.reason} · {r.code} · {r.quantity} unidades ·{" "}
            {r.restock ? "Reintegradas" : "Sin reintegro físico"}
          </p>
        ))}
      </section>
      {action && (
        <Modal
          close={() => set("")}
          title={
            action === "returns"
              ? "Devolución"
              : action === "cancel"
                ? "Anular documento"
                : "Confirmar salida"
          }
        >
          <form
            onSubmit={(e) => {
              e.preventDefault();
              const fd = new FormData(e.currentTarget);
              save.mutate(
                action === "returns"
                  ? {
                      key: key.current,
                      reason: fd.get("reason"),
                      items: s.items
                        .map((i) => ({
                          code: i.code,
                          quantity: Number(fd.get(i.code)),
                          restock: fd.has("ok" + i.code),
                        }))
                        .filter((i) => i.quantity > 0),
                    }
                  : action === "cancel"
                    ? { reason: fd.get("reason") }
                    : {},
              );
            }}
          >
            {action !== "confirm" && (
              <label>
                Motivo
                <input required name="reason" maxLength={160} />
              </label>
            )}
            {action === "returns" ? (
              s.items
                .filter((i) => i.returned < i.quantity)
                .map((i) => (
                  <div key={i.code} className="mb-4">
                    <label>
                      Unidades de {i.code}
                      <input
                        name={i.code}
                        type="number"
                        min={0}
                        max={i.quantity - i.returned}
                        defaultValue={0}
                      />
                    </label>
                    <label className="actions">
                      <input name={"ok" + i.code} type="checkbox" />
                      Aptas para reventa
                    </label>
                  </div>
                ))
            ) : (
              <p>
                {action === "confirm"
                  ? "Se descontarán las unidades del inventario."
                  : s.status === "DRAFT"
                    ? "Se cerrará este borrador."
                    : "Se reintegrarán todas las unidades. Para productos dañados usa devolución."}
              </p>
            )}
            <ErrorBox error={save.error} />
            <button className="primary mt-4" disabled={save.isPending}>
              Confirmar operación
            </button>
          </form>
        </Modal>
      )}
    </>
  );
}
