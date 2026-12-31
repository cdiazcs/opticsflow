import { useState } from "react";
import { Plus } from "lucide-react";
import { request, useRead, useSave, notify } from "../../api";
import { Modal, ErrorBox } from "../../components/ui";
import { type Supplier } from "./types";
export function SupplierForm({
  seed,
  close,
  done,
}: {
  seed?: Partial<Supplier>;
  close: () => void;
  done: (s: Supplier) => void;
}) {
  const save = useSave(
    (data: object) =>
      request<Supplier>(
        seed?.id ? "/suppliers/" + seed.id : "/suppliers",
        data,
        seed?.id ? "PATCH" : "POST",
      ),
    (s) => {
      notify("Proveedor guardado");
      done(s);
      close();
    },
  );
  return (
    <Modal
      title={seed?.id ? "Editar proveedor" : "Nuevo proveedor"}
      close={close}
    >
      <form
        className="grid gap-4"
        onSubmit={(e) => {
          e.preventDefault();
          const fd = new FormData(e.currentTarget);
          save.mutate({ ...Object.fromEntries(fd), active: fd.has("active") });
        }}
      >
        <label>
          RUC
          <input
            name="ruc"
            pattern="[0-9]{11}"
            disabled={!!seed?.id}
            defaultValue={seed?.ruc}
            required
          />
        </label>
        <label>
          Razón social
          <input name="name" required defaultValue={seed?.name} />
        </label>
        <label>
          Nombre comercial
          <input name="trade_name" defaultValue={seed?.trade_name} />
        </label>
        <label>
          Contacto
          <input name="contact" defaultValue={seed?.contact} />
        </label>
        <label className="actions">
          <input
            type="checkbox"
            name="active"
            defaultChecked={seed?.active ?? true}
          />
          Activo
        </label>
        <ErrorBox error={save.error} />
        <button className="primary" disabled={save.isPending}>
          Guardar proveedor
        </button>
      </form>
    </Modal>
  );
}
export function SupplierSelect({
  value,
  onChange,
  seed,
  create = false,
}: {
  value: string;
  onChange: (id: string) => void;
  seed?: Partial<Supplier>;
  create?: boolean;
}) {
  const [query, set] = useState(seed?.ruc || "");
  const [adding, add] = useState(false);
  const { data, error } = useRead<Supplier[]>(
    "/suppliers?q=" + encodeURIComponent(query),
  );
  return (
    <div className="actions">
      <input
        aria-label="Buscar proveedor"
        placeholder="RUC o razón social"
        value={query}
        onChange={(e) => set(e.target.value)}
      />
      <select
        aria-label="Proveedor"
        value={value}
        onChange={(e) => onChange(e.target.value)}
      >
        <option value="">
          {create ? "Elige proveedor" : "Todos los proveedores"}
        </option>
        {value && !data?.some((s) => s.id === value) && (
          <option value={value}>
            {seed?.name || "Proveedor seleccionado"}
          </option>
        )}
        {data?.map((s) => (
          <option key={s.id} value={s.id} disabled={create && !s.active}>
            {s.name} · {s.ruc}
          </option>
        ))}
      </select>
      {create && (
        <button onClick={() => add(true)}>
          <Plus />
          Nuevo proveedor
        </button>
      )}
      <ErrorBox error={error} />
      {adding && (
        <SupplierForm
          close={() => add(false)}
          seed={seed?.id ? undefined : seed}
          done={(s) => {
            set(s.ruc);
            onChange(s.id);
          }}
        />
      )}
    </div>
  );
}
