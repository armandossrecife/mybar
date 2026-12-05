// T04 — Fechamento da conta e registro de pagamentos (UC03, RF-10 a RF-14).
import { ErroApi, api, get, post } from "../core/api.js";
import { autorizarAdministrador, cabecalhoElevacao, cabecalhoOperacao, confirmarComPin } from "../core/autorizacao.js";
import { $, comCarregando, confirmar, el, erro, icone, limpar, linhaVazia, toast } from "../core/dom.js";
import { FORMAS, celular, centavosDeTexto, hora, moeda, valorParaCampo } from "../core/format.js";
import { montarLayout } from "../core/layout.js";

await montarLayout({ perfis: ["GARCOM", "ADMIN"] });
const id = new URLSearchParams(window.location.search).get("id");
$("#voltar").href = `/pages/conta.html?id=${id}`;
const tipos = Object.fromEntries((await get("/tipos")).map((t) => [t.id, t.descricao]));
let conta = null;

function renderizar(c) {
  conta = c;
  if (c.status !== "ABERTA") {
    toast(`A conta está ${c.status.toLowerCase()}.`, "warning");
    window.location.replace(`/pages/conta.html?id=${c.id}`);
    return;
  }
  $("#numero").textContent = c.numero;
  $("#cliente").textContent = `${c.cliente_nome} · ${c.cpf_mascarado} · ${celular(c.celular)}`;
  const porTipo = limpar($("#por-tipo"));
  for (const [tipoId, valor] of Object.entries(c.por_tipo)) {
    porTipo.append(el("tr", {}, el("td", {}, tipos[tipoId] || `Tipo ${tipoId}`), el("td", { class: "text-end" }, moeda(valor))));
  }
  $("#subtotal").textContent = moeda(c.subtotal_centavos);
  $("#taxa").textContent = c.taxa_dispensada ? "dispensada" : moeda(c.taxa_servico_centavos);
  $("#dispensar").classList.toggle("d-none", c.taxa_dispensada || c.taxa_servico_centavos === 0);
  $("#total").textContent = moeda(c.total_centavos);

  const tbody = limpar($("#pagamentos"));
  const ativos = c.pagamentos.filter((p) => p.ativo);
  for (const p of ativos) {
    tbody.append(el("tr", {}, el("td", {}, FORMAS[p.forma]), el("td", {}, hora(p.registrado_em)),
      el("td", { class: "text-end" }, moeda(p.valor_centavos)),
      el("td", { class: "text-end" }, el("button", { class: "btn btn-sm btn-link text-danger", title: "Excluir pagamento",
        onclick: () => excluir(p) }, icone("trash")))));
  }
  if (!ativos.length) tbody.append(linhaVazia(4, "Nenhum pagamento registrado."));
  $("#saldo").textContent = moeda(c.saldo_centavos);
  $("#valor").value = valorParaCampo(c.saldo_centavos);
  $("#form-pagamento").classList.toggle("d-none", c.saldo_centavos === 0);
  $("#concluir").disabled = c.saldo_centavos !== 0;
  atualizarTroco();
}

function atualizarTroco() {
  const dinheiro = $("#forma").value === "DINHEIRO";
  $("#grupo-recebido").classList.toggle("d-none", !dinheiro);
  const valor = centavosDeTexto($("#valor").value);
  const recebido = centavosDeTexto($("#recebido").value);
  $("#troco").textContent = dinheiro && recebido > valor ? `Troco: ${moeda(recebido - valor)}` : "";
}

async function registrar(ev) {
  ev.preventDefault();
  const valor = centavosDeTexto($("#valor").value);
  if (!(valor > 0)) return toast("Informe um valor válido.", "danger");
  const forma = $("#forma").value;
  const recebido = forma === "DINHEIRO" && $("#recebido").value ? centavosDeTexto($("#recebido").value) : null;
  const token = await confirmarComPin("pagar", `Registrar ${moeda(valor)} em ${FORMAS[forma]}`);
  if (!token) return;
  await comCarregando($("#registrar"), async () => {
    try {
      const r = await post(`/contas/${id}/pagamentos`, { forma, valor_centavos: valor, recebido_centavos: recebido }, cabecalhoOperacao(token));
      $("#recebido").value = "";
      toast(r.troco_centavos ? `Pagamento registrado. Troco: ${moeda(r.troco_centavos)}` : "Pagamento registrado.");
      renderizar(r.conta);
    } catch (e) {
      erro(e);
    }
  });
}

async function excluir(p) {
  const token = await autorizarAdministrador("excluir_pagamento", `Excluir pagamento de ${moeda(p.valor_centavos)}`);
  if (!token) return;
  try {
    renderizar(await post(`/pagamentos/${p.id}/excluir`, undefined, cabecalhoElevacao(token)));
    toast("Pagamento excluído.");
  } catch (e) {
    erro(e);
  }
}

async function dispensar() {
  if (!(await confirmar("Dispensar taxa de serviço", `Retirar ${moeda(conta.taxa_servico_centavos)} de taxa a pedido do cliente?`))) return;
  const token = await confirmarComPin("dispensar_taxa");
  if (!token) return;
  try {
    renderizar(await post(`/contas/${id}/taxa-servico/dispensar`, undefined, cabecalhoOperacao(token)));
    toast("Taxa de serviço dispensada.");
  } catch (e) {
    erro(e);
  }
}

async function concluir() {
  const token = await confirmarComPin("fechar", "Concluir fechamento");
  if (!token) return;
  const fechar = (confirmarPendentes) =>
    api(`/contas/${id}/fechar`, { method: "POST", body: { confirmar_pendentes: confirmarPendentes }, headers: cabecalhoOperacao(token) });
  try {
    try {
      await fechar(false);
    } catch (e) {
      if (!(e instanceof ErroApi && e.codigo === "ITENS_NAO_ENTREGUES")) throw e;
      const ok = await confirmar("Itens ainda não entregues", ["Os itens abaixo ainda não foram entregues. Fechar mesmo assim?", ...e.problema.itens],
        { rotulo: "Fechar mesmo assim", cor: "warning" });
      if (!ok) return;
      await fechar(true); // o token não foi consumido pela tentativa recusada
    }
    toast("Conta fechada.");
    window.location.assign("/pages/contas.html");
  } catch (e) {
    erro(e);
  }
}

$("#form-pagamento").addEventListener("submit", registrar);
$("#forma").addEventListener("change", atualizarTroco);
$("#valor").addEventListener("input", atualizarTroco);
$("#recebido").addEventListener("input", atualizarTroco);
$("#dispensar").addEventListener("click", dispensar);
$("#concluir").addEventListener("click", concluir);
get(`/contas/${id}`).then(renderizar).catch(erro);
