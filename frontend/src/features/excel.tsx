import { useState } from "react";
import { Link } from "react-router-dom";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { FileSpreadsheet, Trash2 } from "lucide-react";
import { request } from "../api";
import { Heading, ErrorBox, Modal, Pager, Empty } from "../components/ui";
import { fields, keys } from "./products";
const states = {
  new: "Nuevos",
  existing: "Existentes",
  incomplete: "Incompletos",
  conflict: "Conflictos",
};
type Row = {
  sheet: string;
  row: number;
  status: keyof typeof states;
  product: Record<keyof typeof fields, string | number>;
};
type Result = {
  summary: Record<keyof typeof states | "total", number>;
  sheets: string[];
  rows: Row[];
};
export function ImportExcel() {
  const [file, setFile] = useState<File>();
  const [sheets, list] = useState<string[]>([]);
  const [rows, set] = useState<Row[]>([]);
  const [stage, go] = useState(0);
  const [page, paginate] = useState(1);
  const [modal, show] = useState(false);
  const cache = useQueryClient();
  const op = useMutation({
    mutationFn: ({
      step,
      sheet,
    }: {
      step: "preview" | "validate" | "confirm";
      sheet?: string;
    }) => {
      const form = new FormData();
      if (file) form.append("file", file);
      if (sheet) form.append("sheet", sheet);
      return request<Result>(
        "/imports/excel/" + step,
        step === "preview" ? form : { rows },
      );
    },
    onSuccess: (value, { step, sheet }) => {
      list(value.sheets);
      set(value.rows);
      paginate(1);
      if (step === "confirm") {
        void cache.invalidateQueries();
        show(false);
        go(6);
      } else if (step === "preview") go(sheet ? 2 : 1);
      else go(value.summary.conflict || value.summary.incomplete ? 4 : 5);
    },
    onError: () => {
      show(false);
      if (rows.length) go(4);
    },
  });
  function update(row: Row, key?: keyof typeof fields, value?: string) {
    const next = key
      ? rows.map((r) =>
          r === row ? { ...r, product: { ...r.product, [key]: value! } } : r,
        )
      : rows.filter((r) => r !== row);
    set(next);
    go(4);
    if ((page - 1) * 25 >= next.length) paginate(Math.max(1, page - 1));
  }
  return (
    <>
      <Heading
        title="Importar Excel"
        sub="Revisa la hoja y corrige los datos antes de guardar el lote."
      />
      <ol className="steps">
        {[
          "Archivo",
          "Hoja",
          "Vista previa",
          "Validación",
          "Corrección",
          "Confirmación",
          "Resultado",
        ].map((s, i) => (
          <li className={i === stage ? "badge" : "badge off"} key={s}>
            {i + 1}. {s}
          </li>
        ))}
      </ol>
      <section className="panel">
        <fieldset disabled={op.isPending} className="grid min-w-0 gap-4">
          {stage === 0 ? (
            <>
              <h2>
                <FileSpreadsheet className="inline mr-2" />
                Selecciona un archivo XLS o XLSX
              </h2>
              <input
                aria-label="Archivo Excel"
                type="file"
                accept=".xls,.xlsx"
                onChange={(e) => {
                  const f = e.target.files?.[0];
                  if (f) {
                    setFile(f);
                    op.mutate({ step: "preview" });
                  }
                }}
              />
            </>
          ) : stage === 1 ? (
            <>
              <h2>{file?.name} · Elige una hoja</h2>
              <div className="actions">
                {sheets.map((sheet) => (
                  <button
                    key={sheet}
                    onClick={() => op.mutate({ step: "preview", sheet })}
                  >
                    {sheet}
                  </button>
                ))}
              </div>
            </>
          ) : (
            <>
              <h2>
                {stage === 6 ? "Importación finalizada" : rows[0]?.sheet} ·{" "}
                {rows.length} filas
              </h2>
              <div className="actions">
                {(Object.keys(states) as Row["status"][]).map((k) => (
                  <span
                    className={
                      ["conflict", "incomplete"].includes(k)
                        ? "badge amber"
                        : "badge"
                    }
                    key={k}
                  >
                    {states[k]} · {rows.filter((r) => r.status === k).length}
                  </span>
                ))}
              </div>
              {stage !== 6 ? (
                <>
                  {stage === 4 && (
                    <p>
                      Los estados corresponden a la última revisión. Corrige los
                      campos obligatorios y los códigos o variantes repetidos.
                      Vuelve a validar.
                    </p>
                  )}
                  {!rows.length ? (
                    <Empty>Sin filas para importar.</Empty>
                  ) : (
                    <>
                      <div className="scroll">
                        <table>
                          <thead>
                            <tr>
                              <th>Fila</th>
                              <th>Estado</th>
                              {keys.map((k) => (
                                <th key={k}>{fields[k]}</th>
                              ))}
                              <th>Omitir</th>
                            </tr>
                          </thead>
                          <tbody>
                            {rows
                              .slice((page - 1) * 25, page * 25)
                              .map((row) => (
                                <tr key={row.row}>
                                  <td>{row.row}</td>
                                  <td
                                    className={
                                      ["incomplete", "conflict"].includes(
                                        row.status,
                                      )
                                        ? "warn"
                                        : ""
                                    }
                                  >
                                    {states[row.status]}
                                  </td>
                                  {keys.map((k) => (
                                    <td key={k}>
                                      <input
                                        className="w-32"
                                        aria-label={
                                          fields[k] + " fila " + row.row
                                        }
                                        value={row.product[k]}
                                        onChange={(e) =>
                                          update(row, k, e.target.value)
                                        }
                                      />
                                    </td>
                                  ))}
                                  <td>
                                    <button
                                      aria-label={"Omitir fila " + row.row}
                                      onClick={() => update(row)}
                                    >
                                      <Trash2 />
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
                        next={page * 25 < rows.length}
                      />
                      {rows.length > 5000 ? (
                        <p>Reduce el lote a 5000 filas para confirmar.</p>
                      ) : stage === 5 ? (
                        <button className="primary" onClick={() => show(true)}>
                          Confirmar importación
                        </button>
                      ) : (
                        <button
                          className="primary"
                          onClick={() => {
                            go(3);
                            op.mutate({ step: "validate" });
                          }}
                        >
                          Validar filas
                        </button>
                      )}
                    </>
                  )}
                </>
              ) : (
                <Link className="textlink" to="/products">
                  Ver catálogo →
                </Link>
              )}
            </>
          )}
          {op.isPending && <p role="status">Procesando…</p>}
          <ErrorBox error={op.error} />
          {stage > 0 && (
            <button
              onClick={() => {
                op.reset();
                set([]);
                go(0);
              }}
            >
              Elegir otro archivo
            </button>
          )}
        </fieldset>
      </section>
      {modal && (
        <Modal title="Guardar lote" close={() => show(false)}>
          <p>
            Se guardarán solo las variantes nuevas. Las existencias se
            conservan.
          </p>
          <button
            disabled={op.isPending}
            className="primary mt-4"
            onClick={() => op.mutate({ step: "confirm" })}
          >
            Guardar lote
          </button>
        </Modal>
      )}
    </>
  );
}
