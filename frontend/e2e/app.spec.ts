import { test, expect } from "@playwright/test";
test("Catálogo, impresión, inventario y navegación móvil", async ({ page }) => {
  await page.goto("/");
  await expect(
    page.getByText("Aún no hay movimientos de inventario."),
  ).toBeVisible();
  await page.getByText("Registrar montura").click();
  await page.getByText("Guardar producto").click();
  await expect(page.getByText("Completa este campo").first()).toBeVisible();
  for (const [name, value] of Object.entries({
    codigo: "00007654",
    marca: "MUESTRA",
    modelo: "TERRA",
    categoria: "UNISEX",
    precio: "105.70",
  }))
    await page.locator("input[name=" + name + "]").fill(value);
  await page.getByText("Guardar producto").click();
  await expect(page.getByText("Impresión compatible")).toBeVisible();
  await page.getByText("Editar", { exact: true }).click();
  await page.locator("input[name=color]").fill("verde");
  await page.getByText("Guardar producto").click();
  await expect(page.getByText("VERDE", { exact: true })).toBeVisible();
  for (const label of ["Desactivar", "Restaurar"]) {
    await page.getByRole("button", { name: label }).click();
    await page.getByRole("button", { name: "Confirmar" }).click();
  }
  await expect(page.getByRole("button", { name: "Desactivar" })).toBeVisible();
  await page.getByText("Volver al catálogo").click();
  await page.getByLabel("Elegir 00007654").check();
  await page.getByText("Generar etiquetas (1)").click();
  await expect(page.getByAltText("Vista previa 00007654")).toBeVisible();
  await page.getByLabel("Copias 00007654").fill("2");
  for (const name of [
    "PDF de prueba · 1 copia",
    "Descargar PDF",
    "Exportar ZPL",
  ]) {
    const pending = page.waitForEvent("download");
    await page.getByText(name).click();
    expect(await (await pending).failure()).toBeNull();
  }
  await page.getByText("Inventario", { exact: true }).click();
  await page.getByText("Mover", { exact: true }).click();
  await page.getByLabel("Unidades físicas").fill("8");
  await page.getByLabel("Motivo").fill("Conteo sintético");
  await page.getByText("Confirmar movimiento").click();
  await expect(page.getByText("8", { exact: true })).toBeVisible();
  await page.setViewportSize({ width: 390, height: 844 });
  await page.getByLabel("Menú", { exact: true }).click();
  await page.getByText("Dashboard", { exact: true }).first().click();
  await expect(page.getByText("Conteo sintético")).toBeVisible();
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(
    390,
  );
});
test("Excel y resumen de datos de demostración", async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 1200 });
  await page.goto("/products/import");
  await page
    .getByLabel("Archivo Excel")
    .setInputFiles("../ejemplos/Monturas.xlsx");
  await page.getByRole("button", { name: "Monturas", exact: true }).click();
  const brand = page.getByLabel(/^Marca fila/).first();
  const original = await brand.inputValue();
  await brand.fill("");
  await page.getByText("Validar filas").click();
  await expect(page.getByText("Incompletos · 1")).toBeVisible();
  await brand.fill(original);
  await page.getByText("Validar filas").click();
  await page.getByText("Confirmar importación").click();
  await page.getByRole("button", { name: "Guardar lote" }).click();
  await expect(page.getByText(/Importación finalizada/)).toBeVisible();
  await page.getByText("Dashboard", { exact: true }).first().click();
  await expect(page.getByText("Productos por marca")).toBeVisible();
  await expect(page.locator(".recharts-bar-rectangle").first()).toBeVisible();
  await page.evaluate(() => document.fonts.ready);
  await page.screenshot({ path: "test-results/dashboard.png", fullPage: true });
  await page.setViewportSize({ width: 390, height: 844 });
  await page.screenshot({ path: "test-results/mobile.png", fullPage: true });
});
