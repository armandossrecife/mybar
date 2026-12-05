// T03 — Extrato e lançamentos de uma conta (UC02, RF-05 a RF-08).
import { get, post } from "../core/api.js";
import { autorizarAdministrador, cabecalhoElevacao, cabecalhoOperacao, confirmarComPin } from "../core/autorizacao.js";
import { $, badge, comCarregando, el, erro, icone, limpar, linhaVazia, toast } from "../core/dom.js";
import { STATUS_CONTA, STATUS_PEDIDO, celular, dataHora, hora, moeda } from "../core/format.js";
import { montarLayout } from "../core/layout.js";
import { iniciarPolling } from "../core/poll.js";

await montarLayout({ perfis: ["GARCOM", "ADMIN"] });
const id = new URLSearchParams(window.location.search).get("id");
let conta = null;
let cardapio = [];
const pedido = []; // { item, quantidade, observacao }

function renderizarConta(c) {
  conta = c;
  const st = STATUS_CONTA[c.status];
  $("#numero").textContent = c.numero;
  $("#status").replaceChildren(badge(st.rotulo, st.cor));
  $("#cliente").textContent = `${c.cliente_nome} · ${c.cpf_mascarado} · ${celular(c.celular)} · aberta em ${dataHora(c.aberta_em)}`;
  const aberta = c.status === "ABERTA";
  $("#ir-fechamento").href = `/pages/fechamento.html?id=${c.id}`;
  $("#ir-fechamento").classList.toggle("d-none", !aberta);
  $("#secao-pedido").classList.toggle("d-none", !aberta);

  const tbody = limpar($("#itens"));
  for (const i of c.lancamentos) {
    const s = STATUS_PEDIDO[i.status];
    const estornado = i.status === "ESTORNADO";
    tbody.append(el("tr", { class: estornado ? "text-decoration-line-through text-body-secondary" : "" },
      el("td", {}, i.descricao, i.observacao && el("div", { class: "small text-body-secondary" }, i.observacao),
        estornado && i.motivo_estorno && el("div", { class: "small" }, `Estorno: ${i.motivo_estorno}`)),
      el("td", { class: "text-center" }, String(i.quantidade)),
      el("td", { class: "text-end tabular text-nowrap" }, moeda(i.total_centavos)),
      el("td", {}, badge(s.rotulo, s.cor)),
      el("td", { class: "small" }, hora(i.solicitado_em)),
      el("td", { class: "text-end" }, aberta && !estornado && i.item_id &&
        el("button", { class: "btn btn-sm btn-outline-danger", title: "Estornar", onclick: () => estornar(i) }, icone("arrow-counterclockwise")))));
  }
  if (!c.lancamentos.length) tbody.append(linhaVazia(6, "Nenhum item."));
  $("#subtotal").textContent = moeda(c.subtotal_centavos);
  $("#taxa").textContent = moeda(c.taxa_servico_centavos);
  $("#taxa-obs").textContent = c.taxa_dispensada ? "(dispensada)" : "";
  $("#total").textContent = moeda(c.total_centavos);
  $("#pago").textContent = moeda(c.pago_centavos);
  $("#saldo").textContent = moeda(c.saldo_centavos);
}

async function carregar() {
  renderizarConta(await get(`/contas/${id}`));
}

// ------------------------------------------------------------------ montagem do pedido
function buscar(termo) {
  const caixa = limpar($("#resultados"));
  const t = termo.trim().toLowerCase();
  if (t.length < 1) return;
  const achados = cardapio.filter((i) => String(i.codigo).startsWith(t) || i.descricao.toLowerCase().includes(t)).slice(0, 8);
  for (const i of achados) {
    caixa.append(el("button", { type: "button", class: "list-group-item list-group-item-action d-flex justify-content-between", role: "option",
      onclick: () => adicionar(i) }, el("span", {}, el("span", { class: "text-body-secondary me-2" }, String(i.codigo)), i.descricao),
    el("span", { class: "tabular" }, moeda(i.preco_centavos))));
  }
  if (!achados.length) caixa.append(el("div", { class: "list-group-item text-body-secondary" }, "Nenhum item encontrado."));
}

