// T08 — Tipos de item (UC07, RF-18).
import { del, get, patch, post } from "../core/api.js";
import { $, abrirModal, badge, campo, confirmar, el, erro, icone, interruptor, limpar, toast } from "../core/dom.js";
import { bpDeTexto, percentual, valorParaCampo } from "../core/format.js";
import { montarLayout } from "../core/layout.js";

await montarLayout({ perfis: ["ADMIN"] });

async function carregar() {
  const tbody = limpar($("#tabela"));
  for (const t of await get("/tipos")) {
    tbody.append(el("tr", {}, el("td", {}, String(t.codigo)), el("td", {}, t.descricao, t.sistema && el("span", { class: "badge text-bg-light border ms-2" }, "sistema")),
      el("td", { class: "text-end tabular" }, percentual(t.percentual_servico_bp)),
      el("td", {}, t.preparo_cozinha ? "Cozinha" : "Balcão"),
      el("td", {}, t.ativo ? badge("Ativo", "success") : badge("Inativo", "secondary")),
      el("td", { class: "text-end" }, el("div", { class: "btn-group btn-group-sm" },
        el("button", { class: "btn btn-outline-secondary", title: "Alterar", onclick: () => editar(t) }, icone("pencil")),
        !t.sistema && el("button", { class: "btn btn-outline-danger", title: "Excluir", onclick: () => excluir(t) }, icone("trash"))))));
  }
}

function editar(t = null) {
  const codigo = el("input", { type: "number", min: 1, max: 9999, required: true, value: t ? String(t.codigo) : "", readonly: Boolean(t) });
  const descricao = el("input", { required: true, maxlength: 60, value: t?.descricao || "" });
  const taxa = el("input", { inputmode: "decimal", required: true, value: t ? valorParaCampo(t.percentual_servico_bp) : "10,00" });
  const cozinha = interruptor("Preparo na cozinha (senão, no balcão)", t ? t.preparo_cozinha : false);
  const ativo = interruptor("Tipo ativo", t ? t.ativo : true);
  const form = el("form", { id: "form-tipo", novalidate: true }, campo("Código", codigo), campo("Descrição", descricao),
    campo("Taxa de serviço (%)", taxa, "De 0 a 30%. Mudanças valem só para lançamentos futuros."), cozinha.no, !t?.sistema && ativo.no);
  const salvar = el("button", { type: "submit", class: "btn btn-primary", form: "form-tipo" }, "Salvar");
  const m = abrirModal({ titulo: t ? `Alterar tipo ${t.descricao}` : "Novo tipo", corpo: form, botoes: [salvar] });
  form.addEventListener("submit", async (ev) => {
    ev.preventDefault();
    const dados = { descricao: descricao.value, percentual_servico_bp: bpDeTexto(taxa.value), preparo_cozinha: cozinha.input.checked };
    if (!t?.sistema) dados.ativo = ativo.input.checked;
    if (Number.isNaN(dados.percentual_servico_bp)) return toast("Percentual inválido.", "danger");
    try {
      if (t) await patch(`/tipos/${t.id}`, dados);
      else await post("/tipos", { ...dados, codigo: Number(codigo.value) });
      m.fechar();
      toast("Tipo salvo.");
      carregar();
    } catch (e) {
      erro(e);
    }
  });
}

async function excluir(t) {
  if (!(await confirmar("Excluir tipo", `Excluir “${t.descricao}”? Se houver itens vinculados, será apenas inativado.`, { rotulo: "Excluir", cor: "danger" }))) return;
  try {
    const r = await del(`/tipos/${t.id}`);
    toast(r.resultado === "inativado" ? "Tipo inativado (possui itens)." : "Tipo excluído.");
    carregar();
  } catch (e) {
    erro(e);
  }
}

$("#novo").addEventListener("click", () => editar());
carregar().catch(erro);
