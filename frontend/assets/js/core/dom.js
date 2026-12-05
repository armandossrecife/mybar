// Utilitários de interface. Todo texto vindo de dados entra por textContent (nunca innerHTML) — risco R4.

/** Cria elemento: el("button", { class: "btn", onclick: fn, dataset: { id: 1 } }, "Texto", outroNo) */
export function el(tag, props = {}, ...filhos) {
  const no = document.createElement(tag);
  for (const [k, v] of Object.entries(props || {})) {
    if (v === undefined || v === null || v === false) continue;
    if (k === "class") no.className = v;
    else if (k === "dataset") Object.assign(no.dataset, v);
    else if (k.startsWith("on") && typeof v === "function") no.addEventListener(k.slice(2), v);
    else if (k in no && typeof v !== "string") no[k] = v;
    else no.setAttribute(k, v === true ? "" : v);
  }
  for (const f of filhos.flat()) {
    if (f === undefined || f === null || f === false) continue;
    no.append(f instanceof Node ? f : document.createTextNode(String(f)));
  }
  return no;
}

export const $ = (sel, raiz = document) => raiz.querySelector(sel);
export const $$ = (sel, raiz = document) => [...raiz.querySelectorAll(sel)];

export function limpar(no) {
  no.replaceChildren();
  return no;
}

export const icone = (nome) => el("i", { class: `bi bi-${nome}`, "aria-hidden": "true" });

export const badge = (texto, cor) => el("span", { class: `badge text-bg-${cor}` }, texto);

/** Mensagem flutuante (Bootstrap toast). */
export function toast(mensagem, tipo = "success") {
  let area = $("#toasts");
  if (!area) {
    area = el("div", { id: "toasts", class: "toast-container position-fixed bottom-0 end-0 p-3", "aria-live": "polite" });
    document.body.append(area);
  }
  const t = el(
    "div",
    { class: `toast align-items-center text-bg-${tipo} border-0`, role: "status" },
    el("div", { class: "d-flex" }, el("div", { class: "toast-body" }, mensagem),
      el("button", { type: "button", class: "btn-close btn-close-white me-2 m-auto", "data-bs-dismiss": "toast", "aria-label": "Fechar" })),
  );
  area.append(t);
  const bt = new window.bootstrap.Toast(t, { delay: tipo === "danger" ? 7000 : 3500 });
  t.addEventListener("hidden.bs.toast", () => t.remove());
  bt.show();
}

/** Exibe um erro da API (ErroApi) ou genérico. */
export function erro(e) {
  console.error(e);
  const lista = e?.problema?.erros?.map((x) => `${x.campo}: ${x.mensagem}`).join("; ");
  const extra = e?.problema?.comandas ? ` Comandas: ${e.problema.comandas.join(", ")}.` : "";
  toast(`${e?.message || "Erro inesperado."}${lista ? ` (${lista})` : ""}${extra}`, "danger");
}

/**
 * Abre um modal Bootstrap. `corpo` é um Node; `botoes` são nós (ex.: btn primário de submit).
 * Retorna { modal, elemento, fechar }. O modal é removido do DOM ao fechar.
 */
export function abrirModal({ titulo, corpo, botoes = [], tamanho = "", aoFechar }) {
  const id = `m${Math.random().toString(36).slice(2)}`;
  const elemento = el(
    "div",
    { class: "modal fade", tabindex: "-1", "aria-labelledby": `${id}-t`, "aria-modal": "true", role: "dialog" },
    el("div", { class: `modal-dialog modal-dialog-centered ${tamanho}` },
      el("div", { class: "modal-content" },
        el("div", { class: "modal-header" },
          el("h2", { class: "modal-title fs-5", id: `${id}-t` }, titulo),
          el("button", { type: "button", class: "btn-close", "data-bs-dismiss": "modal", "aria-label": "Fechar" })),
        el("div", { class: "modal-body" }, corpo),
        el("div", { class: "modal-footer" },
          el("button", { type: "button", class: "btn btn-outline-secondary", "data-bs-dismiss": "modal" }, "Cancelar"), ...botoes))),
  );
  document.body.append(elemento);
  const modal = new window.bootstrap.Modal(elemento);
  elemento.addEventListener("hidden.bs.modal", () => {
    aoFechar?.();
    modal.dispose();
    elemento.remove();
  });
  elemento.addEventListener("shown.bs.modal", () => $("input:not([readonly]):not([type=hidden]), select, textarea", elemento)?.focus());
  modal.show();
  return { modal, elemento, fechar: () => modal.hide() };
}

