// RNF-01: telas operacionais utilizáveis a partir de 360 px de largura (projeto "smartphone").
import { expect, test } from "@playwright/test";
import { entrar } from "./apoio.js";

for (const [quem, pagina] of [["garcom", "/pages/contas.html"], ["cozinha", "/pages/cozinha.html"], ["balcao", "/pages/balcao.html"]]) {
  test(`${pagina} cabe em 360 px sem rolagem horizontal`, async ({ page }) => {
    await entrar(page, quem);
    await page.goto(pagina);
    await expect(page.locator(".navbar-toggler")).toBeVisible();
    const largura = await page.evaluate(() => document.documentElement.scrollWidth);
    expect(largura).toBeLessThanOrEqual(362);
  });
}
