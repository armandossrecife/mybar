// Relatório de contas por período com exportação CSV/PDF (UC10, RF-25).
import { api, get } from "../core/api.js";
import { $, baixar, comCarregando, el, erro, limpar } from "../core/dom.js";
import { FORMAS, hojeISO, moeda } from "../core/format.js";
import { montarLayout } from "../core/layout.js";

await montarLayout({ perfis: ["ADMIN"] });
$("#inicio").value = hojeISO();
$("#fim").value = hojeISO();
const periodo = () => ({ inicio: $("#inicio").value, fim: $("#fim").value });

const kpi = (rotulo, valor) => el("div", { class: "col-6 col-lg-3" }, el("div", { class: "card bg-mybar-suave border-0 h-100" },
  el("div", { class: "card-body" }, el("div", { class: "small text-body-secondary" }, rotulo), el("div", { class: "fs-4 fw-bold tabular" }, valor))));

const linhaTotal = (rotulo, valor, total) => el("tr", {}, el("td", {}, rotulo), el("td", { class: "text-end" }, moeda(valor)),
  el("td", { class: "text-end text-body-secondary" }, total ? `${((valor / total) * 100).toFixed(1).replace(".", ",")}%` : "—"));

async function gerar(ev) {
  ev?.preventDefault();
  await comCarregando($("#gerar"), async () => {
    try {
      const r = await get("/relatorios/contas", periodo());
      $("#resultado").classList.remove("d-none");
      limpar($("#kpis")).append(kpi("Contas fechadas", String(r.contas_fechadas)), kpi("Faturamento total", moeda(r.faturamento_centavos)),
        kpi("Ticket médio", moeda(r.ticket_medio_centavos)), kpi("Taxa de serviço", moeda(r.taxa_servico_centavos)));
      const t = r.faturamento_centavos;
      limpar($("#por-tipo")).append(...r.por_tipo.map((x) => linhaTotal(x.tipo, x.valor_centavos, t)),
        linhaTotal("Taxa de serviço", r.taxa_servico_centavos, t), el("tr", { class: "linha-total" }, el("td", {}, "Total"),
          el("td", { class: "text-end" }, moeda(t)), el("td", {})));
      const totalFormas = r.por_forma.reduce((s, x) => s + x.valor_centavos, 0);
      limpar($("#por-forma")).append(...r.por_forma.map((x) => linhaTotal(FORMAS[x.forma], x.valor_centavos, totalFormas)),
        el("tr", { class: "linha-total" }, el("td", {}, "Total"), el("td", { class: "text-end" }, moeda(totalFormas)), el("td", {})));
      limpar($("#controle")).append(
        ...[["Contas canceladas", r.contas_canceladas], ["Itens estornados (qtd. / valor)", `${r.estornos_quantidade} / ${moeda(r.estornos_valor_centavos)}`],
          ["Contas com taxa de serviço dispensada", r.taxas_dispensadas], ["Pagamentos excluídos", r.pagamentos_excluidos]]
          .map(([a, b]) => el("tr", {}, el("td", {}, a), el("td", { class: "text-end" }, String(b)))));
      const confere = totalFormas === t ? "conferem" : "NÃO conferem — verifique";
      $("#conferencia").textContent = `Conferência: Σ por tipo + taxa = ${moeda(t)}; Σ por forma de pagamento = ${moeda(totalFormas)} (${confere}).`;
    } catch (e) {
      erro(e);
    }
  });
}

async function exportar(botao, formato) {
  await comCarregando(botao, async () => {
    try {
      const r = await api(`/relatorios/contas.${formato}`, { query: periodo(), bruto: true });
      await baixar(r, `relatorio.${formato}`);
    } catch (e) {
      erro(e);
    }
  });
}

$("#form-periodo").addEventListener("submit", gerar);
$("#csv").addEventListener("click", (ev) => exportar(ev.currentTarget, "csv"));
$("#pdf").addEventListener("click", (ev) => exportar(ev.currentTarget, "pdf"));
gerar();
