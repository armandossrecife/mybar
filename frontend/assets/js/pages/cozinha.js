// T05 — Painel da cozinha, atualizado a cada 3 s (UC04, RF-15, RNF-03).
import { get, post } from "../core/api.js";
import { $, el, erro, icone, limpar } from "../core/dom.js";
import { hora, minutosDesde } from "../core/format.js";
import { montarLayout } from "../core/layout.js";
import { iniciarPolling } from "../core/poll.js";

await montarLayout({ perfis: ["COZINHA", "ADMIN"], painel: true });
const ATRASO_MIN = 20;

export function cartao(item, acao) {
  const espera = minutosDesde(item.solicitado_em);
  return el("article", { class: `card cartao-pedido ${item.status}`, dataset: { id: item.id } },
    el("div", { class: "card-body d-flex justify-content-between align-items-center gap-3" },
      el("div", {},
        el("div", { class: "small text-body-secondary" }, `Comanda ${item.numero_comanda} · ${item.cliente_nome}`),
        el("div", { class: "item" }, `${item.quantidade}× ${item.descricao}`),
        item.observacao && el("div", { class: "fst-italic" }, icone("chat-left-text"), " ", item.observacao),
        el("div", { class: `small ${espera >= ATRASO_MIN ? "atrasado" : "text-body-secondary"}` },
          `pedido às ${hora(item.solicitado_em)} · ${espera} min`)),
      el("button", { class: `btn btn-lg ${acao.cor}`, onclick: (ev) => executar(ev.currentTarget, item, acao.rota) }, icone(acao.icone), ` ${acao.rotulo}`)));
}

async function executar(botao, item, rota) {
  botao.disabled = true;
  try {
    await post(`/lancamentos/${item.id}/${rota}`);
    await atualizar();
  } catch (e) {
    erro(e);
    botao.disabled = false;
  }
}

async function atualizar() {
  const { itens } = await get("/producao/cozinha");
  const filtro = $("#filtro-comanda").value.trim();
  const visiveis = filtro ? itens.filter((i) => String(i.numero_comanda) === filtro) : itens;
  const sol = visiveis.filter((i) => i.status === "SOLICITADO");
  const prep = visiveis.filter((i) => i.status === "EM_PREPARO");
  limpar($("#col-solicitados")).append(...sol.map((i) => cartao(i, { rota: "iniciar", rotulo: "Iniciar", icone: "play-fill", cor: "btn-outline-warning" })));
  limpar($("#col-preparo")).append(...prep.map((i) => cartao(i, { rota: "pronto", rotulo: "Pronto", icone: "check-lg", cor: "btn-success" })));
  if (!sol.length) $("#col-solicitados").append(el("p", { class: "text-body-secondary" }, "Nada aguardando."));
  if (!prep.length) $("#col-preparo").append(el("p", { class: "text-body-secondary" }, "Nada em preparo."));
  $("#n-sol").textContent = sol.length;
  $("#n-prep").textContent = prep.length;
  $("#atualizado").textContent = `atualizado às ${hora(new Date().toISOString())}`;
}

$("#filtro-comanda").addEventListener("input", () => atualizar().catch(erro));
iniciarPolling(atualizar, 3000);
