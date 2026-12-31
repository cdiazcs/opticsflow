import { useEffect, useState } from "react";
import { useLocation } from "react-router-dom";
import { useMutation, useQuery } from "@tanstack/react-query";
import { Download, X } from "lucide-react";
import { request, type Copies } from "../api";
import { Heading, Empty, Load, ErrorBox } from "../components/ui";
import { ProductTable, toggle } from "./products";
function Preview({ code }: { code: string }) {
  const [url, set] = useState("");
  const { data, error } = useQuery({
    queryKey: ["preview", code],
    queryFn: ({ signal }) =>
      request<Blob>(
        "/labels/preview?code=" + encodeURIComponent(code),
        undefined,
        "POST",
        signal,
        true,
      ),
    retry: false,
  });
  useEffect(() => {
    if (data) {
      const object = URL.createObjectURL(data);
      set(object);
      return () => URL.revokeObjectURL(object);
    }
  }, [data]);
  return url ? (
    <img
      className="my-5 border border-slate-200 w-full"
      src={url}
      alt={"Vista previa " + code}
    />
  ) : (
    <Load error={error} />
  );
}
export function Labels() {
  const location = useLocation();
  const [copies, set] = useState<Copies>(location.state?.copies || {});
  const [selected, choose] = useState("");
  const codes = Object.keys(copies);
  const code = selected in copies ? selected : codes[0];
  const total = Object.values(copies).reduce((a, b) => a + b, 0);
  const download = useMutation({
    mutationFn: async (format: string) => {
      const test = format === "prueba";
      const ext = test ? "pdf" : format;
      const blob = await request<Blob>(
        "/labels/" + ext,
        { copies: test ? { [code]: 1 } : copies },
        "POST",
        undefined,
        true,
      );
      const a = document.createElement("a");
      a.href = URL.createObjectURL(blob);
      a.download = (test ? "prueba" : "etiquetas") + "." + ext;
      a.click();
      setTimeout(() => URL.revokeObjectURL(a.href), 30000);
    },
  });
  return (
    <>
      <Heading
        title="Etiquetas"
        sub="Selecciona variantes activas y ajusta las copias antes de descargar."
      />
      <div className="labelgrid">
        <ProductTable
          printing
          copies={copies}
          select={(p) => {
            choose(p.codigo);
            set(toggle(copies, p));
          }}
        />
        <section className="panel">
          <h2>Vista previa</h2>
          <p>SEWOO LK-B24 · 63,4 × 15,5 mm</p>
          {!code ? (
            <Empty>Elige un producto para ver su etiqueta.</Empty>
          ) : (
            <>
              <Preview key={code} code={code} />
              <p>Selecciona un código para visualizarlo.</p>
              <div className="max-h-72 overflow-auto">
                {codes.map((k) => (
                  <div className="actions my-3" key={k}>
                    <button
                      className={code === k ? "badge" : ""}
                      onClick={() => choose(k)}
                    >
                      {k}
                    </button>
                    <input
                      className="w-20"
                      aria-label={"Copias " + k}
                      type="number"
                      min="1"
                      value={copies[k] || ""}
                      onChange={(e) =>
                        set({ ...copies, [k]: Number(e.target.value) })
                      }
                    />
                    <button
                      aria-label={"Quitar " + k}
                      onClick={() => {
                        const next = { ...copies };
                        delete next[k];
                        set(next);
                      }}
                    >
                      <X />
                    </button>
                  </div>
                ))}
              </div>
              <h2 className="my-5">{total} etiquetas</h2>
              <ErrorBox error={download.error} />
              <fieldset disabled={download.isPending} className="grid gap-2">
                <button onClick={() => download.mutate("prueba")}>
                  PDF de prueba · 1 copia
                </button>
                <button
                  className="primary"
                  onClick={() => download.mutate("pdf")}
                >
                  <Download />
                  Descargar PDF
                </button>
                <button onClick={() => download.mutate("zpl")}>
                  Exportar ZPL
                </button>
              </fieldset>
            </>
          )}
        </section>
      </div>
    </>
  );
}
