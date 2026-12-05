// Tema claro / escuro / automático com o atributo data-bs-theme do Bootstrap 5.3.
// A aplicação inicial (sem "piscar") é feita por /assets/js/theme-init.js no <head>.
const CHAVE = "mybar-tema";

function ler() {
  try {
    return localStorage.getItem(CHAVE);
  } catch {
    return null;
  }
}

export function temaEscolhido() {
  return ler() || document.documentElement.dataset.temaPadrao || "auto";
}

export function aplicarTema(escolha) {
  try {
    localStorage.setItem(CHAVE, escolha);
  } catch {
    /* navegação privada */
  }
  const efetivo = escolha === "auto" ? (matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light") : escolha;
  document.documentElement.setAttribute("data-bs-theme", efetivo);
  document.dispatchEvent(new CustomEvent("tema-alterado", { detail: { escolha, efetivo } }));
}

export const TEMAS = [
  { valor: "light", rotulo: "Claro", icone: "sun" },
  { valor: "dark", rotulo: "Escuro", icone: "moon-stars" },
  { valor: "auto", rotulo: "Automático", icone: "circle-half" },
];
