// Carregado de forma síncrona no <head> de cada página, antes do CSS, para evitar o "piscar" de tema.
(function () {
  var t = null;
  try { t = localStorage.getItem("mybar-tema"); } catch (e) { /* navegação privada */ }
  t = t || document.documentElement.getAttribute("data-tema-padrao") || "auto";
  if (t === "auto") t = window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light";
  document.documentElement.setAttribute("data-bs-theme", t);
})();
