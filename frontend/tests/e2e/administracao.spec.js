// Telas do Administrador: cardápio, relatório, auditoria e configuração.
import { expect, test } from "@playwright/test";
import { entrar, garantirExpediente, proximo } from "./apoio.js";

test("cadastra um item no cardápio", async ({ page }) => {
  const codigo = String(5000 + (proximo() % 999));
  await entrar(page, "admin");
  await page.goto("/pages/cardapio.html");
  await page.getByRole("button", { name: "Novo item" }).click();
  const modal = page.getByRole("dialog", { name: "Novo item" });
  await modal.getByLabel("Código").fill(codigo);
  await modal.getByLabel("Descrição").fill("Tapioca de queijo");
  await modal.getByLabel("Tipo").selectOption({ label: "Comida (15,00%)" });
  await modal.getByLabel("Preço (R$)").fill("18,50");
  await modal.getByRole("button", { name: "Salvar" }).click();
  await page.getByLabel("Descrição ou código").fill("tapioca");
  await page.getByRole("button", { name: "Pesquisar" }).click();
  const linha = page.locator("#tabela tr", { hasText: "Tapioca de queijo" });
  await expect(linha).toContainText("R$ 18,50");
  await expect(linha).toContainText("15,00%");
});

test("relatório mostra indicadores e totais que conferem", async ({ page }) => {
  await entrar(page, "admin");
  await page.goto("/pages/relatorio.html");
  await expect(page.locator("#kpis")).toContainText("Contas fechadas");
  await expect(page.locator("#conferencia")).toContainText("conferem");
  const download = page.waitForEvent("download");
  await page.getByRole("button", { name: "CSV" }).click();
  expect((await download).suggestedFilename()).toMatch(/^mybar-relatorio-\d{8}-\d{8}\.csv$/);
});

test("auditoria lista operações e mostra detalhes", async ({ page, request }) => {
  await garantirExpediente(request);
  await entrar(page, "admin");
  await page.goto("/pages/auditoria.html");
  await expect(page.locator("#tabela tr").first()).toBeVisible();
  await page.getByLabel("Ação", { exact: true }).fill("login");
  await page.getByRole("button", { name: "Filtrar" }).click();
  await expect(page.locator("#tabela")).toContainText("login");
  await page.locator("#tabela tr").first().getByRole("button", { name: "Detalhes" }).click();
  await expect(page.getByRole("dialog")).toContainText("Antes");
});

test("configuração exibe expediente e categorias de ingresso", async ({ page, request }) => {
  await garantirExpediente(request);
  await entrar(page, "admin");
  await page.goto("/pages/configuracao.html");
  await expect(page.locator("#modo")).toHaveText("Modo Atendimento");
  await expect(page.locator("#categorias")).toContainText("Inteira");
  await expect(page.locator("#categorias tr", { hasText: "Inteira" })).toContainText("Padrão");
});
