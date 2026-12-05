// Login, guarda de páginas por perfil, tema claro/escuro e logout.
import { expect, test } from "@playwright/test";
import { entrar } from "./apoio.js";

test("login inválido mostra mensagem genérica", async ({ page }) => {
  await page.goto("/index.html");
  await page.getByLabel("E-mail ou código").fill("garcom@mybar.local");
  await page.getByLabel("Senha").fill("senha-errada1");
  await page.getByRole("button", { name: "Entrar" }).click();
  await expect(page.getByRole("alert")).toHaveText("Usuário ou senha inválidos.");
});

test("cada perfil cai na sua página inicial", async ({ page }) => {
  await entrar(page, "garcom");
  await expect(page).toHaveURL(/contas\.html/);
  await page.locator("#menu-usuario").click();
  await page.locator("#botao-sair").click();
  await expect(page).toHaveURL(/index\.html/);
  await entrar(page, "cozinha");
  await expect(page).toHaveURL(/cozinha\.html/);
});

test("página sem permissão redireciona para a inicial do perfil", async ({ page }) => {
  await entrar(page, "garcom");
  await page.goto("/pages/usuarios.html");
  await expect(page).toHaveURL(/contas\.html/);
  await expect(page.getByRole("link", { name: "Usuários" })).toHaveCount(0);
});

test("sem sessão, a página protegida leva ao login e volta depois", async ({ page }) => {
  await page.goto("/pages/relatorio.html");
  await expect(page).toHaveURL(/index\.html\?voltar=/);
  await page.getByLabel("E-mail ou código").fill("admin@mybar.local");
  await page.getByLabel("Senha").fill("Gestao#2026");
  await page.getByRole("button", { name: "Entrar" }).click();
  await expect(page).toHaveURL(/relatorio\.html/);
});

test("a sessão sobrevive à recarga da página (refresh em cookie HttpOnly)", async ({ page, context }) => {
  await entrar(page, "garcom");
  const cookies = await context.cookies();
  const refresh = cookies.find((c) => c.name === "mybar_refresh");
  expect(refresh?.httpOnly).toBe(true);
  expect(await page.evaluate(() => document.cookie)).not.toContain("mybar_refresh");
  await page.reload();
  await expect(page.locator("#menu-usuario")).toContainText("Garçom Demo");
});

test("alterna entre tema claro e escuro e lembra a escolha", async ({ page }) => {
  await entrar(page, "garcom");
  const html = page.locator("html");
  await page.locator("#botao-tema").click();
  await page.locator('[data-tema="dark"]').click();
  await expect(html).toHaveAttribute("data-bs-theme", "dark");
  await page.reload();
  await expect(html).toHaveAttribute("data-bs-theme", "dark");
  await page.locator("#botao-tema").click();
  await page.locator('[data-tema="light"]').click();
  await expect(html).toHaveAttribute("data-bs-theme", "light");
});