function adicionar(item) {
  const existente = pedido.find((p) => p.item.id === item.id && !p.observacao);
  if (existente) existente.quantidade = Math.min(99, existente.quantidade + 1);
  else pedido.push({ item, quantidade: 1, observacao: "" });
  $("#busca").value = "";
  limpar($("#resultados"));
  $("#busca").focus();
  desenharPedido();
}

function desenharPedido() {
  const tbody = limpar($("#pedido"));
  pedido.forEach((p, idx) => {
    const qtd = el("div", { class: "input-group input-group-sm" },
      el("button", { class: "btn btn-outline-secondary", type: "button", "aria-label": "Diminuir",
        onclick: () => { p.quantidade = Math.max(1, p.quantidade - 1); desenharPedido(); } }, "−"),
      el("span", { class: "input-group-text tabular" }, String(p.quantidade)),
      el("button", { class: "btn btn-outline-secondary", type: "button", "aria-label": "Aumentar",
        onclick: () => { p.quantidade = Math.min(99, p.quantidade + 1); desenharPedido(); } }, "+"));
    const obs = el("input", { class: "form-control form-control-sm mt-1", placeholder: "Observação (ex.: sem gelo)", maxlength: 140,
      value: p.observacao, "aria-label": `Observação para ${p.item.descricao}` });
    obs.addEventListener("input", () => (p.observacao = obs.value));
    tbody.append(el("tr", {}, el("td", {}, qtd), el("td", {}, p.item.descricao, obs),
      el("td", { class: "text-end tabular" }, moeda(p.item.preco_centavos * p.quantidade)),
      el("td", {}, el("button", { class: "btn btn-sm btn-link text-danger", "aria-label": "Remover",
        onclick: () => { pedido.splice(idx, 1); desenharPedido(); } }, icone("trash")))));
  });
  const total = pedido.reduce((s, p) => s + p.item.preco_centavos * p.quantidade, 0);
  $("#resumo-pedido").textContent = pedido.length ? `${pedido.length} item(ns) · ${moeda(total)} + taxa` : "Nenhum item no pedido.";
  $("#enviar").disabled = !pedido.length;
}

async function enviar() {
  const token = await confirmarComPin("lancar", "Confirmar pedido");
  if (!token) return;
  await comCarregando($("#enviar"), async () => {
    try {
      const c = await post(`/contas/${id}/lancamentos`, {
        itens: pedido.map((p) => ({ codigo: p.item.codigo, quantidade: p.quantidade, observacao: p.observacao || null })),
      }, cabecalhoOperacao(token));
      pedido.length = 0;
      desenharPedido();
      renderizarConta(c);
      toast("Pedido enviado para preparo.");
    } catch (e) {
      erro(e);
    }
  });
}

async function estornar(item) {
  const token = await autorizarAdministrador("estornar", `Estornar “${item.descricao}”`);
  if (!token) return;
  try {
    await post(`/lancamentos/${item.id}/estornar`, undefined, cabecalhoElevacao(token));
    toast("Item estornado.");
    carregar();
  } catch (e) {
    erro(e);
  }
}

$("#busca").addEventListener("input", (ev) => buscar(ev.target.value));
$("#busca").addEventListener("keydown", (ev) => {
  if (ev.key === "Enter") {
    ev.preventDefault();
    $("#resultados button")?.click();
  }
});
$("#enviar").addEventListener("click", enviar);
$("#atualizar").addEventListener("click", () => carregar().catch(erro));

try {
  const [, itens] = await Promise.all([carregar(), get("/itens", { ativo: true, tamanho: 500 })]);
  cardapio = itens.itens;
  iniciarPolling(carregar, 10000, { imediato: false }); // acompanha o status dos itens na cozinha/balcão
} catch (e) {
  erro(e);
}
