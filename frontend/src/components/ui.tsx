import { useEffect, useRef, type ReactNode } from "react";
import {
  AlertTriangle,
  ChevronLeft,
  ChevronRight,
  Inbox,
  X,
} from "lucide-react";
export function Heading({
  title,
  sub,
  children,
}: {
  title: string;
  sub: string;
  children?: ReactNode;
}) {
  return (
    <div className="heading">
      <div>
        <h1>{title}</h1>
        <p>{sub}</p>
      </div>
      <div className="actions">{children}</div>
    </div>
  );
}
export function ErrorBox({ error }: { error: Error | null }) {
  return error ? (
    <div className="error" role="alert">
      <AlertTriangle size={17} />
      {error instanceof TypeError
        ? "No se pudo conectar con la API. Revisa el servidor."
        : error.message}
    </div>
  ) : null;
}
export function Load({ error }: { error: Error | null }) {
  return error ? (
    <ErrorBox error={error} />
  ) : (
    <div role="status" className="panel animate-pulse h-40">
      Cargando…
    </div>
  );
}
export function Empty({ children }: { children: ReactNode }) {
  return (
    <div className="empty">
      <Inbox />
      {children}
    </div>
  );
}
export function Pager({
  page,
  set,
  next,
}: {
  page: number;
  set: (p: number) => void;
  next: boolean;
}) {
  return (
    <div className="actions justify-end mt-4">
      <button
        aria-label="Anterior"
        disabled={page <= 1}
        onClick={() => set(page - 1)}
      >
        <ChevronLeft />
      </button>
      Página {page}
      <button
        aria-label="Siguiente"
        disabled={!next}
        onClick={() => set(page + 1)}
      >
        <ChevronRight />
      </button>
    </div>
  );
}
export function Modal({
  title,
  close,
  children,
}: {
  title: string;
  close: () => void;
  children: ReactNode;
}) {
  const ref = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    ref.current?.showModal();
  }, []);
  return (
    <dialog ref={ref} aria-label={title} onCancel={close}>
      <div className="flex justify-between items-center mb-4">
        <h2>{title}</h2>
        <button aria-label="Cerrar" onClick={close}>
          <X />
        </button>
      </div>
      {children}
    </dialog>
  );
}
