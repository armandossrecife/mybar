// Fluxo completo de atendimento: abrir conta → lançar → cozinha → balcão → fechar (UC01–UC05).
import { expect, test } from "@playwright/test";
import { abrirContaPelaTela, autorizarAdmin, confirmarPin, entrar, garantirExpediente } from "./apoio.js";

test.beforeAll(async ({ request }) => {
  await garantirExpediente(request);
});

test("atendimento completo de uma conta", async ({ browser }) => {
  // ---- Garçom abre a conta e lança o pedido
  const garcom = await (await browser.newContext()).newPage();
  await entrar(garcom, "garcom");
  const comanda = await abrirContaPelaTela(garcom, { nome: "Kelson Aires" });
  await expect(garcom.locator("#itens")).toContainText("Ingresso — Inteira");

  await garcom.getByLabel("Item (código ou descrição)").fill("batata");
  await garcom.getByRole("option", { name: /Batata frita/ }).click();
  await garcom.getByLabel("Item (código ou descrição)").fill("1005");
  await garcom.getByLabel("Item (código ou descrição)").press("Enter");
  await expect(garcom.locator("#pedido tr")).toHaveCount(2);
  await garcom.getByRole("button", { name: "Enviar pedido" }).click();
  await confirmarPin(garcom, "garcom");
  await expect(garcom.locator("#itens")).toContainText("Batata frita");
  await expect(garcom.locator("#itens tr", { hasText: "Batata frita" })).toContainText("Solicitado");

  // ---- Cozinha prepara a batata
  const cozinha = await (await browser.newContext()).newPage();
  await entrar(cozinha, "cozinha");
  const cartao = cozinha.locator("#col-solicitados article", { hasText: `Comanda ${comanda}` });
  await expect(cartao).toContainText("1× Batata frita");
  await cartao.getByRole("button", { name: "Iniciar" }).click();
  const emPreparo = cozinha.locator("#col-preparo article", { hasText: `Comanda ${comanda}` });
  await emPreparo.getByRole("button", { name: "Pronto" }).click();
  await expect(emPreparo).toHaveCount(0);

  // ---- Balcão prepara a caipirinha e entrega os dois itens ao garçom 10
  const balcao = await (await browser.newContext()).newPage();
  await entrar(balcao, "balcao");
  await balcao.locator("#col-bar article", { hasText: `Comanda ${comanda}` }).getByRole("button", { name: "Iniciar" }).click();
  const prontos = balcao.locator("#col-prontos label", { hasText: `Comanda ${comanda}` });
  await expect(prontos).toHaveCount(2);
  for (const item of await prontos.all()) await item.locator("input[type=checkbox]").check();
  await balcao.getByLabel("Código do garçom").fill("10");
  await balcao.getByRole("button", { name: /Registrar entrega/ }).click();
  await confirmarPin(balcao, "balcao");
  await expect(prontos).toHaveCount(0);

  // ---- Garçom fecha a conta: 50,00 + 20,00 + 22,00 + taxa (3,00 + 2,20) = 97,20
  await garcom.getByRole("link", { name: "Fechar conta" }).click();
  await expect(garcom.locator("#total")).toHaveText("R$ 97,20");
  await garcom.getByLabel("Forma").selectOption("PIX");
  await garcom.getByLabel("Valor (R$)").fill("40,00");
  await garcom.getByRole("button", { name: "Registrar pagamento" }).click();
  await confirmarPin(garcom, "garcom");
  await expect(garcom.locator("#saldo")).toHaveText("R$ 57,20");
  await garcom.getByLabel("Forma").selectOption("DINHEIRO");
  await garcom.getByLabel("Recebido (R$)").fill("60,00");
  await expect(garcom.locator("#troco")).toHaveText("Troco: R$ 2,80");
  await garcom.getByRole("button", { name: "Registrar pagamento" }).click();
  await confirmarPin(garcom, "garcom");
  await expect(garcom.locator("#saldo")).toHaveText("R$ 0,00");
  await garcom.getByRole("button", { name: "Concluir fechamento" }).click();
  await confirmarPin(garcom, "garcom");
  await expect(garcom).toHaveURL(/contas\.html/);
  await expect(garcom.locator(`#tabela tr[data-comanda="${comanda}"]`)).toHaveCount(0);
});

test("estorno de item exige autorização do Administrador", async ({ page, request }) => {
  await garantirExpediente(request);
  await entrar(page, "garcom");
  await abrirContaPelaTela(page);
  await page.getByLabel("Item (código ou descrição)").fill("1004");
  await page.getByLabel("Item (código ou descrição)").press("Enter");
  await page.getByRole("button", { name: "Enviar pedido" }).click();
  await confirmarPin(page, "garcom");
  const linha = page.locator("#itens tr", { hasText: "Cerveja long neck" });
  await linha.getByRole("button", { name: "Estornar" }).click();
  await autorizarAdmin(page);
  await expect(linha).toContainText("Estornado");
  await expect(page.locator("#total")).toHaveText("R$ 50,00");
});

test("PIN errado é recusado no próprio modal", async ({ page, request }) => {
  await garantirExpediente(request);
  await entrar(page, "garcom");
  await page.goto("/pages/contas.html");
  await page.getByRole("button", { name: "Nova conta" }).click();
  const modal = page.getByRole("dialog", { name: "Nova conta" });
  await modal.getByLabel("CPF").fill("52998224725");
  await modal.getByLabel("Nome").fill("Teste PIN");
  await modal.getByLabel("Celular").fill("86999990000");
  await modal.getByLabel("Comanda").fill("9998");
  await modal.getByRole("button", { name: "Abrir conta" }).click();
  const pin = page.getByRole("dialog").filter({ hasText: "PIN" });
  await pin.getByLabel("PIN").fill("0000");
  await pin.getByRole("button", { name: "Confirmar" }).click();
  await expect(pin.getByRole("alert")).toHaveText("Código ou PIN inválido.");
});
