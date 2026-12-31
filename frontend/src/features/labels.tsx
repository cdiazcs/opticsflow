import { useState, useEffect } from "react";
import { brand } from "../brand";
import { useLocation } from "react-router-dom";
import { useMutation, useQuery } from "@tanstack/react-query";
import { Download, X } from "lucide-react";
import { request, type Copies } from "../api";
import { Heading, Empty, Load, ErrorBox } from "../components/ui";
import { ProductTable, toggle } from "./products";
function previewPath(code: string, options: string, face: string) {
  return (
    "/labels/preview?" + options + "&" + new URLSearchParams({ code, face })
  );
}

function Preview({
  code,
  options,
  face,
}: {
  code: string;
  options: string;
  face: string;
}) {
  const [url, setUrl] = useState("");
  const { data, error } = useQuery({
    queryKey: ["preview", code, options, face],
    queryFn: ({ signal }) =>
      request<Blob>(
        previewPath(code, options, face),
        undefined,
        "POST",
        signal,
        true,
      ),
    retry: false,
  });
  useEffect(() => {
    if (!data) return;
    const object = URL.createObjectURL(data);
    setUrl(object);
    return () => URL.revokeObjectURL(object);
  }, [data]);
  return url ? (
    <img className="label-proof" src={url} alt={"Vista previa " + code} />
  ) : (
    <Load error={error} />
  );
}

async function printOne(blob: Blob) {
  const image = new Image();
  image.className = "print-one";
  image.src = URL.createObjectURL(blob);
  document.body.append(image);
  try {
    await image.decode();
    window.print();
  } finally {
    image.remove();
    URL.revokeObjectURL(image.src);
  }
}

export function Labels() {
  const location = useLocation();
  const [copies, set] = useState<Copies>(location.state?.copies || {});
  const [selected, choose] = useState("");
  const [template, setTemplate] = useState(brand.template);
  const [face, show] = useState("full");
  const [x, setX] = useState(() => localStorage.getItem("labelXmm") ?? "0");
  const [y, setY] = useState(() => localStorage.getItem("labelYmm") ?? "0");
  useEffect(() => {
    localStorage.setItem("labelXmm", x || "0");
    localStorage.setItem("labelYmm", y || "0");
  }, [x, y]);
  const options = new URLSearchParams({
    template,
    x_mm: x || "0",
    y_mm: y || "0",
  }).toString();
  const codes = Object.keys(copies);
  const code = selected in copies ? selected : codes[0];
  const total = Object.values(copies).reduce((a, b) => a + b, 0);
  const download = useMutation({
    mutationFn: async (format: string) => {
      const print = format === "print";
      const single = print || format === "svg";
      const test = format === "prueba";
      const ext = test ? "pdf" : format;
      const blob = await request<Blob>(
        single
          ? previewPath(code, options, "full")
          : "/labels/" + ext + "?" + options,
        single ? undefined : { copies: test ? { [code]: 1 } : copies },
        "POST",
        undefined,
        true,
      );
      if (print) return printOne(blob);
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
          <label className="block mt-4">
            Plantilla
            <select
              className="w-full mt-1"
              value={template}
              onChange={(e) => setTemplate(e.target.value)}
            >
              {!brand.demonstration && (
                <option value="fml-original">FML Original</option>
              )}
              <option value="v1">Original v1 · respaldo</option>
            </select>
          </label>
          {!code ? (
            <Empty>Elige un producto para ver su etiqueta.</Empty>
          ) : (
            <>
              <div
                className="proof-controls"
                role="group"
                aria-label="Cara visible"
              >
                {Object.entries({
                  full: "Completa",
                  product: "Producto",
                  barcode: "Código",
                }).map(([key, name]) => (
                  <button
                    key={key}
                    aria-pressed={key === face}
                    onClick={() => show(key)}
                  >
                    {name}
                  </button>
                ))}
              </div>
              <div className="proof-stage">
                <Preview
                  key={code + options + face}
                  code={code}
                  options={options}
                  face={face}
                />
              </div>
              <div className="grid grid-cols-2 gap-3 my-3">
                <label>
                  Horizontal (mm)
                  <input
                    className="w-full mt-1"
                    type="number"
                    step="0.125"
                    value={x}
                    onChange={(e) => setX(e.target.value)}
                  />
                </label>
                <label>
                  Vertical (mm)
                  <input
                    className="w-full mt-1"
                    type="number"
                    step="0.125"
                    value={y}
                    onChange={(e) => setY(e.target.value)}
                  />
                </label>
              </div>
              <button
                className="textlink"
                onClick={() => {
                  setX("0");
                  setY("0");
                }}
              >
                Restablecer posición
              </button>
              <p className="my-3">
                Se imprime la etiqueta completa. Usa tamaño real al 100 % y sin
                márgenes.
              </p>
              {codes.length > 1 && (
                <p>Selecciona un código para visualizarlo.</p>
              )}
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
              <h2 className="my-5">
                {total} {total === 1 ? "etiqueta" : "etiquetas"}
              </h2>
              <ErrorBox error={download.error} />
              <fieldset
                disabled={download.isPending}
                className="proof-downloads grid gap-2"
              >
                <button onClick={() => download.mutate("print")}>
                  Imprimir prueba · 1 copia
                </button>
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
                <button onClick={() => download.mutate("svg")}>
                  Exportar SVG · 1 etiqueta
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
