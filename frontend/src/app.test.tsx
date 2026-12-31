import { describe, it, expect, vi, afterEach } from "vitest";
import { render, screen, cleanup } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { Catalog, Editor } from "./features/products";
import { Labels } from "./features/labels";
import { money } from "./api";

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});
function view(component: React.ReactNode, result: unknown = {}, status = 200) {
  const http = vi.fn(async (url: string) =>
    url === "/session"
      ? Response.json({ token: "demo" })
      : Response.json(result, { status }),
  );
  vi.stubGlobal("fetch", http);
  render(
    <QueryClientProvider client={new QueryClient()}>
      <MemoryRouter>{component}</MemoryRouter>
    </QueryClientProvider>,
  );
  return http;
}
describe("Interfaz de catálogo", () => {
  it("estado vacío y autorización", async () => {
    const http = view(<Catalog />, {
      items: [],
      pagination: { pages: 0, total: 0 },
    });
    await screen.findByText(/Sin productos/);
    expect(http).toHaveBeenCalledWith(
      expect.stringContaining("/products?"),
      expect.objectContaining({ headers: { "X-FML": "demo" } }),
    );
  });
  it("explica conflictos", async () => {
    view(<Catalog />, { error: { code: "VARIANT_CONFLICT" } }, 409);
    expect((await screen.findByRole("alert")).textContent).toContain(
      "variante ya existe",
    );
  });
  it("anuncia los campos requeridos antes de guardar", async () => {
    const http = view(<Editor />);
    await userEvent.click(screen.getByText("Guardar producto"));
    expect(
      (await screen.findAllByText("Completa este campo")).length,
    ).toBeGreaterThan(0);
    expect(http).not.toHaveBeenCalled();
  });
  it("conserva ceros iniciales al seleccionar etiquetas", async () => {
    vi.stubGlobal(
      "URL",
      class extends URL {
        static createObjectURL() {
          return "blob:demo";
        }
        static revokeObjectURL() {}
      },
    );
    view(<Labels />, {
      items: [
        {
          codigo: "00001234",
          marca: "DEMO",
          modelo: "R",
          copias: 2,
          active: true,
        },
      ],
      pagination: { pages: 1, total: 1 },
    });
    await userEvent.click(await screen.findByLabelText("Elegir 00001234"));
    await screen.findByAltText("Vista previa 00001234");
    expect(screen.getByText("2 etiquetas")).toBeTruthy();
  });
  it("presenta moneda peruana", () => {
    expect(money("105.20")).toMatch(/S\/\s*105.20/);
  });
});
