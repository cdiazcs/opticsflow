import { useState } from "react";
import { Link } from "react-router-dom";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { money, request, useRead } from "../../api";
import { Heading, ErrorBox, Pager, Modal } from "../../components/ui";
const labels: Record<string, string> = {
  customer: "Cliente",
  series: "Serie",
  line: "Línea",
  period: "Periodo",
  documents: "Documentos",
  issued: "Fecha",
  method: "Método de pago",
  branch: "Sucursal",
  doc_type: "Tipo",
  document: "Documento",
  code: "Código",
  quantity: "Unidades",
  price: "Precio unitario",
  discount: "Descuento",
  tax: "Impuesto documento",
  currency: "Moneda",
  total: "Total documento",
  paid: "Cobrado documento",
  external_ref: "Referencia",
  cost: "Costo histórico",
  material: "Material",
  supplier: "Proveedor",
};
type Row = { row: number } & Record<string, string | number>;
type Preview = {
  sheets?: string[];
  header: number;
  columns: string[];
  rows: Row[];
  mapping: Record<string, number>;
};
type Result = {
  resolutions: Record<number, string>;
  differences: Record<number, unknown>;
  messages?: Record<number, string>;
  document_count: number | null;
  detected: number;
  partial: number;
  identified: number;
  without: number;
  covered: number;
  total: number;
  ticket: number | null;
  duplicates: number;
  documents: number;
  statuses: Record<number, string>;
  summary: Record<string, number>;
};
const names: Record<string, string> = {
  VALID: "Válida",
  DUPLICATE: "Duplicada",
  CONFLICT: "Conflicto",
  UNMATCHED: "Sin producto",
  UNDATED: "Sin fecha",
  INCOMPLETE: "Incompleta",
  ROTATION: "Rotación sin fecha",
  HISTORICAL: "Ventas históricas",
  MONTHLY: "Resumen histórico mensual",
  OPERATIONAL: "Ventas operativas",
};
export function SalesImport() {
  const [policy, resolve] = useState("skip");
  const [decisions, decide] = useState<Record<string, string>>({});
  const [file, choose] = useState<File>();
  const [sheets, list] = useState<string[]>([]);
  const [sheet, select] = useState("");
  const [preview, view] = useState<Preview>();
  const [mode, set] = useState("HISTORICAL");

  const [pricing, price] = useState("INCLUDED");
  const [branch, site] = useState("La Molina");
  const [extra, expand] = useState(false);
  const [customers, include] = useState(false);
  const historical = mode === "HISTORICAL";
  const monthly = mode === "MONTHLY";
  const [historyPage, turn] = useState(1);
  const [page, paginate] = useState(1);
  const [modal, show] = useState(false);
  const cache = useQueryClient();
  const history = useRead<
    {
      id: string;
      mode: string;
      reversed_at?: string;
      created: string;
      rotation: { code: string; quantity: number }[];
      summary: Record<string, number>;
    }[]
  >("/sales/import/history?page=" + historyPage);
  const download = useMutation({
    mutationFn: async (m: string) => {
      const blob = await request<Blob>(
        "/sales/import/template/" + m,
        undefined,
        "GET",
        undefined,
        true,
      );
      const link = document.createElement("a");
      link.href = URL.createObjectURL(blob);
      link.download = "Ventas-" + m + ".xlsx";
      link.click();
      setTimeout(() => URL.revokeObjectURL(link.href), 1000);
    },
  });
  const reverse = useMutation({
    mutationFn: (id: string) => request("/sales/import/" + id + "/reverse", {}),
    onSuccess: () => {
      validate.reset();
      void cache.invalidateQueries();
    },
  });
  const recover = useMutation({
    mutationFn: ({ id }: { id: string; mode: string }) =>
      request<{ rows: Row[]; pricing: string }>(
        "/sales/import/" + id + "/rows",
      ),
    onSuccess: (res, h) => {
      set(h.mode);
      price(res.pricing || "INCLUDED");
      choose(undefined);
      list([]);
      paginate(1);
      validate.reset();
      view({ rows: res.rows, header: 1, columns: [], mapping: {} });
      window.scrollTo(0, 0);
    },
  });
  const validate = useMutation({
    mutationFn: (confirm: boolean) =>
      request<Result>("/sales/import/" + (confirm ? "confirm" : "validate"), {
        pricing,
        branch,
        currency: "PEN",
        mode,
        authorize_stock: confirm && mode === "OPERATIONAL",
        rows: preview?.rows,
        on_conflict: policy,
        decisions,
      }),
    onSuccess: (_, confirmed) => {
      show(false);
      if (confirmed) void cache.invalidateQueries();
    },
    onError: () => show(false),
  });
  const read = useMutation({
    mutationFn: ({
      f,
      s,
      m,
      h,
    }: {
      f: File;
      s?: string;
      m?: object;
      h?: number;
    }) => {
      const form = new FormData();
      form.append("file", f);
      form.append("customers", String(customers));
      if (s) form.append("sheet", s);
      if (m) form.append("mapping", JSON.stringify(m));
      if (h) form.append("header", String(h));
      return request<Preview>("/sales/import/preview", form);
    },
    onSuccess: (r) => {
      if (r.sheets) list(r.sheets);
      else view(r);
      paginate(1);
      validate.reset();
    },
  });
  const result = validate.data;
  const ok =
    result &&
    Object.keys(result.summary).every((k) =>
      mode === "ROTATION"
        ? k === "UNDATED"
        : ["VALID", "DUPLICATE"].includes(k),
    );
  const done = validate.isSuccess && validate.variables;
  const fields = monthly
    ? ["period", "total", "documents", "branch"]
    : mode === "ROTATION"
      ? ["code", "quantity"]
      : Object.keys(labels).filter(
          (k) =>
            !["period", "documents"].includes(k) &&
            (historical || k !== "customer"),
        );
  const amount =
    preview?.rows.some((r) => r.price) && !preview.rows.some((r) => r.total)
      ? "price"
      : "total";
  const visible =
    historical && !extra
      ? ["issued", "document", "customer", "code", "quantity", amount, "method"]
      : fields;
  const format = (n: number) => money(String(n / 100));
  return (
    <>
      <Heading
        title="Importar ventas"
        sub="Carga una hoja XLS, XLSX o CSV. Selecciona únicamente columnas comerciales."
      >
        <Link className="btn" to="/sales">
          Ver ventas
        </Link>
      </Heading>
      <section className="panel">
        <label>
          Decisión general
          <select
            value={policy}
            onChange={(e) => {
              resolve(e.target.value);
              decide({});
              validate.reset();
            }}
          >
            <option value="skip">
              Importar nuevos y omitir duplicados o conflictos
            </option>
            <option value="update">Actualizar existentes</option>
            <option value="reimport">Reimportar eliminadas o anuladas</option>
          </select>
        </label>
        <fieldset disabled={read.isPending || validate.isPending}>
          <div className="actions">
            <label>
              Modalidad
              <select
                value={mode}
                onChange={(e) => {
                  set(e.target.value);
                  validate.reset();
                  view(undefined);
                  choose(undefined);
                  list([]);
                }}
              >
                {["HISTORICAL", "OPERATIONAL", "MONTHLY", "ROTATION"].map(
                  (k) => (
                    <option key={k} value={k}>
                      {names[k]}
                    </option>
                  ),
                )}
              </select>
            </label>
            {(monthly || historical) && (
              <>
                <label>
                  Sucursal del lote
                  <input
                    value={branch}
                    onChange={(e) => {
                      site(e.target.value);
                      validate.reset();
                    }}
                  />
                </label>
                <label>
                  Moneda
                  <select>
                    <option>PEN</option>
                  </select>
                </label>
              </>
            )}
            {historical && (
              <label>
                PRECIO_UNITARIO
                <select
                  value={pricing}
                  onChange={(e) => {
                    price(e.target.value);
                    validate.reset();
                  }}
                >
                  <option value="FINAL">Importe final de venta</option>
                  <option value="INCLUDED">
                    Precio unitario con impuestos incluidos
                  </option>
                  <option value="EXCLUDED">
                    Precio unitario sin impuestos
                  </option>
                </select>
              </label>
            )}
          </div>
          {(monthly || historical) && (
            <p className="history-notice">
              Esta importación histórica actualizará los reportes comerciales
              sin modificar las existencias actuales.
            </p>
          )}
          {historical && (
            <label>
              <input
                type="checkbox"
                checked={customers}
                onChange={(e) => {
                  include(e.target.checked);
                  view(undefined);
                  validate.reset();
                }}
              />{" "}
              Leer clientes de la hoja seleccionada
            </label>
          )}
          <div className="actions my-4">
            {Object.entries({
              HISTORICAL: "histórica simplificada",
              OPERATIONAL: "de ventas operativas",
              MONTHLY: "de resumen mensual",
            }).map(([k, v]) => (
              <button key={k} onClick={() => download.mutate(k)}>
                Descargar plantilla {v}
              </button>
            ))}
          </div>
          <ErrorBox error={download.error} />
        </fieldset>
        <div className="actions">
          <input
            type="file"
            key={mode}
            aria-label="Reporte de ventas"
            accept=".xls,.xlsx,.csv"
            disabled={read.isPending || validate.isPending}
            onChange={(e) => {
              const f = e.target.files?.[0];
              if (f) {
                choose(f);
                list([]);
                view(undefined);
                select("");
                validate.reset();
                read.mutate({ f });
              }
            }}
          />
          {file &&
            sheets.map((s) => (
              <button
                key={s}
                disabled={read.isPending || validate.isPending}
                onClick={() => {
                  view(undefined);
                  select(s);
                  read.mutate({ f: file, s });
                }}
              >
                {s}
              </button>
            ))}
        </div>
        <ErrorBox error={read.error} />
        {read.isPending && <p>Procesando…</p>}
        {preview && (
          <fieldset disabled={validate.isPending || read.isPending}>
            <div className="actions mt-5">
              <span
                className={"badge " + (mode === "OPERATIONAL" ? "amber" : "")}
              >
                {mode === "OPERATIONAL"
                  ? "Descontará existencias al confirmar"
                  : "Sin cambios en inventario"}
              </span>
            </div>
            <p>
              Fecha AAAA-MM-DD · Periodo AAAA-MM.{" "}
              {mode === "OPERATIONAL"
                ? "Precio sin impuestos. Indica el impuesto del documento."
                : "Deja vacíos los datos desconocidos."}
            </p>
            {historical && (
              <button aria-expanded={extra} onClick={() => expand(!extra)}>
                Campos adicionales
              </button>
            )}
            {file && (
              <details className="my-4">
                <summary>Mapear columnas · fila {preview.header}</summary>
                <form
                  onSubmit={(e) => {
                    e.preventDefault();
                    const fd = new FormData(e.currentTarget);
                    const h = Number(fd.get("header"));
                    fd.delete("header");
                    const m = Object.fromEntries(
                      [...fd.entries()]
                        .filter(([, v]) => v !== "")
                        .map(([k, v]) => [k, Number(v)]),
                    );
                    view(undefined);
                    read.mutate({
                      f: file,
                      s: sheet,
                      h,
                      m: h === preview.header ? m : undefined,
                    });
                  }}
                >
                  <label>
                    Fila de encabezados
                    <input
                      type="number"
                      name="header"
                      min="1"
                      defaultValue={preview.header}
                    />
                  </label>
                  <div className="invoice-grid">
                    {fields.map((k) => (
                      <label key={k}>
                        {labels[k]}
                        <select
                          name={k}
                          defaultValue={preview.mapping[k] ?? ""}
                        >
                          <option value="">Omitir</option>
                          {preview.columns.map((c, i) => (
                            <option key={i} value={i}>
                              {i + 1}. {c}
                            </option>
                          ))}
                        </select>
                      </label>
                    ))}
                  </div>
                  <button>Volver a leer la hoja</button>
                </form>
              </details>
            )}
            <div className="scroll">
              <table className={historical && !extra ? "historic-grid" : ""}>
                <thead>
                  <tr>
                    <th>Fila</th>
                    <th>Estado</th>
                    {visible.map((k) => (
                      <th key={k}>
                        {historical && k === amount
                          ? k === "price" && pricing !== "FINAL"
                            ? "Precio unitario"
                            : "Importe"
                          : labels[k]}
                      </th>
                    ))}
                    <th>Acciones</th>
                  </tr>
                </thead>
                <tbody>
                  {preview.rows.slice((page - 1) * 20, page * 20).map((r) => (
                    <tr
                      key={r.row}
                      data-state={
                        result?.statuses[r.row] === "VALID" &&
                        result.messages?.[r.row]
                          ? "PARTIAL"
                          : result?.statuses[r.row]
                      }
                    >
                      <td>{r.row}</td>
                      <td>
                        {result?.resolutions?.[r.row] && (
                          <>
                            <strong>
                              {
                                {
                                  NEW: "🟢 Nuevo",
                                  UPDATE: "🔵 Disponible para actualizar",
                                  DUPLICATE: "🟡 Duplicado idéntico",
                                  REMOVED: "🟣 Previamente eliminado",
                                }[result.resolutions[r.row]]
                              }
                            </strong>
                            {["UPDATE", "REMOVED"].includes(
                              result.resolutions[r.row],
                            ) && (
                              <select
                                aria-label={"Resolver " + r.row}
                                value={decisions[r.row] || policy}
                                onChange={(e) => {
                                  decide({
                                    ...decisions,
                                    [r.row]: e.target.value,
                                  });
                                  validate.reset();
                                }}
                              >
                                <option value="skip">Omitir</option>
                                <option
                                  value={
                                    result.resolutions[r.row] === "UPDATE"
                                      ? "update"
                                      : "reimport"
                                  }
                                >
                                  Aplicar
                                </option>
                              </select>
                            )}
                            <details>
                              <summary>Diferencias</summary>
                              <pre>
                                {JSON.stringify(
                                  result.differences?.[r.row] || {},
                                  null,
                                  2,
                                )}
                              </pre>
                            </details>
                          </>
                        )}
                        {result
                          ? result.messages?.[r.row] ||
                            names[result.statuses[r.row]]
                          : "Por revisar"}
                      </td>
                      {visible.map((k) => (
                        <td key={k} data-field={labels[k]}>
                          <input
                            className="w-36"
                            aria-label={labels[k] + " " + r.row}
                            value={r[k] ?? ""}
                            onChange={(e) => {
                              view({
                                ...preview,
                                rows: preview.rows.map((x) =>
                                  x === r ? { ...r, [k]: e.target.value } : x,
                                ),
                              });
                              validate.reset();
                            }}
                          />
                        </td>
                      ))}
                      <td>
                        <button
                          onClick={() => {
                            view({
                              ...preview,
                              rows: preview.rows.filter((x) => x !== r),
                            });
                            validate.reset();
                          }}
                        >
                          Omitir
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <Pager
              page={page}
              set={paginate}
              next={preview.rows.length > page * 20}
            />
            <ErrorBox error={validate.error} />
            {result && (
              <p>
                {Object.entries(result.summary)
                  .map(([k, v]) => names[k] + " " + v)
                  .join(" · ")}{" "}
                · {result.documents}{" "}
                {monthly ? "resúmenes nuevos" : "ventas nuevas"}
              </p>
            )}
            {result && (historical || monthly) && (
              <div className="history-notice">
                <strong>
                  {result.detected} {monthly ? "periodos" : "registros"} ·
                  Documentos nuevos identificados{" "}
                  {result.document_count ?? "sin conteo completo"} ·{" "}
                  {result.documents - result.partial} completos ·{" "}
                  {result.partial} parciales aceptables · {result.duplicates}{" "}
                  duplicados
                </strong>
                <p>
                  Importe nuevo {format(result.total)} · Ticket{" "}
                  {result.ticket == null ? "sin datos" : format(result.ticket)}{" "}
                  · Existencias sin cambios
                </p>
                {!monthly && (
                  <p>
                    {result.identified} productos identificados ·{" "}
                    {result.without} ventas sin producto · Costos comparables en{" "}
                    {result.covered} de {result.documents}
                  </p>
                )}
                {historical && (
                  <p>
                    Para conciliar ventas sin número, revisa las coincidencias y
                    usa referencias únicas y estables en Campos adicionales.
                  </p>
                )}
              </div>
            )}
            {done ? (
              <strong>Importación procesada</strong>
            ) : (
              <div className="actions mt-4">
                <button
                  disabled={!preview.rows.length}
                  onClick={() => validate.mutate(false)}
                >
                  Validar reporte
                </button>
                {ok && (
                  <button className="primary" onClick={() => show(true)}>
                    Confirmar importación
                  </button>
                )}
              </div>
            )}
          </fieldset>
        )}
      </section>
      {modal && (
        <Modal title="Revisar modalidad" close={() => show(false)}>
          <p>
            {mode === "OPERATIONAL"
              ? "Autorizo descontar existencias de las ventas nuevas."
              : "Se conservará el inventario actual."}
          </p>
          <button
            className="primary mt-4"
            disabled={validate.isPending}
            onClick={() => validate.mutate(true)}
          >
            Procesar reporte
          </button>
        </Modal>
      )}
      <section className="panel mt-5">
        <h2>Importaciones recientes</h2>
        {history.data?.map((h) => (
          <details key={h.id}>
            <summary>
              {names[h.mode]} · {new Date(h.created).toLocaleString("es-PE")}
            </summary>
            <p>
              {Object.entries(h.summary)
                .map(([k, v]) => names[k] + " " + v)
                .join(" · ")}
            </p>
            {["MONTHLY", "HISTORICAL"].includes(h.mode) &&
              (h.reversed_at ? (
                <>
                  <span>
                    Revertido ·{" "}
                    {new Date(h.reversed_at).toLocaleString("es-PE")}
                  </span>
                  <button
                    disabled={
                      recover.isPending || validate.isPending || read.isPending
                    }
                    onClick={() => recover.mutate(h)}
                  >
                    Completar datos y volver a validar
                  </button>
                </>
              ) : (
                <button
                  disabled={reverse.isPending}
                  onClick={() => {
                    if (
                      window.confirm(
                        "¿Revertir todo el lote? Se retirará de los reportes y podrás completar los datos para volver a importar.",
                      )
                    )
                      reverse.mutate(h.id);
                  }}
                >
                  Revertir lote
                </button>
              ))}
            {h.rotation.length > 0 && (
              <>
                <p>
                  Unidades sin período atribuido ·{" "}
                  {h.rotation.reduce((n, r) => n + r.quantity, 0)}
                </p>
                {h.rotation.map((r, i) => (
                  <p key={i}>
                    {r.code} · {r.quantity}
                  </p>
                ))}
              </>
            )}
          </details>
        ))}
        <ErrorBox error={reverse.error || recover.error} />
        <Pager
          page={historyPage}
          set={turn}
          next={history.data?.length === 25}
        />
      </section>
    </>
  );
}
