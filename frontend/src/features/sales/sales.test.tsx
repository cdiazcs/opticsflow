import { expect, it, afterEach } from "vitest";
import { render, cleanup, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { pen } from "./views";
import { Filters, useFilters } from "../analytics/reports";
afterEach(cleanup);
it("distingue cero de un dato pendiente", () => {
  expect(pen(null)).toEqual("Sin datos");
  expect(pen(0)).toContain("0.00");
  expect(pen(1234)).toContain("12.34");
});
function Ranges() {
  return <Filters {...useFilters()} />;
}
it("habilita fechas para el rango personalizado", async () => {
  render(
    <MemoryRouter>
      <Ranges />
    </MemoryRouter>,
  );
  await userEvent.selectOptions(screen.getByLabelText("Período"), "custom");
  expect(screen.getByLabelText("Hasta")).toBeTruthy();
  await userEvent.selectOptions(screen.getByLabelText("Período"), "30");
  expect(screen.queryByLabelText("Desde")).toBeNull();
});
