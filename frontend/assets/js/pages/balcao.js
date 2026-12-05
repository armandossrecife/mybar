// T06 — Balcão: preparo de itens do bar e entrega ao garçom (UC05, RF-16).
import { get, post } from "../core/api.js";
import { cabecalhoOperacao, confirmarComPin } from "../core/autorizacao.js";
import { $, el, erro, icone, limpar, toast } from "../core/dom.js";
import { hora, minutosDesde } from "../core/format.js";
import { montarLayout } from "../core/layout.js";
import { iniciarPolling } from "../core/poll.js";

await montarLayout({ perfis: ["BALCAO", "ADMIN"], painel: true });
const selecionados = new Set();

function descricao(i) {
  return [el("div", { class: "small text-body-secondary" }, `Comanda ${i.numero_comanda} · ${i.cliente_nome} · ${hora(i.solicitado_em)} (${minutosDesde(i.solicitado_em)} min)`),
    el("div", { class: "item" }, `${i.quantidade}× ${i.descricao}`), i.observacao && el("div", { class: "fst-italic small" }, i.observacao)];
}

function cartaoBar(i) {
  return el("article", { class: `card cartao-pedido ${i.status}` }, el("div", { class: "card-body d-flex justify-content-between align-items-center gap-2" },
    el("div", {}, ...descricao(i)),
    el("button", { class: "btn btn-outline-warning", onclick: (ev) => iniciar(ev.currentTarget, i) }, icone("play-fill"), " Iniciar")));
}

function cartaoPronto(i) {
  const id = `sel-${i.id}`;
  const check = el("input", { class: "form-check-input fs-4 m-0", type: "checkbox", id, checked: selecionados.has(i.id),
    onchange: (ev) => { ev.target.checked ? selecionados.add(i.id) : selecionados.delete(i.id); contar(); } });
  return el("label", { class: `card cartao-pedido ${i.status}`, for: id }, el("div", { class: "card-body d-flex align-items-center gap-3" },
    check, el("div", { class: "flex-grow-1" }, ...descricao(i)),
    el("span", { class: "badge text-bg-light border" }, i.preparo_cozinha ? "cozinha" : "bar")));
}

function contar() {
  $("#n-sel").textContent = selecionados.size;
  $("#entregar").disabled = !selecionados.size;
}

async function iniciar(botao, i) {
  botao.disabled = true;
  try {
    await post(`/lancamentos/${i.id}/iniciar`);
    await atualizar();
  } catch (e) {
    erro(e);
    botao.disabled = false;
  }
}

async function atualizar() {
  const f = await get("/producao/balcao");
  const aPreparar = f.preparar_no_bar.filter((i) => i.status === "SOLICITADO");
  const prontos = [...f.prontos_cozinha, ...f.preparar_no_bar.filter((i) => i.status === "EM_PREPARO")]
    .sort((a, b) => a.solicitado_em.localeCompare(b.solicitado_em));
  const ids = new Set(prontos.map((i) => i.id));
  for (const s of [...selecionados]) if (!ids.has(s)) selecionados.delete(s);
  limpar($("#col-bar")).append(...aPreparar.map(cartaoBar));
  limpar($("#col-prontos")).append(...prontos.map(cartaoPronto));
  if (!aPreparar.length) $("#col-bar").append(el("p", { class: "text-body-secondary" }, "Nada a preparar."));
  if (!prontos.length) $("#col-prontos").append(el("p", { class: "text-body-secondary" }, "Nada pronto para entrega."));
  $("#n-bar").textContent = aPreparar.length;
  $("#n-prontos").textContent = prontos.length;
  $("#atualizado").textContent = `atualizado às ${hora(new Date().toISOString())}`;
  contar();
}

$("#form-entrega").addEventListener("submit", async (ev) => {
  ev.preventDefault();
  const garcom = Number($("#garcom").value);
  if (!garcom) return toast("Informe o código do garçom que recebe os itens.", "danger");
  const token = await confirmarComPin("entregar", "Confirmar entrega");
  if (!token) return;
  try {
    const r = await post("/producao/entregas", { lancamentos: [...selecionados], garcom_codigo: garcom }, cabecalhoOperacao(token));
    toast(`${r.length} item(ns) entregue(s) ao garçom ${garcom}.`);
    selecionados.clear();
    $("#garcom").value = "";
    await atualizar();
  } catch (e) {
    erro(e);
  }
});
iniciarPolling(atualizar, 3000);
