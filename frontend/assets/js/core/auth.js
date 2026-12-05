// Sessão do usuário no navegador: login, logout, guarda de página e logout por inatividade (RNF-09).
import { api, post, renovar, sessao } from "./api.js";

export const INICIO_POR_PERFIL = {
  GARCOM: "/pages/contas.html",
  ADMIN: "/pages/contas.html",
  COZINHA: "/pages/cozinha.html",
  BALCAO: "/pages/balcao.html",
};

/** Sinalizador sem valor de segurança: só indica que vale a pena tentar renovar a sessão na tela de login. */
export function marcarSessao(ativa) {
  try {
    if (ativa) localStorage.setItem("mybar-sessao", "1");
    else localStorage.removeItem("mybar-sessao");
  } catch {
    /* navegação privada */
  }
}

export function talvezTenhaSessao() {
  try {
    return localStorage.getItem("mybar-sessao") === "1";
  } catch {
    return true;
  }
}

export async function entrar(identificador, senha) {
  const d = await post("/auth/login", { identificador, senha });
  sessao.definir(d.access_token, d.usuario);
  marcarSessao(true);
  return d.usuario;
}

export async function sair() {
  try {
    await api("/auth/logout", { method: "POST" });
  } catch {
    /* sessão já expirada */
  }
  sessao.limpar();
  marcarSessao(false);
  window.location.assign("/index.html");
}

/**
 * Garante sessão válida e perfil autorizado para a página. Redireciona quando necessário.
 * A autorização real é sempre feita pela API; isto é conveniência de navegação.
 */
export async function exigirSessao(perfisPermitidos = []) {
  if (!sessao.autenticado && !(await renovar())) {
    const voltar = encodeURIComponent(window.location.pathname + window.location.search);
    window.location.replace(`/index.html?voltar=${voltar}`);
    return new Promise(() => {}); // interrompe a página até o redirecionamento
  }
  const u = sessao.usuario;
  if (perfisPermitidos.length && !perfisPermitidos.includes(u.perfil)) {
    window.location.replace(INICIO_POR_PERFIL[u.perfil]);
    return new Promise(() => {});
  }
  return u;
}

/** Logout após `minutos` sem interação. Painéis de fila (cozinha, balcão) não usam (UC11 E3). */
export function vigiarInatividade(minutos = 30) {
  let timer;
  const reiniciar = () => {
    clearTimeout(timer);
    timer = setTimeout(sair, minutos * 60_000);
  };
  for (const ev of ["click", "keydown", "touchstart", "scroll"]) window.addEventListener(ev, reiniciar, { passive: true });
  reiniciar();
}
