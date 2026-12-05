// Consulta da trilha de auditoria (RF-24): somente leitura.
import { get } from "../core/api.js";
import { $, abrirModal, el, erro, icone, limpar, linhaVazia } from "../core/dom.js";
import { dataHora } from "../core/format.js";
import { montarLayout } from "../core/layout.js";

await montarLayout({ perfis: ["ADMIN"] });
const TAMANHO = 50;
let pagina = 1;
let usuarios = {};

function detalhes(a) {
  const json = (o) => el("pre", { class: "bg-body-tertiary p-2 rounded small mb-2" }, o ? JSON.stringify(o, null, 2) : "—");
  abrirModal({ titulo: `Registro ${a.id} · ${a.acao}`, tamanho: "modal-lg", corpo: el("div", {},
    el("p", { class: "small text-body-secondary" }, `${dataHora(a.ocorrido_em)} · IP ${a.ip || "—"} · request ${a.request_id || "—"}`),
    el("h3", { class: "h6" }, "Antes"), json(a.antes), el("h3", { class: "h6" }, "Depois"), json(a.depois)) });
}

async function carregar() {
  const r = await get("/auditoria", { inicio: $("#f-inicio").value, fim: $("#f-fim").value, entidade: $("#f-entidade").value,
    acao: $("#f-acao").value.trim(), pagina, tamanho: TAMANHO });
  const tbody = limpar($("#tabela"));
  const nome = (id) => (id ? usuarios[id] || `#${id}` : "—");
  for (const a of r.itens) {
    tbody.append(el("tr", {}, el("td", { class: "small text-nowrap" }, dataHora(a.ocorrido_em)), el("td", {}, el("code", {}, a.acao)),
      el("td", {}, `${a.entidade}${a.entidade_id ? ` ${a.entidade_id}` : ""}`), el("td", {}, nome(a.usuario_id)), el("td", {}, nome(a.autorizador_id)),
      el("td", { class: "small" }, a.motivo || ""),
      el("td", {}, el("button", { class: "btn btn-sm btn-link", title: "Detalhes", onclick: () => detalhes(a) }, icone("eye")))));
  }
  if (!r.itens.length) tbody.append(linhaVazia(7, "Nenhum registro."));
  const paginas = Math.max(1, Math.ceil(r.total / TAMANHO));
  $("#paginacao").textContent = `${r.total} registro(s) · página ${pagina} de ${paginas}`;
  $("#anterior").disabled = pagina <= 1;
  $("#proxima").disabled = pagina >= paginas;
}

$("#filtros").addEventListener("submit", (ev) => { ev.preventDefault(); pagina = 1; carregar().catch(erro); });
$("#anterior").addEventListener("click", () => { pagina--; carregar().catch(erro); });
$("#proxima").addEventListener("click", () => { pagina++; carregar().catch(erro); });
usuarios = Object.fromEntries((await get("/usuarios", { tamanho: 200 })).itens.map((u) => [u.id, u.nome]));
carregar().catch(erro);
