import { renovar, sessao } from "../core/api.js";
import { INICIO_POR_PERFIL, entrar, marcarSessao, talvezTenhaSessao } from "../core/auth.js";
import { $ } from "../core/dom.js";

const destino = (u) => {
  const voltar = new URLSearchParams(window.location.search).get("voltar");
  return voltar && voltar.startsWith("/pages/") ? voltar : INICIO_POR_PERFIL[u.perfil];
};

// Já tem sessão (cookie de refresh válido)? Vai direto para a página inicial do perfil.
if (talvezTenhaSessao()) {
  if (await renovar()) window.location.replace(destino(sessao.usuario));
  else marcarSessao(false);
}

$("#form-login").addEventListener("submit", async (ev) => {
  ev.preventDefault();
  const alerta = $("#alerta");
  const botao = $("#botao-entrar");
  alerta.classList.add("d-none");
  botao.disabled = true;
  try {
    const u = await entrar($("#identificador").value.trim(), $("#senha").value);
    window.location.replace(destino(u));
  } catch (e) {
    alerta.textContent = e.message;
    alerta.classList.remove("d-none");
    $("#senha").select();
  } finally {
    botao.disabled = false;
  }
});
