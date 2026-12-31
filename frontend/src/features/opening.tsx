import { useState, useEffect } from "react";
import { useMutation, useQuery } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { pen, estimate } from "./economics";
import { brand } from "../brand";
import { request, useSave, useRead, notify } from "../api";
import { ErrorBox, Heading, Modal } from "../components/ui";
const base = "/inventory/import/";
const fields: Record<string, string> = {
  code: "Código",
  categoria: "Categoría",
  marca: "Marca",
  modelo: "Modelo",
  color: "Color",
  talla: "Talla",
  quantity: "Cantidad",
  cost: "Costo unitario",
  precio: "Precio de venta",
  copias: "Copias de etiqueta",
  total_cost: "Total costo de referencia",
  description: "Descripción",
  presentation: "Presentación",
  sku: "SKU",
  supplier: "Proveedor",
  branch: "Sucursal",
  cutoff: "Corte",
};
type Row = Record<string, string>;
type Preview = {
  columns: string[];
  mapping: Record<string, number>;
  header: number;
  numbers: number[];
  rows: Row[];
};
type Result = {
  id: string;
  summary: Record<string, number>;
  errors: { row: number; error: string }[];
  statuses?: string[];
  warnings?: { row: number; error: string }[];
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
  products = false,
  apply,
  title,
}: {
  products?: boolean;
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
    mutationFn: async (manual: boolean | string) => {
      const data = new FormData();
      data.set("file", file!);
      data.set("sheet", typeof manual === "string" ? manual : sheet);
      if (manual === true && preview) {
        data.set("header", String(preview.header));
        data.set("mapping", JSON.stringify(preview.mapping));
      }
      return request<Preview>(base + "preview", data);
    },
    onSuccess: (p) => {
      show(p);
      apply(p.rows.map((r, i) => ({ ...r, _line: String(p.numbers[i]) })));
    },
  });
  return (
    <fieldset className="panel" disabled={load.isPending || read.isPending}>
      <h2>{title}</h2>
      <label>
        1 · Archivo Excel
        <input
          className="w-full"
          aria-label={products ? "Archivo Excel" : title}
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
          {products ? (
            read.data.sheets.map((name) => (
              <button
                key={name}
                onClick={() => {
                  choose(name);
                  load.mutate(name);
                }}
              >
                {name}
              </button>
            ))
          ) : (
            <>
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
            </>
          )}
        </div>
      )}
      {preview && (
        <details open={!products}>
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
      total_cost: s.total_cost || "",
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
const titles: Record<string, string> = {
  new: "Nuevos",
  existing: "Existentes",
  incomplete: "Incompletos",
  conflict: "Conflictos",
};
function payload(rows: Row[], mode: string, cutoff: string) {
  return {
    rows: rows.map((r) =>
      Object.fromEntries(Object.entries(r).filter(([key]) => key !== "_line")),
    ),
    mode,
    branch: "La Molina",
    cutoff,
  };
}
function Summary({ result }: { result: Result }) {
  const s = result.summary;
  const cards = {
    Nuevos: s.new,
    Existentes: s.existing,
    Incompletos: s.incomplete ?? 0,
    Conflictos: s.conflicts,
    Unidades: s.units,
    "Inversión conocida": pen(BigInt(s.cost)),
    "Venta potencial": pen(BigInt(s.potential)),
    "Ganancia sobre costos conocidos": pen(BigInt(s.profit ?? 0)),
    "Productos sin costo": s.without_cost ?? 0,
  };
  return (
    <div className="economic-cards import-summary" data-testid="summary">
      {Object.entries(cards).map(([label, value]) => (
        <div key={label}>
          <strong>
            {label} · {value}
          </strong>
        </div>
      ))}
    </div>
  );
}
export function Opening({ products = false }: { products?: boolean }) {
  const [mode, setMode] = useState(products ? "catalog" : "both"),
    [cutoff, date] = useState(
      products
        ? new Date().toLocaleDateString("sv-SE", { timeZone: "America/Lima" })
        : "",
    ),
    [master, setMaster] = useState<Row[]>([]),
    [stock, setStock] = useState<Row[]>([]),
    [rows, edit] = useState<Row[]>([]),
    [page, go] = useState(0);
  const [expanded, expand] = useState(false);
  const shownFields = Object.keys(fields).filter(
    (k) =>
      expanded ||
      ![
        "description",
        "presentation",
        "sku",
        "supplier",
        "branch",
        "cutoff",
      ].includes(k),
  );
  const [confirmed, show] = useState<Result>();
  const [filter, setFilter] = useState("");
  const [modal, ask] = useState(false);
  const [filteredStates, freeze] = useState<string[]>();
  const [stable, settle] = useState<Row[]>([]);
  useEffect(() => {
    const timer = setTimeout(() => settle(rows), 350);
    return () => clearTimeout(timer);
  }, [rows]);
  const auto = useQuery({
    queryKey: ["review", stable, mode, cutoff],
    queryFn: ({ signal }) =>
      request<Result>(
        base + "validate",
        payload(stable, mode, cutoff),
        "POST",
        signal,
      ),
    enabled: !!cutoff && !!stable.length && stable === rows && !confirmed,
    retry: false,
    gcTime: 0,
    refetchOnWindowFocus: false,
  });
  const result = confirmed ?? (stable === rows ? auto.data : undefined);
  const issues = new Map(result?.errors.map((e) => [e.row, e.error]));
  const warnings = new Map(result?.warnings?.map((e) => [e.row, e.error]));
  const visible = rows
    .map((row, i) => ({ row, i }))
    .filter(
      ({ i }) => !filter || !filteredStates || filteredStates[i] === filter,
    );

  const [done, finish] = useState(false);
  const [dual, pair] = useState(false);
  function reset() {
    show(undefined);
    finish(false);
  }
  function clear() {
    reset();
    go(0);
    setFilter("");
    edit([]);
  }
  const [historyPage, setPage] = useState(1);
  const [batch, inspect] = useState("");
  const history = useRead<
    { id: string; mode: string; cutoff: string; reversal: string }[]
  >(base + "history?page=" + historyPage);
  const save = useSave(
    (confirm: boolean) =>
      request<Result>(
        base + (confirm ? "confirm" : "validate"),
        payload(rows, mode, cutoff),
      ),
    (r) => {
      ask(false);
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
        title={products ? "Importar Excel" : "Importar inventario desde Excel"}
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
            {!products && <option value="stock">Solo stock inicial</option>}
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
              Tomar cantidades exclusivamente del segundo archivo de La Molina
            </label>
          )}
        </div>
        <Sheet
          products={products}
          title={dual ? "Maestro de productos" : "Archivo principal"}
          apply={(r) => {
            setMaster(r);
            clear();
            if (products && !dual) edit(r);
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
        {(!products || dual) && (
          <button
            disabled={!master.length || conflict || (dual && !stock.length)}
            onClick={() => {
              clear();
              edit(join(master, stock));
            }}
          >
            4 · Conciliar por código sin sumar saldos
          </button>
        )}
        {!!rows.length && (
          <section className="panel min-w-0">
            <h2>5 · Revisión editable · {rows.length} filas</h2>
            <p>
              {mode === "catalog"
                ? "Solo catálogo. No se registrarán cantidades ni costos."
                : "La cantidad representa unidades físicas. Deja el costo vacío si se desconoce."}
            </p>
            {result && (
              <>
                <h2>
                  {done || result.repeated
                    ? products
                      ? "Importación finalizada"
                      : "7 · Resumen del lote"
                    : "Resumen previo"}
                </h2>
                <Summary result={result} />
                {result.repeated && (
                  <p>Ya registrado {result.reversed ? "· Revertido" : ""}</p>
                )}
                {done && (
                  <Link className="textlink" to="/products">
                    Ver catálogo →
                  </Link>
                )}
                {result.errors.length > 0 && (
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
                )}
              </>
            )}
            {!result && (
              <p role="status">
                {" "}
                {cutoff
                  ? "Actualizando resumen…"
                  : "Selecciona la fecha de corte"}
              </p>
            )}
            {!done && (
              <>
                <div className="actions my-3">
                  <label>
                    Filtrar estado{" "}
                    <select
                      disabled={!result?.statuses}
                      value={filter}
                      onChange={(e) => {
                        freeze(result?.statuses);
                        setFilter(e.target.value);
                        go(0);
                      }}
                    >
                      <option value="">Todos</option>
                      {Object.entries(titles).map(([k, v]) => (
                        <option value={k} key={k}>
                          {v}
                        </option>
                      ))}
                    </select>
                  </label>
                  {mode === "both" && (
                    <button
                      title="Solo para cantidades de 1 a 500"
                      onClick={() => {
                        reset();
                        edit(
                          rows.map((r) =>
                            Number(r.quantity) > 0 && Number(r.quantity) <= 500
                              ? { ...r, copias: r.quantity }
                              : r,
                          ),
                        );
                      }}
                    >
                      Igualar copias a cantidad (1–500)
                    </button>
                  )}
                </div>
                <label>
                  <input
                    type="checkbox"
                    checked={expanded}
                    onChange={(e) => expand(e.target.checked)}
                  />{" "}
                  Mostrar descripción, presentación y origen
                </label>
                <div className="scroll">
                  <table className="import-grid">
                    <thead>
                      <tr>
                        <th>Fila</th>
                        <th>Estado</th>
                        {shownFields.map((name) => (
                          <th key={name}>{fields[name]}</th>
                        ))}
                        <th>Costo total</th>
                        <th>Omitir</th>
                      </tr>
                    </thead>
                    <tbody>
                      {visible.slice(page, page + 25).map(({ row: r, i }) => {
                        const line = r._line || String(i + 1);
                        const state = result?.statuses?.[i];
                        const warning = warnings.get(i + 1);
                        return (
                          <tr key={line + "-" + i}>
                            <td>{line}</td>
                            <td>
                              {state ? titles[state] : "—"}
                              <small className="warn block">
                                {issues.get(i + 1) || warning}
                              </small>
                            </td>
                            {shownFields.map((k) => (
                              <td key={k}>
                                <input
                                  className="w-32"
                                  aria-label={
                                    fields[k] +
                                    (products ? " fila " + line : " " + (i + 1))
                                  }
                                  value={r[k] ?? (k === "copias" ? "1" : "")}
                                  onChange={(e) => {
                                    reset();
                                    const next = rows.slice();
                                    next[i] = { ...r, [k]: e.target.value };
                                    edit(next);
                                  }}
                                />
                              </td>
                            ))}
                            <td>
                              {
                                estimate(
                                  r.precio || "",
                                  r.cost || "",
                                  r.quantity || "",
                                ).investment
                              }
                            </td>
                            <td>
                              <button
                                aria-label={"Omitir fila " + line}
                                onClick={() => {
                                  reset();
                                  go(0);
                                  setFilter("");
                                  edit(rows.filter((_, n) => i !== n));
                                }}
                              >
                                Omitir
                              </button>
                            </td>
                          </tr>
                        );
                      })}
                    </tbody>
                  </table>
                </div>
                <div className="actions mt-4">
                  <button disabled={!page} onClick={() => go(page - 25)}>
                    Anterior
                  </button>
                  <button
                    disabled={page + 25 >= visible.length}
                    onClick={() => go(page + 25)}
                  >
                    Siguiente
                  </button>
                  <button disabled={!cutoff} onClick={() => save.mutate(false)}>
                    {products ? "Validar filas" : "Validar lote"}
                  </button>
                  {result && !result.errors.length && !result.repeated && (
                    <button
                      className="primary"
                      onClick={() => {
                        if (products) ask(true);
                        else if (
                          window.confirm("¿Registrar este lote en La Molina?")
                        )
                          save.mutate(true);
                      }}
                    >
                      {products
                        ? "Confirmar importación"
                        : "6 · Confirmar importación"}
                    </button>
                  )}
                </div>
              </>
            )}
            {modal && (
              <Modal title="Guardar lote" close={() => ask(false)}>
                <p>
                  {rows.length} filas ·{" "}
                  {mode === "catalog"
                    ? "Solo catálogo"
                    : "Catálogo y stock inicial de La Molina"}
                </p>
                <ErrorBox error={save.error} />
                <button
                  className="primary mt-4"
                  disabled={save.isPending}
                  onClick={() => save.mutate(true)}
                >
                  Guardar lote
                </button>
              </Modal>
            )}
            <ErrorBox error={save.error || auto.error} />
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
