import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

export type Product = {
  codigo: string;
  categoria: string;
  marca: string;
  modelo: string;
  color: string;
  talla: string;
  precio: string;
  copias: number;
  active: boolean;
  profit?: string | null;
  margin?: string | null;
  print_warning: string;
  stock?: number;
  cost?: number | null;
};
export type Page = {
  items: Product[];
  pagination: { pages: number; total: number };
};
export type Copies = Record<string, number>;
export const money = (value: string) =>
  new Intl.NumberFormat("es-PE", { style: "currency", currency: "PEN" }).format(
    Number(value),
  );

class HttpError extends Error {
  constructor(
    message: string,
    public status: number,
  ) {
    super(message);
  }
}
const hints: Record<string, string> = {
  VARIANT_CONFLICT: "Esta variante ya existe o está desactivada.",
  PRODUCT_ALREADY_EXISTS: "El código ya está registrado.",
  INVALID_PRODUCT_STATE: "Revisa el estado de la variante.",
};
let session: Promise<string> | undefined;
async function token() {
  const r = await fetch("/session", { cache: "no-store" });
  if (!r.ok)
    throw new HttpError(
      "Sesión local deshabilitada. Revisa la configuración de la API.",
      r.status,
    );
  return (await r.json()).token as string;
}
export async function request<T>(
  path: string,
  body?: unknown,
  method = body === undefined ? "GET" : "POST",
  signal?: AbortSignal,
  binary = false,
): Promise<T> {
  const form = body instanceof FormData;
  session ??= token().catch((e) => {
    session = undefined;
    throw e;
  });
  const headers: Record<string, string> = { "X-FML": await session };
  if (!form && body !== undefined) headers["Content-Type"] = "application/json";
  const r = await fetch("/api/v1" + path, {
    method,
    headers,
    body: form ? body : JSON.stringify(body),
    signal,
  });
  if (!r.ok) {
    if (r.status === 403) session = undefined;
    const info = (await r.json().catch(() => null))?.error;
    throw new HttpError(
      hints[info?.code] ||
        info?.message ||
        "No se pudo completar la operación.",
      r.status,
    );
  }
  return (
    r.status === 204 ? undefined : binary ? await r.blob() : await r.json()
  ) as T;
}
export function useRead<T>(path: string) {
  return useQuery({
    queryKey: [path],
    queryFn: ({ signal }) => request<T>(path, undefined, "GET", signal),
    retry: (n, e) => n < 1 && (!(e instanceof HttpError) || e.status >= 500),
  });
}
export function notify(message: string) {
  window.dispatchEvent(new CustomEvent("toast", { detail: message }));
}
export function useSave<T, R>(
  action: (value: T) => Promise<R>,
  success: (data: R) => void,
) {
  const cache = useQueryClient();
  return useMutation({
    mutationFn: action,
    onSuccess: (data) => {
      void cache.invalidateQueries();
      success(data);
    },
  });
}
