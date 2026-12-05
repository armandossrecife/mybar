// Barra de navegação comum: links por perfil, situação do expediente, tema e usuário.
import { get, sessao } from "./api.js";
import { exigirSessao, sair, vigiarInatividade } from "./auth.js";
import { $, el, icone } from "./dom.js";
import { PERFIS } from "./format.js";
import { TEMAS, aplicarTema, temaEscolhido } from "./tema.js";

const LINKS = [
  { href: "/pages/contas.html", rotulo: "Contas", icone: "receipt", perfis: ["GARCOM", "ADMIN"] },
  { href: "/pages/cozinha.html", rotulo: "Cozinha", icone: "fire", perfis: ["COZINHA", "ADMIN"] },
  { href: "/pages/balcao.html", rotulo: "Balcão", icone: "cup-straw", perfis: ["BALCAO", "ADMIN"] },
  { href: "/pages/cardapio.html", rotulo: "Cardápio", icone: "journal-text", perfis: ["ADMIN"] },
  { href: "/pages/tipos.html", rotulo: "Tipos", icone: "tags", perfis: ["ADMIN"] },
  { href: "/pages/usuarios.html", rotulo: "Usuários", icone: "people", perfis: ["ADMIN"] },
  { href: "/pages/configuracao.html", rotulo: "Configuração", icone: "gear", perfis: ["ADMIN"] },
  { href: "/pages/relatorio.html", rotulo: "Relatório", icone: "bar-chart", perfis: ["ADMIN"] },
  { href: "/pages/auditoria.html", rotulo: "Auditoria", icone: "shield-check", perfis: ["ADMIN"] },
];

function menuTema() {
  const botao = el("button", { class: "btn btn-link nav-link dropdown-toggle", "data-bs-toggle": "dropdown", "aria-expanded": "false",
    "aria-label": "Tema", id: "botao-tema" }, icone("circle-half"));
  const lista = el("ul", { class: "dropdown-menu dropdown-menu-end" });
  const atualizar = () => {
    const atual = temaEscolhido();
    lista.replaceChildren(...TEMAS.map((t) => el("li", {}, el("button", {
      class: `dropdown-item d-flex align-items-center gap-2 ${t.valor === atual ? "active" : ""}`, type: "button",
      dataset: { tema: t.valor }, onclick: () => aplicarTema(t.valor),
    }, icone(t.icone), t.rotulo))));
    botao.replaceChildren(icone(TEMAS.find((t) => t.valor === atual)?.icone || "circle-half"));
  };
  document.addEventListener("tema-alterado", atualizar);
  atualizar();
  return el("li", { class: "nav-item dropdown" }, botao, lista);
}

/**
 * Monta a página: exige sessão e perfil, desenha a barra e devolve o usuário logado.
 * opcoes: { perfis: [...], painel: bool }
 */
export async function montarLayout({ perfis = [], painel = false } = {}) {
  const usuario = await exigirSessao(perfis);
  const atual = window.location.pathname;
  const links = LINKS.filter((l) => l.perfis.includes(usuario.perfil));
  const expediente = el("span", { class: "badge rounded-pill text-bg-secondary ms-xl-2", id: "badge-expediente" }, "…");

  const nav = el("nav", { class: "navbar navbar-expand-xl bg-body-tertiary border-bottom sticky-top", "aria-label": "Navegação principal" },
    el("div", { class: "container-fluid px-lg-4" },
      el("a", { class: "navbar-brand fw-bold text-mybar", href: links[0]?.href || "/" }, icone("cup-hot"), " MyBar"),
      el("button", { class: "navbar-toggler", type: "button", "data-bs-toggle": "collapse", "data-bs-target": "#menu",
        "aria-controls": "menu", "aria-expanded": "false", "aria-label": "Abrir menu" }, el("span", { class: "navbar-toggler-icon" })),
      el("div", { class: "collapse navbar-collapse", id: "menu" },
        el("ul", { class: "navbar-nav me-auto" }, links.map((l) => el("li", { class: "nav-item" },
          el("a", { class: `nav-link ${atual === l.href ? "active" : ""}`, href: l.href, title: l.rotulo, "aria-label": l.rotulo,
            "aria-current": atual === l.href ? "page" : null },
          // com muitos links (Administrador), entre 1200 e 1399 px mostra só os ícones para caber na barra
          icone(l.icone), el("span", { class: links.length > 4 ? "ms-1 d-xl-none d-xxl-inline" : "ms-1" }, l.rotulo))))),
        el("ul", { class: "navbar-nav align-items-xl-center gap-xl-1" },
          el("li", { class: "nav-item" }, expediente),
          menuTema(),
          el("li", { class: "nav-item dropdown" },
            el("button", { class: "btn btn-link nav-link dropdown-toggle", "data-bs-toggle": "dropdown", id: "menu-usuario" },
              icone("person-circle"), " ", usuario.nome),
            el("ul", { class: "dropdown-menu dropdown-menu-end" },
              el("li", {}, el("span", { class: "dropdown-item-text small text-body-secondary" },
                `${PERFIS[usuario.perfil]} · código ${usuario.codigo}`)),
              el("li", {}, el("hr", { class: "dropdown-divider" })),
              el("li", {}, el("button", { class: "dropdown-item", type: "button", id: "botao-sair", onclick: sair }, icone("box-arrow-right"), " Sair"))))))));
  $("#topo").replaceWith(nav);
  atualizarExpediente();
  if (!painel) vigiarInatividade(30);
  return usuario;
}

export async function atualizarExpediente() {
  const badge = $("#badge-expediente");
  try {
    const s = await get("/expediente/atual");
    badge.textContent = s.modo === "ATENDIMENTO" ? "Expediente aberto" : "Expediente encerrado";
    badge.className = `badge rounded-pill ms-xl-2 text-bg-${s.modo === "ATENDIMENTO" ? "success" : "secondary"}`;
    return s;
  } catch {
    badge.textContent = "—";
    return null;
  }
}

export { sessao };
