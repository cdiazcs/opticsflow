import { resolve } from "node:path";
import { test, expect } from "@playwright/test";
import { execFileSync } from "node:child_process";
test("Apertura sintética, protección de stock, propuesta y configuración", async ({
  page,
}) => {
  const code = "00009876";
  const book = execFileSync(resolve("../.venv/bin/python"), [
    "-B",
    "-c",
    `from openpyxl import Workbook
import sys
w=Workbook()
w.active.append(["Codigo","Marca","Modelo","Categoria","Precio","Costo","Cantidad"])
w.active.append([9876,"VISTA","LAGO","DEMO",70,21,100])
w.save(sys.stdout.buffer)`,
  ]);
  await page.goto("/inventory/import");
  await page.getByLabel("Fecha de corte", { exact: true }).fill("2025-01-01");
  await page.locator('input[type="file"]').setInputFiles({
    name: "sintetico.xlsx",
    mimeType:
      "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    buffer: book,
  });
  await page.getByLabel(/2 · Hoja/).selectOption("Sheet");
  await page.getByText("Detectar columnas").click();
  await page.getByText(/4 · Conciliar/).click();
  await expect(page.getByLabel("Código 1", { exact: true })).toHaveValue(code);
  await page.getByText("Validar lote").click();
  await expect(page.getByText(/Unidades · 100/)).toBeVisible();
  await page
    .locator("details")
    .first()
    .evaluate((e) => e.removeAttribute("open"));
  await page.screenshot({ path: "test-results/opening.png", fullPage: true });
  page.once("dialog", (d) => d.accept());
  await page.getByText(/6 · Confirmar/).click();
  await expect(page.getByText(/7 · Resumen/)).toBeVisible();
  await page.goto("/products?q=" + code);
  await expect(page.getByTitle("Archivar", { exact: true })).toBeDisabled();
  await expect(page.getByTitle("Eliminar producto")).toBeEnabled();
  await page.screenshot({ path: "test-results/catalog.png", fullPage: true });
  await page.goto("/replenishment?code=" + code);
  await page.getByLabel("Elegir " + code).check();
  await page.getByLabel("Ajustar " + code).fill("3");
  await expect(page.getByText(/Presupuesto.*63/)).toBeVisible();
  await page.getByText("Crear borrador de compra").click();
  await expect(page.getByText("Guardar borrador")).toBeVisible();
  await expect(page.locator('input[value="00009876"]').first()).toBeVisible();
  await page.goto("/settings");
  await expect(page.getByText(/SQLite · Conectado/)).toBeVisible();
  await page.setViewportSize({ width: 390, height: 844 });
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(
    390,
  );
});
