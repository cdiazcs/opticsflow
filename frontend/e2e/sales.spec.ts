import { test, expect } from "@playwright/test";
test("Venta operativa, devolución, informe histórico y análisis", async ({
  page,
  request,
}) => {
  const { token } = await (await request.get("/session")).json();
  const headers = { "X-FML": token };
  const code = "00009081";
  const date = new Intl.DateTimeFormat("sv-SE", {
    timeZone: "America/Lima",
  }).format(new Date());
  const post = (path: string, data: object) =>
    request.post("/api/v1/" + path, { headers, data });
  expect(
    (
      await post("products", {
        codigo: code,
        marca: "LUMEN",
        modelo: "NUBE",
        categoria: "DEMO",
        precio: "85.20",
      })
    ).status(),
  ).toBe(201);
  expect(
    (
      await post("inventory/movements", {
        code,
        kind: "INITIAL_STOCK",
        quantity: 10,
        key: crypto.randomUUID(),
        reason: "Conteo de prueba",
      })
    ).ok(),
  ).toBeTruthy();
  const stock = async () =>
    (await (await request.get("/api/v1/inventory/" + code, { headers })).json())
      .balance;
  await page.goto("/sales/new");
  await page.getByLabel("Escanear o buscar").fill(code);
  await page.getByLabel("Escanear o buscar").press("Enter");
  await page.getByLabel("Unidades", { exact: true }).fill("3");
  for (const [name, value] of Object.entries({
    "Número de documento": "TEST-01",
    Sucursal: "Centro",
    "Impuesto total": "0",
    Cobrado: "100",
    "Costo histórico unitario": "46.20",
  }))
    await page.getByLabel(name, { exact: true }).fill(value);
  await page.getByText("Guardar borrador").click();
  await page.getByText("Confirmar venta").click();
  await page.getByText("Confirmar operación").click();
  await expect(page.getByText("Registrar devolución")).toBeVisible();
  expect(await stock()).toBe(7);
  await post(new URL(page.url()).pathname.slice(1) + "/confirm", {});
  expect(await stock()).toBe(7);
  await page.getByText("Registrar devolución").click();
  await page.getByLabel("Unidades de " + code).fill("1");
  await page.getByLabel("Motivo").fill("Cambio de variante");
  await page.getByLabel("Aptas para reventa").check();
  await page.getByText("Confirmar operación").click();
  await expect(page.getByText(/Reintegradas/)).toBeVisible();
  expect(await stock()).toBe(8);
  await page.goto("/sales/import");
  const csv =
    "Documento;Tipo;Fecha;Sucursal;Moneda;Código;Cantidad;Precio;IGV;Costo histórico;Cobrado\nEX-02;TICKET;" +
    date +
    ";Centro;PEN;" +
    code +
    ";2;100;0;52;200";
  await page.getByLabel("Reporte de ventas").setInputFiles({
    name: "demo.csv",
    mimeType: "text/csv",
    buffer: Buffer.from(csv),
  });
  await page.getByRole("button", { name: "CSV", exact: true }).click();
  await page.getByText("Validar reporte").click();
  await page.getByText("Confirmar importación").click();
  await page.getByText("Procesar reporte").click();
  await expect(page.getByText("Importación procesada")).toBeVisible();
  expect(await stock()).toBe(8);
  await page.setViewportSize({ width: 1440, height: 1200 });
  await page.goto("/analytics");
  await expect(page.getByText("Evolución de ventas")).toBeVisible();
  await expect(
    page.getByText("370.40", { exact: false }).first(),
  ).toBeVisible();
  await page.getByLabel("Agrupación temporal").selectOption("bimester");
  await expect(page.getByRole("cell", { name: /\d{4}-B/ })).toBeVisible();
  const download = page.waitForEvent("download");
  await page.getByRole("button", { name: "Excel", exact: true }).click();
  expect(await (await download).failure()).toBeNull();
  await page.goto("/analytics/products");
  await page.getByLabel("ABC", { exact: true }).check();
  await expect(
    page.getByRole("cell", { name: "A", exact: true }),
  ).toBeVisible();
  await page.goto("/replenishment");
  await page.getByLabel("code", { exact: true }).fill(code);
  await page.getByLabel("Elegir " + code).check();
  await page.getByLabel("Ajustar " + code).fill("3");
  await page.goto("/dashboard");
  await expect(
    page.getByText("370.40", { exact: false }).first(),
  ).toBeVisible();
  await page.evaluate(() => document.fonts.ready);
  await page.screenshot({ path: "test-results/day6.png", fullPage: true });
});

test("histórico parcial, reversión y corrección", async ({ page }) => {
  await page.goto("/sales/import");
  await page.getByLabel("PRECIO_UNITARIO").selectOption("FINAL");
  await page.getByLabel("Reporte de ventas").setInputFiles({
    name: "ventas.csv",
    mimeType: "text/csv",
    buffer: Buffer.from("FECHA;NUMERO;PRECIO_UNITARIO\n2024-01-03;000001;325"),
  });
  await page.getByRole("button", { name: "CSV", exact: true }).click();
  await page.getByText("Validar reporte").click();
  await expect(page.getByText("Información parcial")).toBeVisible();
  await page.getByText("Confirmar importación").click();
  await page.getByText("Procesar reporte").click();
  await expect(page.getByText("Importación procesada")).toBeVisible();
  await page
    .locator("summary")
    .filter({ hasText: "Ventas históricas" })
    .first()
    .click();
  page.once("dialog", (d) => d.accept());
  await page.getByText("Revertir lote").first().click();
  await page.getByText("Completar datos y volver a validar").first().click();
  await expect(page.getByLabel("Documento 2", { exact: true })).toHaveValue(
    "000001",
  );
});
