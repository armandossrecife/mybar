// Modais de autorização: PIN do operador (SF01) e credenciais de Administrador (SF02).
// Cada um devolve o token a ser enviado no cabeçalho da chamada seguinte, ou null se cancelado.
import { post, sessao } from "./api.js";
import { campo, el } from "./dom.js";

function modalCredencial({ titulo, descricao, campos, enviar }) {
  return new Promise((resolve) => {
    let token = null;
    const alerta = el("div", { class: "alert alert-danger py-2 d-none", role: "alert" });
    const form = el("form", { novalidate: true }, el("p", { class: "text-body-secondary small" }, descricao), alerta,
      ...campos.map((c) => c.no));
    const botao = el("button", { type: "submit", class: "btn btn-primary", form: "" }, "Confirmar");
    const id = `f${Math.random().toString(36).slice(2)}`;
    form.id = id;
    botao.setAttribute("form", id);
    const modal = window.bootstrap.Modal;
    const elemento = el("div", { class: "modal fade", tabindex: "-1", role: "dialog", "aria-modal": "true", "aria-label": titulo },
      el("div", { class: "modal-dialog modal-dialog-centered modal-sm" },
        el("div", { class: "modal-content" },
          el("div", { class: "modal-header" }, el("h2", { class: "modal-title fs-5" }, titulo),
            el("button", { type: "button", class: "btn-close", "data-bs-dismiss": "modal", "aria-label": "Fechar" })),
          el("div", { class: "modal-body" }, form),
          el("div", { class: "modal-footer" },
            el("button", { type: "button", class: "btn btn-outline-secondary", "data-bs-dismiss": "modal" }, "Cancelar"), botao))));
    document.body.append(elemento);
    const m = new modal(elemento);
    elemento.addEventListener("shown.bs.modal", () => campos.find((c) => !c.input.value)?.input.focus() || campos[0].input.focus());
    elemento.addEventListener("hidden.bs.modal", () => {
      m.dispose();
      elemento.remove();
      resolve(token);
    });
    form.addEventListener("submit", async (ev) => {
      ev.preventDefault();
      botao.disabled = true;
      alerta.classList.add("d-none");
      try {
        token = await enviar();
        m.hide();
      } catch (e) {
        alerta.textContent = e.message;
        alerta.classList.remove("d-none");
        campos.at(-1).input.select();
      } finally {
        botao.disabled = false;
      }
    });
    m.show();
  });
}

/** SF01 — confirma a operação com código e PIN. O código vem preenchido com o usuário logado. */
export function confirmarComPin(acao, titulo = "Confirme com seu PIN") {
  const codigo = el("input", { type: "text", inputmode: "numeric", autocomplete: "off", required: true, maxlength: 4,
    value: String(sessao.usuario?.codigo ?? ""), name: "codigo" });
  const pin = el("input", { type: "password", inputmode: "numeric", autocomplete: "off", required: true, maxlength: 6, name: "pin" });
  return modalCredencial({
    titulo,
    descricao: "Informe seu código e PIN para registrar a operação em seu nome.",
    campos: [{ input: codigo, no: campo("Código", codigo) }, { input: pin, no: campo("PIN", pin) }],
    enviar: async () => (await post("/auth/pin", { codigo: Number(codigo.value), pin: pin.value, acao })).token,
  });
}

/** SF02 — autorização de Administrador com motivo (RN06). */
export function autorizarAdministrador(acao, titulo = "Autorização do Administrador") {
  const usuario = el("input", { type: "text", autocomplete: "off", required: true, name: "admin" });
  const senha = el("input", { type: "password", autocomplete: "off", required: true, name: "senha-admin" });
  const motivo = el("textarea", { rows: 2, required: true, minlength: 10, maxlength: 500, name: "motivo" });
  return modalCredencial({
    titulo,
    descricao: "Esta operação precisa de um Administrador. O motivo fica registrado na auditoria.",
    campos: [
      { input: usuario, no: campo("E-mail ou código do Administrador", usuario) },
      { input: senha, no: campo("Senha", senha) },
      { input: motivo, no: campo("Motivo (mín. 10 caracteres)", motivo) },
    ],
    enviar: async () => (await post("/auth/elevar", { identificador: usuario.value, senha: senha.value, motivo: motivo.value, acao })).token,
  });
}

export const cabecalhoOperacao = (token) => ({ "X-Operation-Token": token });
export const cabecalhoElevacao = (token) => ({ "X-Elevation-Token": token });
