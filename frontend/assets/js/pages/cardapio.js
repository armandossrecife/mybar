// T07 — Itens do cardápio (UC06, RF-17, RN12, RN16).
import { del, get, patch, post } from "../core/api.js";
import { $, abrirModal, badge, campo, confirmar, el, erro, icone, interruptor, limpar, linhaVazia, opcoes, toast } from "../core/dom.js";
import { centavosDeTexto, moeda, percentual, valorParaCampo } from "../core/format.js";
import { montarLayout } from "../core/layout.js";

await montarLayout({ perfis: ["ADMIN"] });
let tipos = [];

async function carregarTipos() {
  tipos = (await get("/tipos")).filter((t) => !t.sistema);
  opcoes($("#f-tipo"), tipos, { texto: "descricao", vazio: "Todos" });
}

async function pesquisar() {
  const termo = $("#f-descricao").value.trim();
  const r = await get("/itens", { codigo: /^\d+$/.test(termo) ? termo : undefined, descricao: /^\d+$/.test(termo) ? undefined : termo,
    tipo_id: $("#f-tipo").value, ativo: $("#f-ativo").value, tamanho: 500 });
  const tbody = limpar($("#tabela"));
  for (const i of r.itens) {
    tbody.append(el("tr", {}, el("td", {}, String(i.codigo)), el("td", {}, i.descricao), el("td", {}, i.tipo_descricao),
      el("td", { class: "text-end tabular" }, moeda(i.preco_centavos)), el("td", { class: "text-end tabular" }, percentual(i.percentual_servico_bp)),
      el("td", {}, i.ativo ? badge("Ativo", "success") : badge("Inativo", "secondary")),
      el("td", { class: "text-end" }, el("div", { class: "btn-group btn-group-sm" },
        el("button", { class: "btn btn-outline-secondary", title: "Alterar", onclick: () => editar(i) }, icone("pencil")),
        el("button", { class: "btn btn-outline-danger", title: "Excluir", onclick: () => excluir(i) }, icone("trash"))))));
  }
  if (!r.itens.length) tbody.append(linhaVazia(7, "Nenhum item encontrado."));
}

function editar(item = null) {
  const codigo = el("input", { type: "number", min: 1, max: 9999, required: true, value: item ? String(item.codigo) : "", readonly: Boolean(item) });
  const descricao = el("input", { required: true, maxlength: 120, value: item?.descricao || "" });
  const tipo = opcoes(el("select", {}), tipos.filter((t) => t.ativo || t.id === item?.tipo_id), { texto: (t) => `${t.descricao} (${percentual(t.percentual_servico_bp)})`,
    selecionado: item?.tipo_id });
  const preco = el("input", { inputmode: "decimal", required: true, value: item ? valorParaCampo(item.preco_centavos) : "" });
  const ativo = interruptor("Item ativo", item ? item.ativo : true);
  const form = el("form", { id: "form-item", novalidate: true },
    campo("Código", codigo, item ? "O código não pode ser alterado (RN16)." : undefined), campo("Descrição", descricao),
    campo("Tipo", tipo, "A taxa de serviço é herdada do tipo."), campo("Preço (R$)", preco, "Novos preços valem só para lançamentos futuros (RN05)."), ativo.no);
  const salvar = el("button", { type: "submit", class: "btn btn-primary", form: "form-item" }, "Salvar");
  const m = abrirModal({ titulo: item ? `Alterar item ${item.codigo}` : "Novo item", corpo: form, botoes: [salvar] });
  form.addEventListener("submit", async (ev) => {
    ev.preventDefault();
    const dados = { descricao: descricao.value, tipo_id: Number(tipo.value), preco_centavos: centavosDeTexto(preco.value), ativo: ativo.input.checked };
    if (Number.isNaN(dados.preco_centavos)) return toast("Preço inválido.", "danger");
    try {
      if (item) await patch(`/itens/${item.id}`, dados);
      else await post("/itens", { ...dados, codigo: Number(codigo.value) });
      m.fechar();
      toast("Item salvo.");
      pesquisar();
    } catch (e) {
      erro(e);
    }
  });
}

async function excluir(item) {
  if (!(await confirmar("Excluir item", `Excluir “${item.descricao}”? Se já foi lançado em alguma conta, será apenas inativado (RN12).`,
    { rotulo: "Excluir", cor: "danger" }))) return;
  try {
    const r = await del(`/itens/${item.id}`);
    toast(r.resultado === "inativado" ? "Item inativado (já possui lançamentos)." : "Item excluído.");
    pesquisar();
  } catch (e) {
    erro(e);
  }
}

$("#filtros").addEventListener("submit", (ev) => { ev.preventDefault(); pesquisar().catch(erro); });
$("#novo").addEventListener("click", () => editar());
await carregarTipos();
pesquisar().catch(erro);