/** Diálogo de confirmação. Resolve true/false. */
export function confirmar(titulo, mensagem, { rotulo = "Confirmar", cor = "primary" } = {}) {
  return new Promise((resolve) => {
    let ok = false;
    const btn = el("button", { type: "button", class: `btn btn-${cor}` }, rotulo);
    const corpo = Array.isArray(mensagem)
      ? el("div", {}, el("p", {}, mensagem[0]), el("ul", {}, mensagem.slice(1).map((m) => el("li", {}, m))))
      : el("p", { class: "mb-0" }, mensagem);
    const m = abrirModal({ titulo, corpo, botoes: [btn], aoFechar: () => resolve(ok) });
    btn.addEventListener("click", () => {
      ok = true;
      m.fechar();
    });
  });
}

/** Campo de formulário com rótulo acessível. */
export function campo(rotulo, input, ajuda) {
  input.id ||= `c${Math.random().toString(36).slice(2)}`;
  input.classList.add(input.tagName === "SELECT" ? "form-select" : "form-control");
  const ajudaEl = ajuda ? el("div", { class: "form-text", id: `${input.id}-ajuda` }, ajuda) : null;
  if (ajudaEl) input.setAttribute("aria-describedby", ajudaEl.id);
  return el("div", { class: "mb-3" }, el("label", { class: "form-label", for: input.id }, rotulo), input, ajudaEl);
}

export function interruptor(rotulo, marcado = false) {
  const input = el("input", { class: "form-check-input", type: "checkbox", role: "switch", checked: marcado });
  input.id = `s${Math.random().toString(36).slice(2)}`;
  return { input, no: el("div", { class: "form-check form-switch mb-3" }, input, el("label", { class: "form-check-label", for: input.id }, rotulo)) };
}

export function opcoes(select, itens, { valor = "id", texto = "nome", selecionado, vazio } = {}) {
  limpar(select);
  if (vazio !== undefined) select.append(el("option", { value: "" }, vazio));
  for (const i of itens) {
    const v = typeof valor === "function" ? valor(i) : i[valor];
    select.append(el("option", { value: v, selected: String(v) === String(selecionado) }, typeof texto === "function" ? texto(i) : i[texto]));
  }
  return select;
}

/** Linha vazia de tabela com mensagem. */
export const linhaVazia = (colunas, msg) => el("tr", {}, el("td", { colspan: colunas, class: "text-center text-body-secondary py-4" }, msg));

/** Desabilita o botão durante uma ação assíncrona. */
export async function comCarregando(botao, fn) {
  botao.disabled = true;
  const original = botao.innerHTML;
  botao.prepend(el("span", { class: "spinner-border spinner-border-sm me-2", "aria-hidden": "true" }));
  try {
    return await fn();
  } finally {
    botao.disabled = false;
    botao.innerHTML = original;
  }
}

/** Baixa um Response como arquivo. */
export async function baixar(resposta, nomePadrao) {
  const blob = await resposta.blob();
  const cd = resposta.headers.get("content-disposition") || "";
  const nome = /filename="?([^"]+)"?/.exec(cd)?.[1] || nomePadrao;
  const url = URL.createObjectURL(blob);
  const a = el("a", { href: url, download: nome });
  document.body.append(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 2000);
}
