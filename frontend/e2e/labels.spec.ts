import { test, expect } from "@playwright/test";

test("FML · selector, calibración y prueba completa desde una cara", async ({
  page,
  request,
}) => {
  const { token } = await (await request.get("/session")).json();
  const code = "00003210";
  const res = await request.post("/api/v1/products", {
    headers: { "X-FML": token },
    data: {
      codigo: code,
      categoria: "MUJER",
      marca: "DEMO",
      modelo: "LUNA 04",
      precio: "50.00",
    },
  });
  expect(res.status()).toBe(201);
  await page.setViewportSize({ width: 1440, height: 1000 });
  await page.goto("/labels?q=" + code);
  await page.getByLabel("Elegir " + code).check();
  const proof = page.getByAltText("Vista previa " + code);
  await expect(proof).toBeVisible();
  const image = () =>
    proof.evaluate(async (el) => (await fetch(el.getAttribute("src")!)).text());
  await expect.poll(image).toContain("FML - LA MOLINA");
  await page.evaluate(async () => {
    await document.fonts.ready;
    await Promise.all(Array.from(document.images, (i) => i.decode()));
  });
  await page.screenshot({
    path: "test-results/fml-labels.png",
    fullPage: true,
  });
  const commercial = await image();
  await page.getByLabel("Plantilla").selectOption("v1");
  await expect.poll(image).toContain("OPTICA DEMO");
  const demo = await image();
  const comparison = await page.context().newPage();
  await comparison.setViewportSize({ width: 960, height: 660 });
  await comparison.setContent(
    "<style>body{margin:32px;background:#f3f5fc;font:16px system-ui;color:#252560}img{width:830px;display:block;padding:18px;background:white}</style>" +
      [
        ["Original v1 · respaldo", demo],
        ["FML Original", commercial],
      ]
        .map(
          ([title, svg]) =>
            "<h2>" +
            title +
            '</h2><img src="data:image/svg+xml;charset=utf-8,' +
            encodeURIComponent(svg) +
            '">',
        )
        .join(""),
  );
  await comparison.evaluate(() =>
    Promise.all(Array.from(document.images, (i) => i.decode())),
  );
  await comparison.screenshot({
    path: "test-results/comparison.png",
    fullPage: true,
  });
  await comparison.close();
  await page.getByLabel("Plantilla").selectOption("fml-original");
  await expect.poll(image).toContain("FML - LA MOLINA");
  await page.getByRole("button", { name: "Producto", exact: true }).click();
  await expect.poll(image).toContain("0 0 282 124");
  await page
    .getByRole("group", { name: "Cara visible" })
    .getByRole("button", { name: "Código", exact: true })
    .click();
  await expect.poll(image).toContain("282 0 225 124");
  await page.getByLabel("Horizontal (mm)").fill("0.5");
  await expect.poll(image).toContain('x="318" y="36"');
  await page.setViewportSize({ width: 390, height: 844 });
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(
    390,
  );
  await page.screenshot({
    path: "test-results/fml-mobile.png",
    fullPage: true,
  });
  await page.evaluate(() => {
    window.print = () => {
      document.body.dataset.printed = String(
        document.querySelectorAll(".print-one").length,
      );
    };
  });
  await page.getByText("Imprimir prueba · 1 copia").click();
  await expect(page.locator("body")).toHaveAttribute("data-printed", "1");
  const pending = page.waitForEvent("download");
  await page.getByText("Exportar SVG · 1 etiqueta").click();
  const stream = await (await pending).createReadStream();
  let svg = "";
  for await (const part of stream) svg += part.toString();
  expect(svg).toContain('viewBox="0 0 507 124"');
  await page.getByLabel("Plantilla").selectOption("v1");
  await expect.poll(image).toContain("OPTICA DEMO");
});
