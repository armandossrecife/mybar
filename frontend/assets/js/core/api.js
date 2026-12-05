// Cliente da API REST. Sem dependência de DOM (testado em tests/unit/api.test.js).
// - access token só em memória (ADR-06); o refresh fica em cookie HttpOnly gerenciado pelo navegador
// - 401 → uma única renovação compartilhada entre chamadas simultâneas → repete a chamada
// - erros application/problem+json viram ErroApi com `codigo` da regra violada (ADR-09)

export const BASE = "/api/v1";

let accessToken = null;
let usuario = null;
let renovando = null;

export class ErroApi extends Error {
  constructor(problema = {}, status = 0) {
    super(problema.detail || problema.title || `Erro ${status}`);
    this.status = status;
    this.codigo = problema.codigo || `HTTP_${status}`;
    this.problema = problema;
  }
}

export const sessao = {
  get usuario() {
    return usuario;
  },
  get autenticado() {
    return Boolean(accessToken);
  },
  definir(token, u) {
    accessToken = token;
    usuario = u;
  },
  limpar() {
    accessToken = null;
    usuario = null;
  },
};

/** Renova o access token com o cookie de refresh. Chamadas concorrentes compartilham a mesma promessa. */
export function renovar() {
  if (!renovando) {
    renovando = (async () => {
      try {
        const r = await fetch(`${BASE}/auth/refresh`, { method: "POST", credentials: "same-origin" });
        if (!r.ok) {
          sessao.limpar();
          return false;
        }
        const d = await r.json();
        sessao.definir(d.access_token, d.usuario);
        return true;
      } catch {
        return false;
      }
    })().finally(() => {
      renovando = null;
    });
  }
  return renovando;
}

/**
 * Chama a API. Opções: method, body (objeto → JSON), headers, query (objeto), bruto (devolve o Response).
 */
export async function api(caminho, { method = "GET", body, headers = {}, query, bruto = false } = {}) {
  let url = `${BASE}${caminho}`;
  if (query) {
    const qs = new URLSearchParams(Object.entries(query).filter(([, v]) => v !== undefined && v !== null && v !== ""));
    if ([...qs].length) url += `?${qs}`;
  }
  const executar = () =>
    fetch(url, {
      method,
      credentials: "same-origin",
      headers: {
        Accept: "application/json",
        ...(body !== undefined && { "Content-Type": "application/json" }),
        ...(accessToken && { Authorization: `Bearer ${accessToken}` }),
        ...headers,
      },
      body: body !== undefined ? JSON.stringify(body) : undefined,
    });

  let r = await executar();
  if (r.status === 401 && !caminho.startsWith("/auth/login") && (await renovar())) r = await executar();
  if (!r.ok) {
    let problema = {};
    try {
      problema = await r.json();
    } catch {
      /* corpo vazio */
    }
    throw new ErroApi(problema, r.status);
  }
  if (bruto) return r;
  return r.status === 204 ? null : r.json();
}

/** Atalhos */
export const get = (c, query) => api(c, { query });
export const post = (c, body, headers) => api(c, { method: "POST", body, headers });
export const patch = (c, body, headers) => api(c, { method: "PATCH", body, headers });
export const del = (c) => api(c, { method: "DELETE" });
