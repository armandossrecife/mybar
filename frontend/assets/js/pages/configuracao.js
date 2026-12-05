// T10 — Expediente e categorias de ingresso (UC09, RF-20, RF-21).
import { get, patch, post } from "../core/api.js";
import { $, abrirModal, badge, campo, confirmar, el, erro, icone, interruptor, limpar, toast } from "../core/dom.js";
import { centavosDeTexto, dataHora, moeda, valorParaCampo } from "../core/format.js";
import { atualizarExpediente, montarLayout } from "../core/layout.js";

await montarLayout({ perfis: ["ADMIN"] });

async function carregarExpediente() {
  const s = await atualizarExpediente();
  const aberto = s?.modo === "ATENDIMENTO";
  $("#modo").replaceChildren(aberto ? badge("Modo Atendimento", "success") : badge("Modo Gestão", "secondary"));
  const ref = s?.atual || s?.ultimo;
  $("#detalhe-expediente").textContent = !ref ? "Nenhum expediente registrado." : aberto
    ? `Aberto em ${dataHora(ref.aberto_em)}.` : `Último expediente: ${dataHora(ref.aberto_em)} a ${dataHora(ref.encerrado_em)}.`;
  $("#abrir").classList.toggle("d-none", aberto);
  $("#encerrar").classList.toggle("d-none", !aberto);
}

async function carregarCategorias() {
  const tbody = limpar($("#categorias"));
  for (const c of await get("/categorias-ingresso")) {
    tbody.append(el("tr", {}, el("td", {}, c.nome), el("td", { class: "text-end tabular" }, moeda(c.valor_centavos)),
      el("td", {}, c.padrao ? badge("Padrão", "primary") : ""), el("td", {}, c.ativa ? badge("Ativa", "success") : badge("Inativa", "secondary")),
      el("td", { class: "text-end" }, el("button", { class: "btn btn-sm btn-outline-secondary", title: "Alterar", onclick: () => editar(c) }, icone("pencil")))));
  }
}

function editar(c = null) {
  const nome = el("input", { required: true, maxlength: 60, value: c?.nome || "" });
  const valor = el("input", { inputmode: "decimal", required: true, value: c ? valorParaCampo(c.valor_centavos) : "" });
  const padrao = interruptor("Categoria padrão", c?.padrao || false);
  const ativa = interruptor("Ativa", c ? c.ativa : true);
  const form = el("form", { id: "form-cat", novalidate: true }, campo("Nome", nome), campo("Valor (R$)", valor), padrao.no, ativa.no);
  const salvar = el("button", { type: "submit", class: "btn btn-primary", form: "form-cat" }, "Salvar");
  const m = abrirModal({ titulo: c ? `Alterar ${c.nome}` : "Nova categoria de ingresso", corpo: form, botoes: [salvar] });
  form.addEventListener("submit", async (ev) => {
    ev.preventDefault();
    const dados = { nome: nome.value, valor_centavos: centavosDeTexto(valor.value), padrao: padrao.input.checked, ativa: ativa.input.checked };
    if (Number.isNaN(dados.valor_centavos)) return toast("Valor inválido.", "danger");
    try {
      if (c) await patch(`/categorias-ingresso/${c.id}`, dados);
      else await post("/categorias-ingresso", dados);
      m.fechar();
      toast("Categoria salva.");
      carregarCategorias();
    } catch (e) {
      erro(e);
    }
  });
}

$("#abrir").addEventListener("click", async () => {
  try {
    await post("/expediente/abrir");
    toast("Expediente aberto. Sistema em modo Atendimento.");
    carregarExpediente();
  } catch (e) {
    erro(e);
  }
});
$("#encerrar").addEventListener("click", async () => {
  if (!(await confirmar("Encerrar expediente", "Encerrar o expediente e voltar ao modo Gestão?", { cor: "danger", rotulo: "Encerrar" }))) return;
  try {
    await post("/expediente/encerrar");
    toast("Expediente encerrado.");
    carregarExpediente();
    if (await confirmar("Relatório do expediente", "Deseja emitir o relatório de contas de hoje?", { rotulo: "Abrir relatório" })) {
      window.location.assign("/pages/relatorio.html");
    }
  } catch (e) {
    erro(e);
  }
});
$("#nova-categoria").addEventListener("click", () => editar());
Promise.all([carregarExpediente(), carregarCategorias()]).catch(erro);
