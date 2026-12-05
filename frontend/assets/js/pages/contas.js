// T01/T02 — Pesquisa, abertura, alteração e cancelamento de contas (UC01).
import { ErroApi, api, get, post } from "../core/api.js";
import { autorizarAdministrador, cabecalhoElevacao, cabecalhoOperacao, confirmarComPin } from "../core/autorizacao.js";
import { $, abrirModal, badge, campo, el, erro, icone, limpar, linhaVazia, opcoes, toast } from "../core/dom.js";
import { STATUS_CONTA, celular, cpfValido, dataHora, mascararCpf, moeda, somenteDigitos } from "../core/format.js";
import { montarLayout } from "../core/layout.js";

await montarLayout({ perfis: ["GARCOM", "ADMIN"] });

async function pesquisar() {
  const f = new FormData($("#filtros"));
  const tbody = limpar($("#tabela"));
  try {
    const r = await get("/contas", { numero: f.get("numero"), cpf: somenteDigitos(f.get("cpf")), nome: f.get("nome"), status: f.get("status") });
    $("#total-contas").textContent = `${r.total} conta(s) encontrada(s)`;
    if (!r.itens.length) return tbody.append(linhaVazia(9, "Nenhuma conta encontrada."));
    for (const c of r.itens) tbody.append(linha(c));
  } catch (e) {
    erro(e);
  }
}

function linha(c) {
  const st = STATUS_CONTA[c.status];
  const aberta = c.status === "ABERTA";
  const acoes = el("div", { class: "btn-group btn-group-sm" },
    el("a", { class: "btn btn-outline-primary", href: `/pages/conta.html?id=${c.id}`, title: "Extrato e lançamentos" }, icone("list-ul"), " Abrir"),
    aberta && el("a", { class: "btn btn-outline-success", href: `/pages/fechamento.html?id=${c.id}`, title: "Fechar conta" }, icone("cash-coin")),
    aberta && el("button", { class: "btn btn-outline-secondary", title: "Alterar", onclick: () => alterar(c) }, icone("pencil")),
    aberta && el("button", { class: "btn btn-outline-danger", title: "Cancelar", onclick: () => cancelar(c) }, icone("x-circle")));
  return el("tr", { dataset: { comanda: c.numero } },
    el("td", { class: "fw-semibold" }, String(c.numero)), el("td", {}, c.cliente_nome), el("td", { class: "tabular text-nowrap" }, c.cpf_mascarado),
    el("td", { class: "tabular text-nowrap" }, celular(c.celular)), el("td", { class: "text-nowrap" }, dataHora(c.aberta_em)), el("td", {}, badge(st.rotulo, st.cor)),
    el("td", { class: "text-end tabular text-nowrap" }, moeda(c.total_centavos)), el("td", { class: "text-end tabular text-nowrap" }, moeda(c.saldo_centavos)),
    el("td", { class: "text-end text-nowrap" }, acoes));
}

// ------------------------------------------------------------------ abrir conta (A1)
async function novaConta() {
  const categorias = await get("/categorias-ingresso", { ativa: true });
  const cpf = el("input", { name: "cpf", inputmode: "numeric", required: true, autocomplete: "off" });
  const nome = el("input", { name: "nome", required: true, maxlength: 120 });
  const cel = el("input", { name: "celular", inputmode: "tel", required: true });
  const numero = el("input", { name: "numero", type: "number", min: 1, max: 9999, required: true });
  const categoria = opcoes(el("select", { name: "categoria" }), categorias, {
    texto: (c) => `${c.nome} — ${moeda(c.valor_centavos)}`, selecionado: categorias.find((c) => c.padrao)?.id });
  cpf.addEventListener("input", () => (cpf.value = mascararCpf(cpf.value)));
  cel.addEventListener("input", () => (cel.value = celular(cel.value)));
  cpf.addEventListener("blur", async () => {
    if (!cpfValido(cpf.value)) return cpf.classList.toggle("is-invalid", cpf.value.length > 0);
    cpf.classList.remove("is-invalid");
    try {
      const cli = await get(`/clientes/${somenteDigitos(cpf.value)}`);
      nome.value = cli.nome;
      cel.value = celular(cli.celular);
    } catch (e) {
      if (!(e instanceof ErroApi && e.status === 404)) erro(e);
    }
  });
  const form = el("form", { id: "form-conta", novalidate: true },
    campo("CPF", cpf, "Cliente já cadastrado tem nome e celular preenchidos automaticamente."),
    campo("Nome", nome), campo("Celular", cel),
    el("div", { class: "row" }, el("div", { class: "col-5" }, campo("Comanda", numero)), el("div", { class: "col-7" }, campo("Ingresso", categoria))));
  const salvar = el("button", { type: "submit", class: "btn btn-mybar", form: "form-conta" }, "Abrir conta");
  const m = abrirModal({ titulo: "Nova conta", corpo: form, botoes: [salvar] });
  form.addEventListener("submit", async (ev) => {
    ev.preventDefault();
    if (!cpfValido(cpf.value)) return toast("CPF inválido.", "danger");
    const cat = categorias.find((c) => String(c.id) === categoria.value);
    const headers = {};
    if (cat?.valor_centavos === 0) {
      const elev = await autorizarAdministrador("cortesia", "Autorizar ingresso cortesia");
      if (!elev) return;
      Object.assign(headers, cabecalhoElevacao(elev));
    }
    const token = await confirmarComPin("abrir_conta");
    if (!token) return;
    try {
      const conta = await post("/contas", { cpf: somenteDigitos(cpf.value), nome: nome.value, celular: somenteDigitos(cel.value),
        numero: Number(numero.value), categoria_ingresso_id: Number(categoria.value) }, { ...headers, ...cabecalhoOperacao(token) });
      m.fechar();
      toast(`Conta ${conta.numero} aberta.`);
      window.location.assign(`/pages/conta.html?id=${conta.id}`);
    } catch (e) {
      erro(e);
    }
  });
}

