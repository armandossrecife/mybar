// Testes do cliente da API com fetch simulado: renovação de token, repetição e erros problem+json.
import assert from "node:assert/strict";
import { beforeEach, test } from "node:test";
import { ErroApi, api, renovar, sessao } from "../../assets/js/core/api.js";

const resposta = (status, corpo, headers = {}) =>
  new Response(corpo === undefined ? null : JSON.stringify(corpo), { status, headers: { "Content-Type": "application/json", ...headers } });

let chamadas;
function simular(rotas) {
  chamadas = [];
  globalThis.fetch = async (url, opcoes = {}) => {
    chamadas.push({ url, ...opcoes });
    const chave = `${opcoes.method || "GET"} ${url.split("?")[0]}`;
    const h = rotas[chave];
    if (!h) throw new Error(`rota não simulada: ${chave}`);
    return typeof h === "function" ? h(url, opcoes) : h;
  };
}

beforeEach(() => sessao.limpar());

test("envia o access token no cabeçalho Authorization", async () => {
  sessao.definir("token-1", { perfil: "GARCOM" });
  simular({ "GET /api/v1/contas": resposta(200, { itens: [] }) });
  await api("/contas", { query: { status: "ABERTA", vazio: "" } });
  assert.equal(chamadas[0].headers.Authorization, "Bearer token-1");
  assert.equal(chamadas[0].url, "/api/v1/contas?status=ABERTA");
});

test("401 → renova uma vez com o cookie e repete a chamada", async () => {
  sessao.definir("expirado", { perfil: "GARCOM" });
  simular({
    "GET /api/v1/auth/me": (_, o) => (o.headers.Authorization === "Bearer novo" ? resposta(200, { codigo: 10 }) : resposta(401, { codigo: "TOKEN_EXPIRADO" })),
    "POST /api/v1/auth/refresh": resposta(200, { access_token: "novo", usuario: { perfil: "GARCOM" } }),
  });
  const me = await api("/auth/me");
  assert.equal(me.codigo, 10);
  assert.deepEqual(chamadas.map((c) => c.url), ["/api/v1/auth/me", "/api/v1/auth/refresh", "/api/v1/auth/me"]);
  assert.equal(chamadas[1].credentials, "same-origin");
});

test("chamadas simultâneas compartilham uma única renovação", async () => {
  let renovacoes = 0;
  simular({
    "POST /api/v1/auth/refresh": () => {
      renovacoes++;
      return new Promise((ok) => setTimeout(() => ok(resposta(200, { access_token: "t", usuario: {} })), 10));
    },
  });
  const r = await Promise.all([renovar(), renovar(), renovar()]);
  assert.deepEqual(r, [true, true, true]);
  assert.equal(renovacoes, 1);
});

test("renovação recusada limpa a sessão", async () => {
  sessao.definir("x", { perfil: "ADMIN" });
  simular({ "POST /api/v1/auth/refresh": resposta(401, { codigo: "SESSAO_EXPIRADA" }) });
  assert.equal(await renovar(), false);
  assert.equal(sessao.autenticado, false);
});

test("erro problem+json vira ErroApi com o código da regra", async () => {
  sessao.definir("t", {});
  simular({
    "POST /api/v1/contas": resposta(409, { codigo: "RN01_CPF_COM_CONTA_ABERTA", detail: "Este cliente já tem a conta 108 aberta.", conta_id: 7 },
      { "Content-Type": "application/problem+json" }),
  });
  await assert.rejects(api("/contas", { method: "POST", body: { cpf: "1" } }), (e) => {
    assert.ok(e instanceof ErroApi);
    assert.equal(e.status, 409);
    assert.equal(e.codigo, "RN01_CPF_COM_CONTA_ABERTA");
    assert.equal(e.message, "Este cliente já tem a conta 108 aberta.");
    assert.equal(e.problema.conta_id, 7);
    return true;
  });
  assert.equal(chamadas[0].headers["Content-Type"], "application/json");
  assert.equal(chamadas[0].body, JSON.stringify({ cpf: "1" }));
});

test("401 no login não tenta renovar", async () => {
  simular({ "POST /api/v1/auth/login": resposta(401, { codigo: "CREDENCIAIS_INVALIDAS", detail: "Usuário ou senha inválidos." }) });
  await assert.rejects(api("/auth/login", { method: "POST", body: {} }), ErroApi);
  assert.equal(chamadas.length, 1);
});

test("204 devolve null e bruto devolve o Response", async () => {
  sessao.definir("t", {});
  simular({ "POST /api/v1/auth/logout": new Response(null, { status: 204 }), "GET /api/v1/relatorios/contas.csv": resposta(200, "x") });
  assert.equal(await api("/auth/logout", { method: "POST" }), null);
  const r = await api("/relatorios/contas.csv", { bruto: true });
  assert.ok(r instanceof Response);
});
