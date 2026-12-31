import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { request, useSave, money } from "../api";
import { Modal, ErrorBox } from "../components/ui";

type Item = {
  code: string;
  brand: string;
  model: string;
  stock: number;
  cost: number | null;
  permanent: boolean;
  active: boolean;
  movement: number | null;
};
const base = "/products/removals/";
const amount = (cents: number) => money(String(cents / 100));

export function Removal({
  codes,
  close,
  done,
}: {
  codes: string[];
  close: () => void;
  done: () => void;
}) {
  const [key] = useState(() => crypto.randomUUID());
  const [reason, explain] = useState("");
  const [accepted, accept] = useState(false);
  const [phrase, type] = useState("");
  // Mantener fija la propuesta que el usuario está revisando.
  const preview = useQuery({
    queryKey: ["removal", key],
    queryFn: () => request<Item[]>(base + "preview", { codes }),
    staleTime: Infinity,
    gcTime: 0,
    retry: false,
  });
  const save = useSave(
    (items: Item[]) =>
      request(base + "confirm", {
        key,
        items,
        confirmed: true,
        reason: reason.trim(),
        write_off: accepted,
        phrase,
      }),
    done,
  );
  const items = preview.data ?? [];
  const units = items.reduce((s, r) => s + r.stock, 0);
  const unknown = items.reduce(
    (s, r) => s + (r.cost === null ? r.stock : 0),
    0,
  );
  const value = items.reduce((s, r) => s + r.stock * (r.cost ?? 0), 0);
  const bulk = codes.length > 1;
  const ready =
    items.length > 0 &&
    (!units || (reason.trim() && accepted && (!bulk || phrase === "ELIMINAR")));
  return (
    <Modal
      title={bulk ? "Eliminar selección" : "Eliminar producto"}
      close={() => {
        if (!save.isPending) close();
      }}
    >
      <div className="removal">
        {preview.isPending && <p>Consultando existencias…</p>}
        {preview.data && (
          <>
            <strong>
              {items.length} {bulk ? "productos" : "producto"} · {units}{" "}
              unidades · {unknown ? "Valor conocido" : "Valor de inventario"}{" "}
              {amount(value)}
            </strong>
            {!!unknown && (
              <p>
                {unknown} unidades sin costo registrado, excluidas del valor.
              </p>
            )}
            <div className="removal-list">
              {items.map((r) => (
                <div key={r.code}>
                  <div>
                    <strong>
                      {r.brand} · {r.model}
                    </strong>
                    <br />
                    {r.code} ·{" "}
                    {r.permanent ? "Borrado definitivo" : "Baja reversible"}
                  </div>
                  <div>
                    Stock actual · {r.stock}
                    <br />
                    {r.cost === null && r.stock
                      ? "Sin costo"
                      : amount((r.cost ?? 0) * r.stock)}
                  </div>
                </div>
              ))}
            </div>
            {items.some((r) => r.permanent) && (
              <p>
                Las fichas sin referencias se borrarán definitivamente. Esta
                acción es irreversible.
              </p>
            )}
            {items.some((r) => !r.permanent) && (
              <p>
                Se conserva el historial. Restaurar una ficha desde Eliminados
                no repone existencias.
              </p>
            )}
            {!!units && (
              <>
                <label>
                  Motivo de la baja
                  <input
                    required
                    maxLength={160}
                    value={reason}
                    onChange={(e) => explain(e.target.value)}
                  />
                </label>
                <label>
                  <input
                    type="checkbox"
                    checked={accepted}
                    onChange={(e) => accept(e.target.checked)}
                  />{" "}
                  Confirmo la salida de {units} unidades del inventario y su
                  registro en el Kardex.
                </label>
                {bulk && (
                  <label>
                    Escribe ELIMINAR para confirmar
                    <input
                      autoComplete="off"
                      value={phrase}
                      onChange={(e) => type(e.target.value)}
                    />
                  </label>
                )}
              </>
            )}
          </>
        )}
        <ErrorBox error={preview.error || save.error} />
        <div className="actions">
          <button disabled={save.isPending} onClick={close}>
            Cancelar
          </button>
          <button
            className="danger"
            disabled={!ready || save.isPending}
            onClick={() => save.mutate(items)}
          >
            Confirmar eliminación
          </button>
        </div>
      </div>
    </Modal>
  );
}
