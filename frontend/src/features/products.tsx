import { estimate } from "./economics";
import { Removal } from "./removal";
import { useState } from "react";
import {
  Link,
  useNavigate,
  useParams,
  useSearchParams,
} from "react-router-dom";
import { useForm, useWatch } from "react-hook-form";
import { z } from "zod";
import { zodResolver } from "@hookform/resolvers/zod";
import {
  Archive,
  ArchiveRestore,
  Eye,
  History,
  Trash2,
  Plus,
  FileUp,
  Tags,
  Pencil,
  Copy,
  Search,
  TriangleAlert,
  CheckCircle2,
  ArrowUpDown,
} from "lucide-react";
import {
  request,
  useRead,
  useSave,
  notify,
  money,
  type Product,
  type Page,
  type Copies,
} from "../api";
import { Empty, ErrorBox, Heading, Load, Modal, Pager } from "../components/ui";
export const fields = {
  codigo: "Código",
  categoria: "Categoría",
  marca: "Marca",
  modelo: "Modelo",
  color: "Color",
  talla: "Talla",
  precio: "Precio de venta (S/)",
  copias: "Copias de etiqueta",
};
export const keys = Object.keys(fields) as (keyof typeof fields)[];
export function ProductTable({
  copies,
  select,
  printing = false,
  clear,
}: {
  copies: Copies;
  select: (p: Product) => void;
  printing?: boolean;
  clear?: () => void;
}) {
  const [params, set] = useSearchParams();
  const extras = ["Color", "Talla", "Costo", "Ganancia", "Margen", "Stock"];
  const [columns, configure] = useState<string[]>(
    () =>
      JSON.parse(localStorage.getItem("productColumns") || "null") || extras,
  );
  const [removing, remove] = useState<string[]>();
  const [operation, confirm] = useState<{ action: string; codes: string[] }>();
  const save = useSave(
    (payload: NonNullable<typeof operation>) =>
      request("/products/manage", payload),
    () => {
      confirm(undefined);
      clear?.();
      notify("Catálogo actualizado");
    },
  );
  const labels: Record<string, string> = {
    archive: "Archivar",
    restore: "Restaurar",
  };
  function actions(p: Product) {
    const url = "/products/" + p.codigo;
    const action = p.active ? "archive" : "restore";
    const State = p.active ? Archive : ArchiveRestore;
    return (
      <td className="row-tools">
        <div>
          <Link to={url} title="Ver detalles">
            <Eye />
          </Link>
          {p.active && (
            <Link to={url + "/edit"} title="Editar">
              <Pencil />
            </Link>
          )}
          <Link to={"/products/new?from=" + p.codigo} title="Duplicar variante">
            <Copy />
          </Link>
          {p.active && (
            <Link
              to="/labels"
              state={{ copies: { [p.codigo]: 1 } }}
              title="Imprimir etiqueta"
            >
              <Tags />
            </Link>
          )}
          <Link
            to={"/inventory/movements?code=" + p.codigo}
            title="Ver historial"
          >
            <History />
          </Link>
          <button
            title={labels[action]}
            disabled={p.active && !!p.stock}
            onClick={() => confirm({ action, codes: [p.codigo] })}
          >
            <State />
          </button>
          <button
            className="danger"
            title="Eliminar producto"
            onClick={() => remove([p.codigo])}
          >
            <Trash2 />
          </button>
        </div>
      </td>
    );
  }
  const page = Number(params.get("page")) || 1;
  const change = (key: string, value: string) => {
    const next = new URLSearchParams(params);
    next.set(key, value);
    if (key !== "page") next.delete("page");
    set(next, { replace: true });
  };
  const query = new URLSearchParams(params);
  query.set("status", printing ? "active" : params.get("status") || "active");
  query.set("page_size", "12");
  const { data, error } = useRead<Page>("/products?" + query);
  return (
    <section className="panel">
      {!printing && (
        <div className="actions mb-4">
          <details>
            <summary>Columnas</summary>
            {extras.map((k) => (
              <label className="mr-3" key={k}>
                <input
                  type="checkbox"
                  checked={columns.includes(k)}
                  onChange={() => {
                    const next = columns.includes(k)
                      ? columns.filter((x) => x !== k)
                      : [...columns, k];
                    configure(next);
                    localStorage.setItem(
                      "productColumns",
                      JSON.stringify(next),
                    );
                  }}
                />
                {k}
              </label>
            ))}
          </details>
          {Object.keys(copies).length > 0 &&
            ["archive", "restore"].map((action) => (
              <button
                key={action}
                onClick={() => confirm({ action, codes: Object.keys(copies) })}
              >
                {labels[action]} selección
              </button>
            ))}
          {Object.keys(copies).length > 0 && (
            <button
              className="danger"
              onClick={() => remove(Object.keys(copies))}
            >
              Eliminar selección
            </button>
          )}
        </div>
      )}
      {removing && (
        <Removal
          codes={removing}
          close={() => remove(undefined)}
          done={() => {
            remove(undefined);
            clear?.();
            notify(
              removing.length === 1
                ? "Producto eliminado correctamente. El código " +
                    removing[0] +
                    " está disponible nuevamente."
                : "Códigos liberados · " + removing.join(", "),
            );
          }}
        />
      )}
      {operation && (
        <Modal
          title={labels[operation.action]}
          close={() => confirm(undefined)}
        >
          <p>{operation.codes.join(", ")}</p>
          <p>La operación se aplica a toda la selección o a ninguna ficha.</p>
          <ErrorBox error={save.error} />
          <button
            disabled={save.isPending}
            onClick={() => save.mutate(operation)}
          >
            Confirmar
          </button>
        </Modal>
      )}
      <div className="actions filters">
        <label className="search">
          <Search />
          <input
            aria-label="Buscar productos"
            onKeyDown={(e) => {
              if (
                e.key === "Enter" &&
                /^\d{8}$/.test(e.currentTarget.value.trim())
              ) {
                e.preventDefault();
                change("q", e.currentTarget.value.trim());
                e.currentTarget.select();
              }
            }}
            placeholder="Código, marca o modelo"
            value={params.get("q") || ""}
            onChange={(e) => change("q", e.target.value)}
          />
        </label>
        {!printing && (
          <>
            {(["marca", "categoria"] as const).map((k) => (
              <input
                key={k}
                aria-label={fields[k]}
                placeholder={fields[k] + " exacta"}
                value={params.get(k) || ""}
                onChange={(e) => change(k, e.target.value)}
              />
            ))}
            <select
              aria-label="Estado"
              value={query.get("status")!}
              onChange={(e) => {
                clear?.();
                change("status", e.target.value);
              }}
            >
              <option value="all">Activos y archivados</option>
              <option value="active">Activos</option>
              <option value="inactive">Archivados</option>
            </select>
          </>
        )}
      </div>
      {!data ? (
        <Load error={error} />
      ) : !data.items.length ? (
        <Empty>
          Sin productos para mostrar.{" "}
          <button onClick={() => set({})}>Limpiar filtros</button>
        </Empty>
      ) : (
        <>
          <div className="scroll">
            <table>
              <thead>
                <tr>
                  <th>Elegir</th>
                  {[
                    "codigo",
                    "marca",
                    "modelo",
                    ...(!printing ? ["categoria", "precio"] : []),
                  ].map((k) => (
                    <th key={k}>
                      <button
                        className="sort"
                        onClick={() => {
                          const next = new URLSearchParams(params);
                          next.set("sort", k);
                          next.set(
                            "order",
                            params.get("sort") === k &&
                              params.get("order") !== "desc"
                              ? "desc"
                              : "asc",
                          );
                          next.delete("page");
                          set(next);
                        }}
                      >
                        {k === "precio"
                          ? "Venta unitaria"
                          : fields[k as keyof typeof fields]}
                        {params.get("sort") === k ? (
                          params.get("order") === "desc" ? (
                            " ↓"
                          ) : (
                            " ↑"
                          )
                        ) : (
                          <ArrowUpDown />
                        )}
                      </button>
                    </th>
                  ))}
                  {!printing &&
                    columns.map((k) => (
                      <th key={k}>
                        {k === "Costo"
                          ? "Costo unitario"
                          : k === "Ganancia"
                            ? "Ganancia unitaria"
                            : k}
                      </th>
                    ))}
                  <th>Impresión</th>
                  {!printing && (
                    <>
                      <th>Estado</th>
                      <th className="row-tools">Acciones</th>
                    </>
                  )}
                </tr>
              </thead>
              <tbody>
                {data.items.map((p) => (
                  <tr key={p.codigo}>
                    <td>
                      <input
                        type="checkbox"
                        aria-label={"Elegir " + p.codigo}
                        disabled={printing && !p.active}
                        checked={p.codigo in copies}
                        onChange={() => select(p)}
                      />
                    </td>
                    <td>
                      <Link className="textlink" to={"/products/" + p.codigo}>
                        {p.codigo}
                      </Link>
                    </td>
                    <td>{p.marca}</td>
                    <td>
                      {p.modelo}
                      <small>
                        {[p.color, p.talla].filter(Boolean).join(" · ")}
                      </small>
                    </td>
                    {!printing && (
                      <>
                        <td>{p.categoria}</td>
                        <td className="whitespace-nowrap">{money(p.precio)}</td>
                      </>
                    )}
                    {!printing &&
                      columns.map((k) => (
                        <td key={k}>
                          {k === "Costo"
                            ? p.cost == null
                              ? "—"
                              : money(String(p.cost / 100))
                            : k === "Ganancia"
                              ? p.profit == null
                                ? "—"
                                : money(p.profit)
                              : k === "Margen"
                                ? p.margin == null
                                  ? "—"
                                  : p.margin + " %"
                                : k === "Stock"
                                  ? p.stock
                                  : k === "Color"
                                    ? p.color
                                    : p.talla}
                        </td>
                      ))}
                    <td>
                      {p.print_warning ? (
                        <span className="warn" title={p.print_warning}>
                          <TriangleAlert />
                          Revisar
                        </span>
                      ) : (
                        <CheckCircle2
                          className="text-teal-700"
                          aria-label="Compatible"
                        />
                      )}
                    </td>
                    {!printing && (
                      <td>
                        <span className={p.active ? "badge" : "badge off"}>
                          {p.active ? "Activo" : "Archivado"}
                        </span>
                      </td>
                    )}
                    {!printing && actions(p)}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <div className="flex flex-wrap items-baseline justify-between">
            <p>
              {data.pagination.total}{" "}
              {data.pagination.total === 1 ? "variante" : "variantes"}
            </p>
            <Pager
              page={page}
              set={(p) => change("page", String(p))}
              next={page < data.pagination.pages}
            />
          </div>
        </>
      )}
    </section>
  );
}
export function toggle(copies: Copies, p: Product) {
  const next = { ...copies };
  if (p.codigo in next) delete next[p.codigo];
  else next[p.codigo] = p.copias;
  return next;
}
export function Catalog() {
  const [copies, set] = useState<Copies>({});
  const count = Object.keys(copies).length;
  return (
    <>
      <Heading
        title="Productos"
        sub="Gestiona las variantes y sus códigos comerciales."
      >
        {count > 0 && (
          <Link className="btn" state={{ copies }} to="/labels">
            <Tags />
            Generar etiquetas ({count})
          </Link>
        )}
        <Link className="btn" to="/products/import">
          <FileUp />
          Importar Excel
        </Link>
        <Link className="btn primary" to="/products/new">
          <Plus />
          Registrar montura
        </Link>
      </Heading>
      <ProductTable
        clear={() => set({})}
        copies={copies}
        select={(p) => set(toggle(copies, p))}
      />
    </>
  );
}
export function Detail() {
  const { code } = useParams();
  const path = "/products/" + code;
  const { data: p, error } = useRead<Product>(path);
  const [modal, show] = useState(false);
  const save = useSave(
    (active: boolean) =>
      request(
        active ? path : path + "/restore",
        undefined,
        active ? "DELETE" : "POST",
      ),
    () => {
      show(false);
      notify("Estado actualizado");
    },
  );
  if (!p) return <Load error={error} />;
  const action = p.active ? "Desactivar" : "Restaurar";
  return (
    <>
      <Heading
        title={p.marca + " " + p.modelo}
        sub={"Código " + p.codigo + " · " + (p.active ? "Activo" : "Archivado")}
      >
        <Link className="btn" to={"/products/new?from=" + code}>
          <Copy />
          Duplicar variante
        </Link>
        {p.active && (
          <>
            <Link className="btn" to={path + "/edit"}>
              <Pencil />
              Editar
            </Link>
            <Link
              className="btn primary"
              to="/labels"
              state={{ copies: { [p.codigo]: p.copias } }}
            >
              <Tags />
              Etiquetas
            </Link>
          </>
        )}
      </Heading>
      <section className="panel">
        <dl className="formgrid">
          {keys.map((k) => (
            <div key={k}>
              <dt>{fields[k]}</dt>
              <dd>{k === "precio" ? money(p.precio) : p[k] || "—"}</dd>
            </div>
          ))}
          <div>
            <dt>Stock actual</dt>
            <dd>{p.stock}</dd>
          </div>
          <div>
            <dt>Costo unitario</dt>
            <dd>
              {p.cost == null ? "Desconocido" : money(String(p.cost / 100))}
            </dd>
          </div>
          <div>
            <dt>Margen bruto</dt>
            <dd>{p.margin == null ? "—" : p.margin + " %"}</dd>
          </div>
        </dl>
        <p className={p.print_warning ? "error" : "badge"}>
          {p.print_warning || "Impresión compatible"}
        </p>
        <div className="actions mt-6">
          <button onClick={() => show(true)}>{action}</button>
          <Link className="textlink" to="/products">
            Volver al catálogo
          </Link>
        </div>
      </section>
      {modal && (
        <Modal title={action + " variante"} close={() => show(false)}>
          <p>Se conservarán el código y el historial de existencias.</p>
          <ErrorBox error={save.error} />
          <button
            className="primary mt-5"
            disabled={save.isPending}
            onClick={() => save.mutate(p.active)}
          >
            Confirmar
          </button>
        </Modal>
      )}
    </>
  );
}
const required = z.string().trim().min(1, "Completa este campo");
const schema = z.object({
  codigo: required,
  categoria: required,
  marca: required,
  modelo: required,
  color: z.string(),
  talla: z.string(),
  precio: required,
  copias: required,
  unit_cost: z.string(),
  quantity: z
    .string()
    .regex(/^\d{1,9}$/, "Ingresa una cantidad entera de 0 a 999999999"),
  reason: z.string(),
});
type Form = z.infer<typeof schema>;
export function Editor({ edit = false }: { edit?: boolean }) {
  const { code } = useParams();
  const [params] = useSearchParams();
  const source = edit ? code : params.get("from");
  return source ? (
    <Existing key={source + String(edit)} code={source} edit={edit} />
  ) : (
    <ProductForm />
  );
}
function Existing({ code, edit }: { code: string; edit: boolean }) {
  const { data, error } = useRead<Product>(
    "/products/" + encodeURIComponent(code),
  );
  return data ? (
    <ProductForm product={data} edit={edit} />
  ) : (
    <Load error={error} />
  );
}
function ProductForm({
  product,
  edit = false,
}: {
  product?: Product;
  edit?: boolean;
}) {
  const navigate = useNavigate();
  const [initialStock] = useState(product?.stock ?? 0);
  const defaults = Object.fromEntries(
    keys.map((k) => [k, String(product?.[k] ?? (k === "copias" ? 1 : ""))]),
  );
  const {
    register,
    handleSubmit,
    control,
    formState: { errors, dirtyFields, isDirty },
  } = useForm<Form>({
    resolver: zodResolver(schema),
    defaultValues: {
      ...defaults,
      unit_cost: product?.cost == null ? "" : (product.cost / 100).toFixed(2),
      quantity: String(edit ? initialStock : 0),
      reason: "",
      codigo: edit ? product?.codigo : "",
    },
  });
  const [price, cost, quantity, reason] = useWatch({
    control,
    name: ["precio", "unit_cost", "quantity", "reason"],
  });
  const metrics = estimate(price ?? "", cost ?? "", quantity ?? "");
  const adjust = edit && Number(quantity) !== initialStock;
  const save = useSave(
    (data: Form) => {
      const { quantity, unit_cost, reason, ...commercial } = data;
      if (!edit)
        return request<Product>("/products", {
          ...commercial,
          initial_quantity: Number(quantity),
          ...(unit_cost.trim() ? { unit_cost } : {}),
        });
      const changes = Object.fromEntries(
        keys
          .filter((k) => k !== "codigo" && dirtyFields[k])
          .map((k) => [k, data[k]]),
      );
      return request<Product>(
        "/products/" + data.codigo,
        {
          ...changes,
          ...(dirtyFields.unit_cost
            ? { unit_cost: unit_cost.trim() || null }
            : {}),
          ...(adjust
            ? {
                physical_quantity: Number(quantity),
                expected_stock: initialStock,
                reason,
              }
            : {}),
        },
        "PATCH",
      );
    },
    (p) => {
      notify("Producto guardado");
      navigate("/products/" + p.codigo);
    },
  );
  return (
    <>
      <Heading
        title={
          edit
            ? "Editar producto"
            : product
              ? "Nueva variante"
              : "Registrar montura"
        }
        sub="Usa el código oficial de ocho dígitos, incluidos los ceros iniciales."
      />
      <form
        className="panel product-editor"
        onSubmit={handleSubmit((v) => save.mutate(v))}
      >
        <h2>Información del producto</h2>
        <div className="formgrid">
          {keys
            .filter((k) => k !== "precio" && k !== "copias")
            .map((k) => (
              <label key={k}>
                {fields[k]}
                {["talla", "color"].includes(k) ? " (opcional)" : ""}
                <input
                  {...register(k)}
                  readOnly={edit && k === "codigo"}
                  inputMode={k === "codigo" ? "numeric" : "text"}
                />
                {errors[k] && (
                  <small className="warn">{errors[k]?.message}</small>
                )}
              </label>
            ))}
        </div>
        <h2>Información económica</h2>
        <div className="formgrid">
          <label>
            Precio de costo unitario (S/)
            <input
              inputMode="decimal"
              placeholder="Desconocido"
              {...register("unit_cost")}
            />
          </label>
          <label>
            Precio de venta unitario (S/)
            <input inputMode="decimal" {...register("precio")} />
            <small className="warn">{errors.precio?.message}</small>
          </label>
        </div>
        <h2>
          {edit
            ? "Inventario · Stock actual " + initialStock
            : "Inventario inicial"}
        </h2>
        <div className="formgrid">
          <label>
            {edit ? "Nuevo stock físico" : "Cantidad inicial"}
            <input inputMode="numeric" {...register("quantity")} />
            <small className="warn">{errors.quantity?.message}</small>
          </label>
          {adjust && (
            <label>
              Motivo del ajuste (
              {Number(quantity) - Number(initialStock) > 0 ? "+" : ""}
              {Number(quantity) - Number(initialStock)})
              <input required maxLength={160} {...register("reason")} />
            </label>
          )}
        </div>
        <div className="economic-cards">
          {Object.entries({
            "Ganancia unitaria": metrics.profit,
            "Margen bruto": metrics.margin,
            Inversión: metrics.investment,
            "Venta potencial": metrics.potential,
            "Ganancia total potencial": metrics.totalProfit,
          }).map(([title, value]) => (
            <div key={title}>
              {title}
              <strong>{value}</strong>
            </div>
          ))}
        </div>
        <h2>Impresión de etiquetas</h2>
        <label>
          Copias de etiqueta
          <input className="ml-3" inputMode="numeric" {...register("copias")} />
          <small className="warn">{errors.copias?.message}</small>
        </label>
        <ErrorBox error={save.error} />
        <div className="actions justify-end">
          <Link className="btn" to="/products">
            Cancelar
          </Link>
          <button
            className="primary"
            disabled={
              save.isPending ||
              (edit && !isDirty) ||
              (adjust && !reason?.trim())
            }
          >
            Guardar producto
          </button>
        </div>
      </form>
    </>
  );
}
