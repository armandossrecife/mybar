// Funções de apoio dos testes ponta a ponta.
import { expect } from "@playwright/test";

export const USUARIOS = {
  admin: { email: "admin@mybar.local", senha: "Gestao#2026", codigo: "1", pin: "9071" },
  garcom: { email: "garcom@mybar.local", senha: "Atende#2026", codigo: "10", pin: "2468" },
  cozinha: { email: "cozinha@mybar.local", senha: "Panela#2026", codigo: "20", pin: "3579" },
  balcao: { email: "balcao@mybar.local", senha: "Drinks#2026", codigo: "30", pin: "8642" },
};

export async function entrar(page, quem) {
  const u = USUARIOS[quem];
  await page.goto("/index.html");
  await page.getByLabel("E-mail ou código").fill(u.email);
  await page.getByLabel("Senha").fill(u.senha);
  await page.getByRole("button", { name: "Entrar" }).click();
  await expect(page.locator(".navbar-brand")).toBeVisible();
}

/** Preenche o modal de PIN (SF01). O código já vem preenchido com o usuário logado. */
export async function confirmarPin(page, quem) {
  const modal = page.getByRole("dialog").filter({ hasText: "PIN" });
  await expect(modal).toBeVisible();
  await modal.getByLabel("Código").fill(USUARIOS[quem].codigo);
  await modal.getByLabel("PIN").fill(USUARIOS[quem].pin);
  await modal.getByRole("button", { name: "Confirmar" }).click();
  await expect(modal).toBeHidden();
}

/** Preenche o modal de autorização do Administrador (SF02). */
export async function autorizarAdmin(page, motivo = "Lançado na conta errada") {
  const modal = page.getByRole("dialog").filter({ hasText: "Administrador" });
  await expect(modal).toBeVisible();
  await modal.getByLabel("E-mail ou código do Administrador").fill(USUARIOS.admin.email);
  await modal.getByLabel("Senha").fill(USUARIOS.admin.senha);
  await modal.getByLabel(/Motivo/).fill(motivo);
  await modal.getByRole("button", { name: "Confirmar" }).click();
  await expect(modal).toBeHidden();
}

/** Garante expediente aberto usando a API diretamente (preparação de cenário). */
export async function garantirExpediente(request) {
  const login = await request.post("/api/v1/auth/login", { data: { identificador: USUARIOS.admin.email, senha: USUARIOS.admin.senha } });
  const { access_token: token } = await login.json();
  const r = await request.post("/api/v1/expediente/abrir", { headers: { Authorization: `Bearer ${token}` } });
  expect([200, 409]).toContain(r.status());
}

/** CPF válido e único a partir de um número-base. */
export function gerarCpf(base) {
  const d = String(base).padStart(9, "0").slice(-9).split("").map(Number);
  for (const n of [9, 10]) {
    let soma = 0;
    for (let i = 0; i < n; i++) soma += d[i] * (n + 1 - i);
    d.push(((soma * 10) % 11) % 10);
  }
  return d.join("");
}

let sequencia = Date.now() % 1_000_000;
export const proximo = () => ++sequencia;

/** Abre uma conta pela interface e devolve o número da comanda. */
export async function abrirContaPelaTela(page, { nome = "Cliente Teste" } = {}) {
  const n = proximo();
  const comanda = String(1000 + (n % 8999));
  await page.goto("/pages/contas.html");
  await page.getByRole("button", { name: "Nova conta" }).click();
  const modal = page.getByRole("dialog", { name: "Nova conta" });
  await modal.getByLabel("CPF").fill(gerarCpf(300000000 + n));
  await modal.getByLabel("Nome").fill(nome);
  await modal.getByLabel("Celular").fill("86999990000");
  await modal.getByLabel("Comanda").fill(comanda);
  await modal.getByRole("button", { name: "Abrir conta" }).click();
  await confirmarPin(page, "garcom");
  await expect(page).toHaveURL(/conta\.html\?id=\d+/);
  await expect(page.locator("#numero")).toHaveText(comanda);
  return comanda;
}
