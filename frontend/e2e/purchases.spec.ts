import { test, expect } from "@playwright/test";

test("XML, conciliación, confirmación idempotente y doce etiquetas", async ({
  page,
  request,
}) => {
  const { token } = await (await request.get("/session")).json();
  const headers = { "X-FML": token };
  const base = "/api/v1/";
  const result = await request.post(base + "products", {
    headers,
    data: {
      codigo: "00006123",
      categoria: "DEMO",
      marca: "MUESTRA",
      modelo: "NORTE",
      precio: "31.50",
    },
  });
  expect(result.status()).toBe(201);
  await page.setViewportSize({ width: 1440, height: 1000 });
  await page.goto("/purchases/import");
  await page.getByLabel("Archivo de factura").setInputFiles({
    name: "demo.xml",
    mimeType: "application/xml",
    buffer:
      Buffer.from(`<Invoice xmlns="urn:oasis:names:specification:ubl:schema:xsd:Invoice-2">
<ID>ZZ01-000042</ID><InvoiceTypeCode>01</InvoiceTypeCode><DocumentCurrencyCode>PEN</DocumentCurrencyCode>
<IssueDate>2026-05-12</IssueDate>
<AccountingSupplierParty><Party><PartyIdentification><ID>00000000002</ID></PartyIdentification><PartyLegalEntity><RegistrationName>Proveedor demo</RegistrationName></PartyLegalEntity></Party></AccountingSupplierParty>
<InvoiceLine><InvoicedQuantity unitCode="NIU">12</InvoicedQuantity><Item><Description>Montura de demostración</Description><SellersItemIdentification><ID>NORTE</ID></SellersItemIdentification></Item><LineExtensionAmount>120</LineExtensionAmount><Price><PriceAmount>10</PriceAmount></Price><TaxTotal><TaxAmount>12</TaxAmount></TaxTotal></InvoiceLine>
<TaxTotal><TaxAmount>12</TaxAmount></TaxTotal><LegalMonetaryTotal><LineExtensionAmount>120</LineExtensionAmount><PayableAmount>132</PayableAmount></LegalMonetaryTotal></Invoice>`),
  });
  await page.getByText("Nuevo proveedor").click();
  await page.getByText("Guardar proveedor").click();
  await page.getByText("Revisar datos").click();
  await page.getByLabel("Marca 1").fill("MUESTRA");
  await page.getByText("Conciliar variantes").click();
  await page
    .getByRole("button", { name: /00006123/ })
    .first()
    .click();
  await page.getByText("Validar distribución").click();
  await page.getByText("Guardar revisión").click();
  await page.getByText("Confirmar compra").click();
  await page.getByText("Verifiqué los datos y confirmo").click();
  await expect(page.getByText("Preparar etiquetas")).toBeVisible();
  const path = new URL(page.url()).pathname;
  await page.evaluate(() => document.fonts.ready);
  await expect(page.getByRole("status")).toHaveCount(0);
  await page.screenshot({ path: "test-results/purchase.png", fullPage: true });
  await page.getByText("Preparar etiquetas").click();
  await expect(page.getByText("12 etiquetas")).toBeVisible();
  const pdf = page.waitForEvent("download");
  await page.getByText("Descargar PDF").click();
  expect(await (await pdf).failure()).toBeNull();
  expect(
    (
      await request.post("/api/v1" + path + "/confirm", {
        headers,
        data: { version: 1, reviewed: true },
      })
    ).ok(),
  ).toBeTruthy();
  expect(
    (await (await request.get(base + "inventory/00006123", { headers })).json())
      .balance,
  ).toBe(12);
  await page.goto("/purchases");
  await expect(page.getByText("ZZ01-000042")).toBeVisible();
  await page.setViewportSize({ width: 390, height: 844 });
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(
    390,
  );
  await page.getByText("Compra manual").click();
  await expect(page.getByText("Proveedor y comprobante")).toBeVisible();
});

test("Registro manual, distribución y anulación", async ({ page, request }) => {
  const { token } = await (await request.get("/session")).json();
  const headers = { "X-FML": token };
  for (const [codigo, color] of [
    ["00006200", "AZUL"],
    ["00006201", "VERDE"],
  ]) {
    const result = await request.post("/api/v1/products", {
      headers,
      data: {
        codigo,
        marca: "DEMO",
        modelo: "LUNA",
        color,
        categoria: "UNISEX",
        precio: "50",
      },
    });
    expect(result.status()).toBe(201);
  }
  const supplier = await (
    await request.post("/api/v1/suppliers", {
      headers,
      data: { ruc: "00000000003", name: "Ejemplo manual" },
    })
  ).json();
  await page.goto("/purchases/new");
  await page.getByLabel("Proveedor", { exact: true }).selectOption(supplier.id);
  for (const [label, value] of Object.entries({
    Serie: "ZZ03",
    Correlativo: "0051",
    Emisión: "2026-03-15",
    "Subtotal neto": "30",
    "Impuestos (IGV)": "0",
    Total: "30",
    "Referencia 1": "LUNA",
    "Unidades 1": "3",
    "Costo unitario 1": "10",
    "Base neta 1": "30",
  }))
    await page.getByLabel(label, { exact: true }).fill(value);
  await page.getByText("Conciliar variantes").click();
  await expect(page.getByText("Ambigua", { exact: true })).toBeVisible();
  await page
    .getByRole("button", { name: /00006200/ })
    .first()
    .click();
  await page.getByLabel("Unidades 00006200").fill("2");
  await page
    .getByRole("button", { name: /00006201/ })
    .first()
    .click();
  await page.getByText("Validar distribución").click();
  await page.getByText("Guardar revisión").click();
  await page.getByText("Confirmar compra").click();
  await page.getByText("Verifiqué los datos y confirmo").click();
  await expect(page.getByText("Preparar etiquetas")).toBeVisible();
  await page.getByText("Anular", { exact: true }).click();
  await page.getByText("Confirmar anulación").click();
  await expect(page.getByText(/Ejemplo manual · Anulada/)).toBeVisible();
  for (const code of ["00006200", "00006201"])
    expect(
      (
        await (
          await request.get("/api/v1/inventory/" + code, { headers })
        ).json()
      ).balance,
    ).toBe(0);
});
