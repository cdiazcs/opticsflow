import { useState } from "react";
import { useMutation } from "@tanstack/react-query";
import { brand } from "../brand";
import { request, useSave, useRead, notify } from "../api";
import { ErrorBox, Heading, Modal } from "../components/ui";
const base = "/inventory/import/";
const fields: Record<string, string> = {
  code: "Código",
  sku: "SKU",
  categoria: "Categoría",
  marca: "Marca",
  modelo: "Modelo",
  color: "Color",
  talla: "Talla",
  description: "Descripción",
  cost: "Costo",
  precio: "Precio",
  quantity: "Cantidad",
  supplier: "Proveedor",
  branch: "Sucursal",
  cutoff: "Corte",
};
type Row = Record<string, string>;
type Preview = {
  columns: string[];
  mapping: Record<string, number>;
  header: number;
  rows: Row[];
};
type Result = {
  id: string;
  summary: Record<string, number>;
  errors: { row: number; error: string }[];
  repeated: boolean;
  reversed?: boolean;
};
function download(blob: Blob, name: string) {
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob);
  a.download = name;
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 10000);
}
export function Template() {
  const task = useMutation({
    mutationFn: async () =>
      download(
        await request<Blob>(
          base + "template",
          undefined,
          "GET",
          undefined,
          true,
        ),
        "inventario.xlsx",
      ),
  });
  return (
    <>
      <button onClick={() => task.mutate()}>Descargar plantilla</button>
      <ErrorBox error={task.error} />
    </>
  );
}
function Sheet({
  apply,
  title,
}: {
  apply: (rows: Row[]) => void;
  title: string;
}) {
  const [file, set] = useState<File>();
  const [sheet, choose] = useState("");
  const [preview, show] = useState<Preview>();
  const read = useMutation({
    mutationFn: async (f: File) => {
      const data = new FormData();
      data.set("file", f);
      return request<{ sheets: string[] }>(base + "preview", data);
    },
  });
  const load = useMutation({
    mutationFn: async (manual: boolean) => {
      const data = new FormData();
      data.set("file", file!);
      data.set("sheet", sheet);
      if (manual && preview) {
        data.set("header", String(preview.header));
        data.set("mapping", JSON.stringify(preview.mapping));
      }
      return request<Preview>(base + "preview", data);
    },
    onSuccess: (p) => {
      show(p);
      apply(p.rows);
    },
  });
  return (
    <fieldset className="panel" disabled={load.isPending || read.isPending}>
      <h2>{title}</h2>
      <label>
        1 · Archivo Excel
        <input
          className="w-full"
          type="file"
          accept=".xls,.xlsx"
          onChange={(e) => {
            const f = e.target.files?.[0];
            set(f);
            show(undefined);
            choose("");
            apply([]);
            if (f) read.mutate(f);
          }}
        />
      </label>
      {read.data && file && (
        <div className="actions my-3">
          <label>
            2 · Hoja
            <select
              value={sheet}
              onChange={(e) => {
                choose(e.target.value);
                show(undefined);
                apply([]);
              }}
            >
              <option value="">Selecciona</option>
              {read.data.sheets.map((s) => (
                <option key={s}>{s}</option>
              ))}
            </select>
          </label>
          <button disabled={!sheet} onClick={() => load.mutate(false)}>
            Detectar columnas
          </button>
        </div>
      )}
      {preview && (
        <details open>
          <summary>3 · Mapeo de columnas</summary>
          <label>
            Fila de encabezado
            <input
              type="number"
              min={1}
              value={preview.header}
              onChange={(e) => {
                show({ ...preview, header: +e.target.value, mapping: {} });
                apply([]);
              }}
            />
          </label>
          <div className="invoice-grid">
            {Object.entries(fields).map(([k, label]) => (
              <label key={k}>
                {label}
                <select
                  className="w-full"
                  value={preview.mapping[k] ?? ""}
                  onChange={(e) => {
                    const mapping = { ...preview.mapping };
                    if (e.target.value === "") delete mapping[k];
                    else mapping[k] = +e.target.value;
                    show({ ...preview, mapping });
                    apply([]);
                  }}
                >
                  <option value="">Omitir</option>
                  {preview.columns.map((c, i) => (
                    <option key={i} value={i}>
                      {i + 1} · {c}
                    </option>
                  ))}
                </select>
              </label>
            ))}
          </div>
          <button onClick={() => load.mutate(true)}>Aplicar mapeo</button>
        </details>
      )}
      <ErrorBox error={load.error || read.error} />
    </fieldset>
  );
}
function join(master: Row[], stock: Row[]) {
  if (!stock.length) return master;
  const index = new Map(master.map((r) => [r.code, r]));
  const fromStock = stock.map((s) => {
    const m = index.get(s.code);
    return {
      ...m,
      ...Object.fromEntries(Object.entries(s).filter(([, v]) => v)),
      quantity: s.quantity || "",
      code: s.code || "",
      branch: s.branch || "",
      cutoff: s.cutoff || "",
    };
  });
  const seen = new Set(stock.map((r) => r.code));
  return [
    ...fromStock,
    ...master
      .filter((r) => !seen.has(r.code))
      .map((r) => ({ ...r, quantity: "" })),
  ];
}
export function Opening() {
  const [mode, setMode] = useState("both"),
    [cutoff, date] = useState(""),
    [master, setMaster] = useState<Row[]>([]),
    [stock, setStock] = useState<Row[]>([]),
    [rows, edit] = useState<Row[]>([]),
    [page, go] = useState(0);
  const [result, show] = useState<Result>();
  const [done, finish] = useState(false);
  const [dual, pair] = useState(false);
  function reset() {
    show(undefined);
    finish(false);
  }
  function clear() {
    reset();
    go(0);
    edit([]);
  }
  const [historyPage, setPage] = useState(1);
  const [batch, inspect] = useState("");
  const history = useRead<
    { id: string; mode: string; cutoff: string; reversal: string }[]
  >(base + "history?page=" + historyPage);
  const save = useSave(
    (confirm: boolean) =>
      request<Result>(base + (confirm ? "confirm" : "validate"), {
        rows,
        mode,
        branch: "La Molina",
        cutoff,
      }),
    (r) => {
      show(r);
      finish(r.repeated || save.variables === true);
    },
  );
  const reverse = useSave(
    ({ id, reason }: { id: string; reason: string }) =>
      request(base + id + "/reverse", { reason }),
    () => {
      clear();
      inspect("");
      notify("Lote revertido");
    },
  );
  const duplicates = (list: Row[]) =>
    new Set(list.map((r) => r.code)).size !== list.length;
  const lookup = new Map(master.map((r) => [r.code, r]));
  const mismatches = dual
    ? stock.filter((s) => {
        const other = lookup.get(s.code);
        return (
          !other ||
          [
            "marca",
            "modelo",
            "categoria",
            "color",
            "talla",
            "sku",
            "cost",
            "precio",
          ].some(
            (k) =>
              s[k] &&
              other[k] &&
              s[k].trim().toUpperCase() !== other[k].trim().toUpperCase(),
          )
        );
      })
    : [];
  const conflict =
    dual && (duplicates(master) || duplicates(stock) || !!mismatches.length);
  return (
    <>
      <Heading
        title="Importar inventario desde Excel"
        sub={
          brand.branch +
          " · Apertura única por código. Para regularizar saldos usa Conteo físico."
        }
      >
        <Template />
      </Heading>
      <fieldset disabled={save.isPending} className="grid gap-4 min-w-0">
        <div className="actions">
          <select
            aria-label="Modalidad"
            value={mode}
            onChange={(e) => {
              setMode(e.target.value);
              pair(false);
              setStock([]);
              clear();
            }}
          >
            <option value="both">Catálogo y stock inicial</option>
            <option value="catalog">Solo catálogo</option>
            <option value="stock">Solo stock inicial</option>
          </select>
          <label>
            Fecha de corte
            <input
              type="date"
              value={cutoff}
              onChange={(e) => {
                date(e.target.value);
                reset();
              }}
            />
          </label>
          {mode === "both" && (
            <label>
              <input
                type="checkbox"
                checked={dual}
                onChange={(e) => {
                  pair(e.target.checked);
                  setStock([]);
                  clear();
                }}
              />{" "}
              Stock en otro archivo
            </label>
          )}
        </div>
        <Sheet
          title={dual ? "Maestro de productos" : "Archivo principal"}
          apply={(r) => {
            setMaster(r);
            clear();
          }}
        />
        {dual && (
          <Sheet
            title="Existencias de La Molina"
            apply={(r) => {
              setStock(r);
              clear();
            }}
          />
        )}
        {conflict && (
          <p>
            Revisa códigos repetidos, ausentes o con datos distintos.{" "}
            {mismatches
              .slice(0, 10)
              .map((r) => r.code)
              .join(", ")}
          </p>
        )}
        <button
          disabled={!master.length || conflict || (dual && !stock.length)}
          onClick={() => {
            clear();
            edit(join(master, stock));
          }}
        >
          4 · Conciliar por código sin sumar saldos
        </button>
        {!!rows.length && (
          <section className="panel min-w-0">
            <h2>5 · Revisión editable · {rows.length} filas</h2>
            <p>
              Revisa especialmente las filas sin cantidad. Introduce cero solo
              si el saldo fue comprobado. Fechas AAAA-MM-DD.
            </p>
            <div className="scroll">
              <table>
                <thead>
                  <tr>
                    <th>Fila</th>
                    {Object.values(fields).map((k) => (
                      <th key={k}>{k}</th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {rows.slice(page, page + 25).map((r, i) => (
                    <tr key={i}>
                      <td>{page + i + 1}</td>
                      {Object.keys(fields).map((k) => (
                        <td key={k}>
                          <input
                            className="w-32"
                            aria-label={fields[k] + " " + (page + i + 1)}
                            value={r[k] || ""}
                            onChange={(e) => {
                              reset();
                              edit(
                                rows.map((v, n) =>
                                  n === page + i
                                    ? { ...v, [k]: e.target.value }
                                    : v,
                                ),
                              );
                            }}
                          />
                        </td>
                      ))}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <div className="actions">
              <button disabled={!page} onClick={() => go(page - 25)}>
                Anterior
              </button>
              <button
                disabled={page + 25 >= rows.length}
                onClick={() => go(page + 25)}
              >
                Siguiente
              </button>
              <button disabled={!cutoff} onClick={() => save.mutate(false)}>
                Validar lote
              </button>
            </div>
            {result && (
              <>
                <h2>{done ? "7 · Resumen del lote" : "Resumen previo"}</h2>
                <p>
                  {result.id} {result.repeated ? "· Ya registrado" : ""}{" "}
                  {result.reversed ? "· Revertido" : ""}
                </p>
                {Object.entries(result.summary).map(([k, v]) => (
                  <span className="badge mr-2" key={k}>
                    {
                      (
                        {
                          new: "Nuevos",
                          processed: "Filas",
                          existing: "Existentes",
                          units: "Unidades",
                          cost: "Costo conocido (céntimos)",
                          potential: "Venta potencial (céntimos)",
                          unknown_cost: "Unidades sin costo",
                          pending: "Pendientes",
                          duplicates: "Duplicados",
                          conflicts: "Conflictos",
                        } as Row
                      )[k]
                    }{" "}
                    · {v}
                  </span>
                ))}
                {result.errors.slice(0, 15).map((x) => (
                  <p key={x.row}>
                    Fila {x.row} · {x.error}
                  </p>
                ))}
                {result.errors.length ? (
                  <button
                    onClick={() =>
                      download(
                        new Blob([JSON.stringify(result.errors, null, 2)]),
                        "errores.json",
                      )
                    }
                  >
                    Descargar errores
                  </button>
                ) : (
                  !done && (
                    <button
                      className="primary"
                      onClick={() => {
                        if (
                          window.confirm("¿Registrar este lote en La Molina?")
                        )
                          save.mutate(true);
                      }}
                    >
                      6 · Confirmar importación
                    </button>
                  )
                )}
              </>
            )}
            <ErrorBox error={save.error} />
          </section>
        )}
      </fieldset>
      <section className="panel mt-4">
        <h2>Lotes importados</h2>
        {history.data?.map((b) => (
          <p key={b.id}>
            {b.cutoff} · {b.mode} · {b.id}{" "}
            {b.reversal ? (
              "Compensado"
            ) : (
              <button
                onClick={() => {
                  reverse.reset();
                  inspect(b.id);
                }}
              >
                Revisar lote
              </button>
            )}
          </p>
        ))}
        <ErrorBox error={history.error} />
        <button
          disabled={historyPage === 1}
          onClick={() => setPage(historyPage - 1)}
        >
          Anterior
        </button>
        <button
          disabled={history.data?.length !== 50}
          onClick={() => setPage(historyPage + 1)}
        >
          Siguiente
        </button>
        {batch && (
          <BatchReview
            id={batch}
            close={() => inspect("")}
            pending={reverse.isPending}
            error={reverse.error}
            submit={(reason) => reverse.mutate({ id: batch, reason })}
          />
        )}
      </section>
    </>
  );
}
function BatchReview({
  id,
  close,
  pending,
  error,
  submit,
}: {
  id: string;
  close: () => void;
  pending: boolean;
  error: Error | null;
  submit: (reason: string) => void;
}) {
  const lines = useRead<
    {
      code: string;
      quantity: number | null;
      created: boolean | null;
      issue: string;
    }[]
  >(base + id + "/review");
  const [reason, setReason] = useState("");
  return (
    <Modal title="Revisar lote" close={close}>
      <div className="removal">
        <p>{id}</p>
        <p>
          Se compensarán las entradas del lote y se retirarán solo las fichas
          identificadas como nuevas. Cualquier conflicto bloquea todo el lote.
        </p>
        <div className="removal-list">
          {lines.data?.map((r) => (
            <div key={r.code}>
              {r.code} · {r.quantity ?? 0} unidades ·{" "}
              {r.created ? "Retirar ficha" : "Conservar ficha"}{" "}
              <strong>{r.issue}</strong>
            </div>
          ))}
        </div>
        <ErrorBox error={lines.error || error} />
        <label>
          Motivo de reversión
          <input
            maxLength={160}
            value={reason}
            onChange={(e) => setReason(e.target.value)}
          />
        </label>
        <button
          className="danger"
          disabled={
            !reason.trim() ||
            pending ||
            !lines.data?.length ||
            lines.data.some((r) => r.issue)
          }
          onClick={() => submit(reason.trim())}
        >
          Confirmar reversión del lote
        </button>
      </div>
    </Modal>
  );
}
