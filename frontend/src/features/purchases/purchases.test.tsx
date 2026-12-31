import { it, expect } from "vitest";
import { render, screen, cleanup } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { Orders } from "./views";
import { draft, line } from "./types";
it("mantiene color y número con ceros sin copiar metadatos del OCR al detalle", () => {
  const parsed = {
    color: "000",
    quantity: 12,
    original: "dato de trazabilidad",
  };
  const data = draft({ number: "000023", items: [line(parsed)] });
  expect(data.number).toBe("000023");
  expect(data.items[0].color).toBe("000");
  expect(data.items[0]).not.toHaveProperty("original");
  expect(data.items[0].allocations).toEqual([]);
});
it("presenta compras sin resultados y estado de anulación", () => {
  const { rerender } = render(
    <MemoryRouter>
      <Orders rows={[]} />
    </MemoryRouter>,
  );
  expect(screen.getByText("Sin compras para mostrar.")).toBeTruthy();
  rerender(
    <MemoryRouter>
      <Orders
        rows={[
          {
            id: "demo",
            series: "ZZ01",
            number: "004",
            issued: "2026-04-01",
            units: 1,
            supplier: "Demo",
            status: "CANCELLED",
            total: "1.20",
            currency: "PEN",
          },
        ]}
      />
    </MemoryRouter>,
  );
  expect(screen.getByText("Anulada")).toBeTruthy();
  cleanup();
});
