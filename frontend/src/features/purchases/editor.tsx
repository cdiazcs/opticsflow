import { useState } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { useMutation } from "@tanstack/react-query";
import { ArrowRight, FileUp, Plus, Trash2, X } from "lucide-react";
import { request, useRead, useSave, money, type Page } from "../../api";
import { Heading, ErrorBox } from "../../components/ui";
import { SupplierSelect } from "./suppliers";
import {
  line,
  draft,
  headerFields,
  itemFields,
  matches,
  type Extracted,
  type Order,
  type Line,
  type Match,
  type Draft,
  type Candidate,
} from "./types";

function Allocation({
  row,
  change,
  result,
}: {
  row: Line;
  change: (r: Line) => void;
  result: Match;
}) {
  const [q, set] = useState("");
  const { data, error } = useRead<Page>(
    "/products?page_size=6&q=" + encodeURIComponent(q),
  );
  const parts = row.allocations;
  const remaining = row.quantity - parts.reduce((n, a) => n + a.quantity, 0);
  function add(code: string) {
    change({
      ...row,
      allocations: [...parts, { code, quantity: Math.max(1, remaining) }],
    });
  }
  const option = (p: Candidate) => (
    <button
      key={p.codigo}
      disabled={parts.some((a) => a.code === p.codigo)}
      onClick={() => add(p.codigo)}
    >
      <Plus />
      {p.codigo} · {p.marca} {p.modelo} {p.color} {p.talla}
    </button>
  );
  return (
    <div className="panel mb-4">
      <div className="actions">
        <strong>
          {row.sku || row.brand} {row.model} {row.color} {row.size} ·{" "}
          {row.quantity} uds.
        </strong>
        <span
          className={
            "badge " + (result.status === "EXACT_MATCH" ? "" : "amber")
          }
        >
          {matches[result.status]}
        </span>
      </div>
      <p>{row.description}</p>
      <div className="actions my-3">{result.options.map(option)}</div>
      <details open={!result.options.length}>
        <summary>Buscar en el catálogo</summary>
        <div className="actions my-3">
          <input
            aria-label="Buscar variante"
            placeholder="Código, marca o modelo"
            value={q}
            onChange={(e) => set(e.target.value)}
          />
          <Link
            target="_blank"
            rel="noopener"
            className="textlink"
            to="/products/new"
          >
            Registrar variante en otra pestaña ↗
          </Link>
        </div>
        <ErrorBox error={error} />
        <div className="actions">{data?.items.map(option)}</div>
      </details>
      {parts.map((part, index) => (
        <div className="actions my-3" key={part.code}>
          <b>{part.code}</b>
          <input
            className="w-28"
            aria-label={"Unidades " + part.code}
            type="number"
            min="1"
            value={part.quantity || ""}
            onChange={(e) =>
              change({
                ...row,
                allocations: parts.map((a, i) =>
                  i === index ? { ...a, quantity: Number(e.target.value) } : a,
                ),
              })
            }
          />
          <button
            aria-label={"Quitar " + part.code}
            onClick={() =>
              change({
                ...row,
                allocations: parts.filter((_, i) => i !== index),
              })
            }
          >
            <X />
          </button>
        </div>
      ))}
      <span className={"badge " + (remaining ? "amber" : "")}>
        {remaining ? remaining + " por asignar" : "Distribución completa"}
      </span>
    </div>
  );
}
function Items({
  data,
  update,
}: {
  data: Draft;
  update: (items: Line[]) => void;
}) {
  return (
    <section className="panel my-5">
      <div className="actions justify-between">
        <h2>Líneas de compra</h2>
        <button onClick={() => update([...data.items, line()])}>
          <Plus />
          Agregar línea
        </button>
      </div>
      <p>
        Los descuentos de línea ya se descuentan de la base neta. Verifica la
        columna de impuestos.
      </p>
      <div className="scroll mt-4">
        <table>
          <thead>
            <tr>
              <th>N.º</th>
              {Object.values(itemFields).map((f) => (
                <th key={f}>{f}</th>
              ))}
              <th>Tipo de costo</th>
              <th>Omitir</th>
            </tr>
          </thead>
          <tbody>
            {data.items.map((item, i) => {
              function replace(next: Line) {
                update(data.items.map((r, j) => (i === j ? next : r)));
              }
              return (
                <tr key={i}>
                  <td>{i + 1}</td>
                  {(Object.keys(itemFields) as (keyof typeof itemFields)[]).map(
                    (k) => (
                      <td key={k}>
                        <input
                          className={k === "description" ? "w-52" : "w-32"}
                          aria-label={itemFields[k] + " " + (i + 1)}
                          type={k === "quantity" ? "number" : "text"}
                          value={item[k]}
                          onChange={(e) =>
                            replace({
                              ...item,
                              [k]:
                                k === "quantity"
                                  ? Number(e.target.value)
                                  : e.target.value,
                              allocations: [],
                            })
                          }
                        />
                      </td>
                    ),
                  )}
                  <td>
                    <select
                      aria-label={"Tipo de costo " + (i + 1)}
                      value={item.basis}
                      onChange={(e) =>
                        replace({
                          ...item,
                          basis: e.target.value as Line["basis"],
                        })
                      }
                    >
                      <option value="net">Sin impuestos</option>
                      <option value="gross">Incluye impuestos</option>
                    </select>
                  </td>
                  <td>
                    <button
                      aria-label={"Eliminar línea " + (i + 1)}
                      onClick={() =>
                        update(data.items.filter((_, j) => j !== i))
                      }
                    >
                      <Trash2 />
                    </button>
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </section>
  );
}
export function PurchaseEditor({
  upload = false,
  current,
  finish,
}: {
  upload?: boolean;
  current?: Order;
  finish?: () => void;
}) {
  const proposal:
    { code: string; quantity: number; cost: number | null }[] | undefined =
    useLocation().state?.proposal;
  const [data, set] = useState(() => {
    const d = draft(current);
    if (!current && !upload && proposal?.length) {
      d.items = proposal.map(({ code, quantity, cost }) =>
        line({
          internal: code,
          quantity,
          allocations: [{ code, quantity }],
          cost: cost == null ? "" : (cost / 100).toFixed(2),
          base: cost == null ? "" : ((cost * quantity) / 100).toFixed(2),
        }),
      );
    }
    return d;
  });
  const [stage, go] = useState(upload ? 0 : 2);
  const nav = useNavigate();
  const extract = useMutation({
    mutationFn: (file: File) => {
      const form = new FormData();
      form.append("file", file);
      return request<Extracted>("/invoices/preview", form);
    },
    onSuccess: (result) => {
      set({ ...draft(result), trace: JSON.stringify(result) });
      go(1);
    },
  });
  const reconcile = useMutation({
    mutationFn: () => request<Match[]>("/invoices/reconcile", data),
    onSuccess: () => go(3),
  });
  const validate = useMutation({
    mutationFn: () =>
      request<{ warnings: string[] }>("/invoices/validate", data),
    onSuccess: () => go(4),
  });
  const save = useSave(
    (review: boolean) =>
      request<Order>(
        current ? "/purchases/" + current.id : "/purchases",
        { ...data, status: review ? "PENDING_REVIEW" : "DRAFT" },
        current ? "PATCH" : "POST",
      ),
    (result) => {
      finish?.();
      nav("/purchases/" + result.id);
    },
  );
  const seed = current?.supplier || extract.data?.supplier;
  function submit(file?: File) {
    if (file && !extract.isPending) extract.mutate(file);
  }
  const busy = save.isPending || validate.isPending || reconcile.isPending;
  function update(items: Line[]) {
    set({ ...data, items });
  }
  return (
    <>
      <Heading
        title={
          current
            ? "Editar compra"
            : upload
              ? "Importar factura"
              : "Compra manual"
        }
        sub="El inventario cambia únicamente al confirmar la compra."
      >
        <Link className="btn" to="/purchases">
          Volver a compras
        </Link>
      </Heading>
      <ol className="steps">
        {[
          "Documento",
          "Extracción",
          "Revisión",
          "Conciliación",
          "Confirmación",
          "Etiquetas",
        ].map((label, i) => (
          <li className={"badge " + (stage === i ? "" : "off")} key={label}>
            {i + 1}. {label}
          </li>
        ))}
      </ol>
      {stage === 0 ? (
        <section className="panel">
          <label
            className="dropzone"
            onDragOver={(e) => e.preventDefault()}
            onDrop={(e) => {
              e.preventDefault();
              submit(e.dataTransfer.files[0]);
            }}
          >
            <FileUp />
            <h2>
              {extract.isPending
                ? "Leyendo documento…"
                : "Arrastra una factura o elige un archivo"}
            </h2>
            <p>XML UBL preferido · PDF · JPG · PNG · WEBP · Hasta 10 MB</p>
            <input
              aria-label="Archivo de factura"
              type="file"
              accept=".pdf,.xml,.jpeg,.jpg,.png,.webp"
              disabled={extract.isPending}
              onChange={(e) => submit(e.target.files?.[0])}
            />
          </label>
          <p>
            Procesamiento local. El reconocimiento óptico requiere revisión.
            Esta lectura no certifica validez fiscal.
          </p>
          <ErrorBox error={extract.error} />
        </section>
      ) : (
        <>
          {extract.data && (
            <section className="panel mb-5">
              <h2>
                {data.source} · {seed?.name || "Emisor sin identificar"}{" "}
                {seed?.ruc}
              </h2>
              {extract.data.warnings.map((w) => (
                <p key={w}>{w}</p>
              ))}
              <details>
                <summary>Vista previa de la extracción</summary>
                {extract.data.pages?.map((p) => (
                  <div key={p.page}>
                    <b>
                      Página {p.page}{" "}
                      {p.confidence != null
                        ? " · Confianza OCR media " + p.confidence + " / 100"
                        : ""}
                    </b>
                    <pre className="whitespace-pre-wrap wrap-anywhere">
                      {p.text}
                    </pre>
                  </div>
                )) || (
                  <pre className="whitespace-pre-wrap wrap-anywhere">
                    {JSON.stringify(extract.data, null, 2)}
                  </pre>
                )}
              </details>
            </section>
          )}
          {stage <= 2 && (
            <>
              <section className="panel">
                <h2 className="mb-4">Proveedor y comprobante</h2>
                <SupplierSelect
                  create
                  seed={seed}
                  value={data.supplier_id}
                  onChange={(supplier_id) => set({ ...data, supplier_id })}
                />
                <div className="invoice-grid">
                  {(
                    Object.keys(headerFields) as (keyof typeof headerFields)[]
                  ).map((k) => (
                    <label key={k}>
                      {headerFields[k]}
                      <input
                        type={["issued", "due"].includes(k) ? "date" : "text"}
                        value={data[k]}
                        onChange={(e) => set({ ...data, [k]: e.target.value })}
                      />
                    </label>
                  ))}
                </div>
              </section>
              <Items data={data} update={update} />
            </>
          )}
          {stage === 3 &&
            reconcile.data &&
            data.items.map((item, i) => (
              <Allocation
                key={i}
                row={item}
                result={reconcile.data[i]}
                change={(row) =>
                  update(data.items.map((r, j) => (i === j ? row : r)))
                }
              />
            ))}
          {stage === 4 && (
            <section className="panel mb-5">
              <h2>
                {data.series}-{data.number} ·{" "}
                {money(data.total.replace(",", "."))}
              </h2>
              <p>
                {data.items.length} líneas ·{" "}
                {data.items.reduce((n, r) => n + r.quantity, 0)} unidades.
                Guarda la revisión para comprobar el detalle y confirmar la
                entrada.
              </p>
              {validate.data?.warnings.map((w) => (
                <p className="warn" key={w}>
                  {w}
                </p>
              ))}
            </section>
          )}
          <ErrorBox error={save.error || reconcile.error || validate.error} />
          <div className="actions justify-end">
            {stage > 2 && (
              <button
                disabled={busy}
                onClick={() => {
                  validate.reset();
                  reconcile.reset();
                  go(2);
                }}
              >
                Revisar líneas
              </button>
            )}
            {stage < 4 && (
              <button
                disabled={busy || !data.supplier_id}
                onClick={() => save.mutate(false)}
              >
                Guardar borrador
              </button>
            )}
            {stage === 1 ? (
              <button className="primary" onClick={() => go(2)}>
                Revisar datos
              </button>
            ) : stage === 2 ? (
              <button
                className="primary"
                disabled={busy || !data.supplier_id}
                onClick={() => reconcile.mutate()}
              >
                Conciliar variantes
                <ArrowRight />
              </button>
            ) : stage === 3 ? (
              <button
                className="primary"
                disabled={busy}
                onClick={() => validate.mutate()}
              >
                Validar distribución
              </button>
            ) : (
              <button
                className="primary"
                disabled={busy}
                onClick={() => save.mutate(true)}
              >
                Guardar revisión
              </button>
            )}
          </div>
        </>
      )}
    </>
  );
}