// ------------------------------------------------------------------ alterar (A2)
function alterar(c) {
  const nome = el("input", { name: "nome", value: c.cliente_nome, required: true });
  const cel = el("input", { name: "celular", value: celular(c.celular), required: true });
  const numero = el("input", { name: "numero", type: "number", min: 1, max: 9999, value: String(c.numero), required: true });
  cel.addEventListener("input", () => (cel.value = celular(cel.value)));
  const form = el("form", { id: "form-alterar" }, el("p", { class: "small text-body-secondary" }, `CPF ${c.cpf_mascarado} · aberta em ${dataHora(c.aberta_em)}`),
    campo("Nome", nome), campo("Celular", cel), campo("Comanda", numero, "Só pode mudar enquanto não houver itens lançados (RN04)."));
  const salvar = el("button", { type: "submit", class: "btn btn-primary", form: "form-alterar" }, "Salvar");
  const m = abrirModal({ titulo: `Alterar conta ${c.numero}`, corpo: form, botoes: [salvar] });
  form.addEventListener("submit", async (ev) => {
    ev.preventDefault();
    const token = await confirmarComPin("alterar_conta");
    if (!token) return;
    try {
      await api(`/contas/${c.id}`, { method: "PATCH", headers: cabecalhoOperacao(token),
        body: { versao: c.versao, nome: nome.value, celular: somenteDigitos(cel.value), numero: Number(numero.value) } });
      m.fechar();
      toast("Conta alterada.");
      pesquisar();
    } catch (e) {
      erro(e);
    }
  });
}

// ------------------------------------------------------------------ cancelar (A4)
function cancelar(c) {
  const motivo = el("textarea", { rows: 2, required: true, minlength: 10, name: "motivo" });
  const form = el("form", { id: "form-cancelar" }, el("p", {}, `Cancelar a conta ${c.numero} de ${c.cliente_nome}? O ingresso será estornado.`),
    campo("Motivo (mín. 10 caracteres)", motivo));
  const btn = el("button", { type: "submit", class: "btn btn-danger", form: "form-cancelar" }, "Cancelar conta");
  const m = abrirModal({ titulo: "Cancelar conta", corpo: form, botoes: [btn] });
  form.addEventListener("submit", async (ev) => {
    ev.preventDefault();
    const token = await confirmarComPin("cancelar_conta");
    if (!token) return;
    try {
      await post(`/contas/${c.id}/cancelar`, { motivo: motivo.value }, cabecalhoOperacao(token));
      m.fechar();
      toast("Conta cancelada.");
      pesquisar();
    } catch (e) {
      erro(e);
    }
  });
}

$("#filtros").addEventListener("submit", (ev) => {
  ev.preventDefault();
  pesquisar();
});
$("#f-cpf").addEventListener("input", (ev) => (ev.target.value = mascararCpf(ev.target.value)));
$("#nova-conta").addEventListener("click", () => novaConta().catch(erro));
pesquisar();
