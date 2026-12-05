// T09 — Usuários e perfis (UC08, RF-19, RN15).
import { get, patch, post } from "../core/api.js";
import { $, abrirModal, badge, campo, el, erro, icone, interruptor, limpar, opcoes, toast } from "../core/dom.js";
import { PERFIS } from "../core/format.js";
import { montarLayout } from "../core/layout.js";

await montarLayout({ perfis: ["ADMIN"] });
const LISTA_PERFIS = Object.entries(PERFIS).map(([valor, nome]) => ({ valor, nome }));
const REGRAS = "Senha: mín. 8 caracteres, letras e números, sem seu nome/e-mail. PIN: 4 a 6 dígitos, não sequencial nem repetido (RN15).";

async function carregar() {
  const { itens } = await get("/usuarios", { tamanho: 200 });
  const tbody = limpar($("#tabela"));
  for (const u of itens) {
    tbody.append(el("tr", {}, el("td", {}, String(u.codigo)), el("td", {}, u.nome), el("td", {}, u.email), el("td", {}, PERFIS[u.perfil]),
      el("td", {}, u.ativo ? badge("Ativo", "success") : badge("Inativo", "secondary")),
      el("td", { class: "text-end" }, el("button", { class: "btn btn-sm btn-outline-secondary", title: "Alterar", onclick: () => editar(u) }, icone("pencil")))));
  }
}

function editar(u = null) {
  const codigo = el("input", { type: "number", min: 1, max: 9999, required: true, value: u ? String(u.codigo) : "", readonly: Boolean(u) });
  const nome = el("input", { required: true, maxlength: 120, value: u?.nome || "" });
  const email = el("input", { type: "email", required: true, value: u?.email || "" });
  const perfil = opcoes(el("select", {}), LISTA_PERFIS, { valor: "valor", selecionado: u?.perfil || "GARCOM" });
  const senha = el("input", { type: "password", autocomplete: "new-password", required: !u });
  const pin = el("input", { type: "password", inputmode: "numeric", autocomplete: "off", maxlength: 6, required: !u });
  const ativo = interruptor("Usuário ativo", u ? u.ativo : true);
  const form = el("form", { id: "form-usuario", novalidate: true }, campo("Código (usado com o PIN)", codigo), campo("Nome", nome),
    campo("E-mail", email), campo("Perfil", perfil),
    el("div", { class: "row" }, el("div", { class: "col-7" }, campo(u ? "Nova senha (opcional)" : "Senha inicial", senha)),
      el("div", { class: "col-5" }, campo(u ? "Novo PIN (opcional)" : "PIN", pin))),
    el("p", { class: "form-text mt-0" }, REGRAS), u && ativo.no);
  const salvar = el("button", { type: "submit", class: "btn btn-primary", form: "form-usuario" }, "Salvar");
  const m = abrirModal({ titulo: u ? `Alterar ${u.nome}` : "Novo usuário", corpo: form, botoes: [salvar] });
  form.addEventListener("submit", async (ev) => {
    ev.preventDefault();
    try {
      if (u) {
        const dados = { nome: nome.value, email: email.value, perfil: perfil.value, ativo: ativo.input.checked };
        if (senha.value) dados.nova_senha = senha.value;
        if (pin.value) dados.novo_pin = pin.value;
        await patch(`/usuarios/${u.id}`, dados);
      } else {
        await post("/usuarios", { codigo: Number(codigo.value), nome: nome.value, email: email.value, perfil: perfil.value, senha: senha.value, pin: pin.value });
      }
      m.fechar();
      toast("Usuário salvo.");
      carregar();
    } catch (e) {
      erro(e);
    }
  });
}

$("#novo").addEventListener("click", () => editar());
carregar().catch(erro);
