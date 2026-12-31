import { useState } from "react";
import { Link } from "react-router-dom";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { request, useRead } from "../../api";
import { Heading, ErrorBox, Pager, Modal } from "../../components/ui";
const labels: Record<string, string> = {
  issued: "Fecha",
  method: "Método de pago",
  branch: "Sucursal",
  doc_type: "Tipo",
  document: "Documento",
  code: "Código",
  quantity: "Unidades",
  price: "Precio sin impuesto",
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
  HISTORICAL: "Histórica",
  OPERATIONAL: "Operativa",
};
export function SalesImport() {
  const [file, choose] = useState<File>();
  const [sheets, list] = useState<string[]>([]);
  const [sheet, select] = useState("");
  const [preview, view] = useState<Preview>();
  const [mode, set] = useState("HISTORICAL");
  const [layout, change] = useState("DETAIL");
  const [page, paginate] = useState(1);
  const [modal, show] = useState(false);
  const cache = useQueryClient();
  const history = useRead<
    {
      id: string;
      mode: string;
      created: string;
      rotation: { code: string; quantity: number }[];
      summary: Record<string, number>;
    }[]
  >("/sales/import/history");
  const validate = useMutation({
    mutationFn: (confirm: boolean) =>
      request<Result>("/sales/import/" + (confirm ? "confirm" : "validate"), {
        layout,
        mode,
        authorize_stock: confirm && mode === "OPERATIONAL",
        rows: preview?.rows,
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
  const fields =
    mode === "ROTATION"
      ? ["code", "quantity"]
      : Object.keys(labels).filter(
          (k) =>
            layout !== "DOCUMENT" ||
            ![
              "quantity",
              "price",
              "code",
              "cost",
              "supplier",
              "material",
            ].includes(k),
        );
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
        <div className="actions">
          <input
            type="file"
            aria-label="Reporte de ventas"
            accept=".xls,.xlsx,.csv"
            disabled={read.isPending}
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
                disabled={read.isPending}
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
        {preview && file && (
          <fieldset disabled={validate.isPending || read.isPending}>
            <div className="actions mt-5">
              <select
                aria-label="Modalidad"
                value={mode}
                onChange={(e) => {
                  set(e.target.value);
                  validate.reset();
                }}
              >
                {["HISTORICAL", "OPERATIONAL", "ROTATION"].map((k) => (
                  <option value={k} key={k}>
                    {names[k]}
                  </option>
                ))}
              </select>
              {mode !== "ROTATION" && (
                <select
                  aria-label="Detalle"
                  value={layout}
                  onChange={(e) => {
                    change(e.target.value);
                    validate.reset();
                  }}
                >
                  <option value="DETAIL">Detalle por producto</option>
                  <option value="DOCUMENT">Solo totales por documento</option>
                </select>
              )}
              <span
                className={"badge " + (mode === "OPERATIONAL" ? "amber" : "")}
              >
                {mode === "OPERATIONAL"
                  ? "Descontará existencias al confirmar"
                  : "Sin cambios en inventario"}
              </span>
            </div>
            <p>
              Usa fechas AAAA-MM-DD y moneda PEN. El precio de línea excluye
              impuestos. Los importes de documento se indican una vez o se
              repiten idénticos.
            </p>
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
                      <select name={k} defaultValue={preview.mapping[k] ?? ""}>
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
            <div className="scroll">
              <table>
                <thead>
                  <tr>
                    <th>Fila</th>
                    <th>Estado</th>
                    {fields.map((k) => (
                      <th key={k}>{labels[k]}</th>
                    ))}
                    <th>Excluir</th>
                  </tr>
                </thead>
                <tbody>
                  {preview.rows.slice((page - 1) * 20, page * 20).map((r) => (
                    <tr key={r.row}>
                      <td>{r.row}</td>
                      <td>
                        {result ? names[result.statuses[r.row]] : "Por revisar"}
                      </td>
                      {fields.map((k) => (
                        <td key={k}>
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
                · {result.documents} documentos nuevos
              </p>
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
      </section>
    </>
  );
}
