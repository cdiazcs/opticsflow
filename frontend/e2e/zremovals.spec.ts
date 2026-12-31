import { test, expect } from "@playwright/test";

test("Baja con stock, cancelación, selección y restauración", async ({
  page,
  request,
}) => {
  const { token } = await (await request.get("/session")).json();
  const codes = ["00006411", "00006412"];
  const result = await request.post("/api/v1/inventory/import/confirm", {
    headers: { "X-FML": token },
    data: {
      branch: "La Molina",
      cutoff: "2025-01-01",
      mode: "both",
      rows: codes.map((code, i) => ({
        code,
        categoria: "MUJER",
        marca: "SINTETICA",
        modelo: "LUNA " + (i + 1),
        precio: "180",
        quantity: String(5 + i),
        cost: "70",
      })),
    },
  });
  expect(result.status()).toBe(200);
  await page.setViewportSize({ width: 1600, height: 1000 });
  await page.goto("/products?q=SINTETICA");
  const remove = page.getByTitle("Eliminar producto").first();
  await expect(remove).toBeEnabled();
  await page.evaluate(() => document.fonts.ready.then(() => true));
  const shot = (name: string) =>
    page.screenshot({ path: "test-results/" + name + ".png", fullPage: true });
  await shot("delete-table");
  await remove.click();
  const dialog = page.getByRole("dialog");
  await expect(dialog).toContainText("350.00");
  await shot("delete-single");
  await dialog.getByText("Cancelar").click();
  for (const code of codes) await page.getByLabel("Elegir " + code).check();
  await page.getByText("Eliminar selección", { exact: true }).click();
  await expect(dialog).toContainText("770.00");
  await dialog
    .getByLabel("Motivo de la baja")
    .fill("Carga de prueba incorrecta");
  await dialog.getByRole("checkbox").check();
  const confirm = dialog.getByText("Confirmar eliminación");
  await expect(confirm).toBeDisabled();
  await dialog.getByLabel(/Escribe ELIMINAR/).fill("ELIMINAR");
  await expect(confirm).toBeEnabled();
  await shot("delete-bulk");
  await confirm.click();
  await expect(dialog).toHaveCount(0);
  await expect(remove).toHaveCount(0);
  await page.getByLabel("Estado", { exact: true }).selectOption("deleted");
  await expect(page.getByTitle("Restaurar")).toHaveCount(2);
  await page.getByTitle("Restaurar").first().click();
  await dialog.getByText("Confirmar").click();
  await expect(page.getByTitle("Restaurar")).toHaveCount(1);
});
