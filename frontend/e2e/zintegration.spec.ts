import { test, expect } from "@playwright/test";
import { execFileSync } from "node:child_process";
import { resolve } from "node:path";

test("Registro integrado, cinco etiquetas y retiro", async ({ page }) => {
  await page.setViewportSize({ width: 1560, height: 1100 });
  await page.goto("/products/new");
  const code = "00006710";
  for (const [name, value] of Object.entries({
    codigo: code,
    categoria: "MUJER",
    marca: "DEMO",
    modelo: "SOL 67",
    color: "AZUL",
    talla: "52",
    unit_cost: "100",
    precio: "250",
    quantity: "10",
    copias: "5",
  }))
    await page.locator("input[name=" + name + "]").fill(value);
  await expect(page.getByText("60.00 %")).toBeVisible();
  await expect(page.getByText("S/ 1,500.00")).toBeVisible();
  await page.screenshot({ path: "test-results/manual67.png", fullPage: true });
  await page.getByText("Guardar producto").click();
  await expect(page.getByText("Impresión compatible")).toBeVisible();
  await page.goto("/labels?q=" + code);
  await page.getByLabel("Elegir " + code).check();
  await expect(page.getByLabel("Copias " + code)).toHaveValue("5");
  const pdf = page.waitForEvent("download");
  await page.getByText("Descargar PDF").click();
  expect(await (await pdf).failure()).toBeNull();
  await page.goto("/products?q=" + code);
  await page.getByTitle("Eliminar producto").click();
  const modal = page.getByRole("dialog");
  await expect(modal).toContainText("10 unidades");
  await modal.getByLabel("Motivo de la baja").fill("Prueba de integración");
  await modal.getByRole("checkbox").check();
  await modal.getByText("Confirmar eliminación").click();
  await expect(modal).toHaveCount(0);
  await page.goto("/inventory");
  await expect(page.getByText("Mover", { exact: true }).first()).toBeVisible();
  await expect(page.getByText(code)).toHaveCount(0);
  await page.screenshot({
    path: "test-results/inventory67.png",
    fullPage: true,
  });
});

test("RlProductos sintético en ambos módulos", async ({ page }) => {
  const book = execFileSync(resolve("../.venv/bin/python"), [
    "-B",
    "-c",
    `from openpyxl import Workbook
import sys
w=Workbook()
s=w.active
for i in range(9):s.append(["Demostración"])
s.append(["CODIGO","DESCRIPCION","STOCK","PVENTA","MARCA","MODELO","PRESENTACION","UPCOMPRA","TOTAL COSTO"])
s.append([1274,"MONTURA MUJER",2,850,"RAYBAN","RB8908","UND",433,866])
w.save(sys.stdout.buffer)`,
  ]);
  const file = {
    name: "RlProductos.xlsx",
    mimeType:
      "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    buffer: book,
  };
  await page.setViewportSize({ width: 2100, height: 1200 });
  await page.goto("/products/import");
  await page.getByLabel("Modalidad").selectOption("both");
  await page.getByLabel("Fecha de corte", { exact: true }).fill("2025-01-01");
  await page.getByLabel("Archivo Excel").setInputFiles(file);
  await page.getByRole("button", { name: "Sheet" }).click();
  await expect(page.getByLabel("Copias de etiqueta fila 11")).toHaveValue("1");
  const qty = page.getByLabel("Cantidad fila 11");
  await qty.fill("3");
  await expect(page.getByText(/difiere de TOTAL/)).toBeVisible();
  await qty.fill("2");
  const summary = page.getByTestId("summary");
  await expect(summary).toContainText("866.00");
  await expect(summary).toContainText("834.00");
  await page.screenshot({ path: "test-results/import67.png", fullPage: true });
  await summary.screenshot({ path: "test-results/summary67.png" });
  await page.getByText("Confirmar importación").click();
  await page.getByRole("button", { name: "Guardar lote" }).click();
  await expect(page.getByText("Importación finalizada")).toBeVisible();
  await page.goto("/inventory/import");
  await page.getByLabel("Fecha de corte", { exact: true }).fill("2025-01-01");
  await page.locator('input[type="file"]').setInputFiles(file);
  await page.getByLabel(/2 · Hoja/).selectOption("Sheet");
  await page.getByText("Detectar columnas").click();
  await page.getByText(/4 · Conciliar/).click();
  await expect(page.getByText("Ya registrado")).toBeVisible();
  await page.goto("/inventory?code=00001274");
  await expect(
    page.getByRole("cell", { name: "2", exact: true }),
  ).toBeVisible();
});
