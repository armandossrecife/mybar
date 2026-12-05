// Atualização periódica (ADR-08): pausa quando a aba está oculta e retoma ao voltar.
export function iniciarPolling(fn, intervaloMs = 3000, { imediato = true } = {}) {
  let timer = null;
  let parado = false;
  const ciclo = async () => {
    if (parado) return;
    try {
      await fn();
    } catch (e) {
      console.warn("Falha na atualização automática", e);
    }
    if (!parado && !document.hidden) timer = setTimeout(ciclo, intervaloMs);
  };
  const visibilidade = () => {
    clearTimeout(timer);
    if (!document.hidden) ciclo();
  };
  document.addEventListener("visibilitychange", visibilidade);
  if (imediato) ciclo();
  else timer = setTimeout(ciclo, intervaloMs);
  return () => {
    parado = true;
    clearTimeout(timer);
    document.removeEventListener("visibilitychange", visibilidade);
  };
}
