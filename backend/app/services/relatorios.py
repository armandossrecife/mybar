"""UC10 — Relatório de contas por período (RF-25)."""

import csv
import io
from dataclasses import dataclass, field
from datetime import date

from sqlalchemy.orm import Session

from app.core.clock import agora, fuso, periodo_utc
from app.domain.enums import FormaPagamento
from app.domain.exceptions import ErroValidacao
from app.repositories.cadastros import TipoRepositorio
from app.repositories.contas import ContaRepositorio, LancamentoRepositorio, PagamentoRepositorio
from app.services import extrato as ext


@dataclass
class Relatorio:
    inicio: date
    fim: date
    contas_fechadas: int
    faturamento_centavos: int
    ticket_medio_centavos: int
    taxa_servico_centavos: int
    por_tipo: list[dict] = field(default_factory=list)
    por_forma: list[dict] = field(default_factory=list)
    contas_canceladas: int = 0
    estornos_quantidade: int = 0
    estornos_valor_centavos: int = 0
    taxas_dispensadas: int = 0
    pagamentos_excluidos: int = 0


class RelatorioService:
    def __init__(self, db: Session):
        self.db = db
        self.contas = ContaRepositorio(db)

    def gerar(self, inicio: date, fim: date) -> Relatorio:
        if fim < inicio or (fim - inicio).days > 366:
            raise ErroValidacao("PERIODO_INVALIDO", "Informe um período válido de até 366 dias.")
        ini_utc, fim_utc = periodo_utc(inicio, fim)
        contas = self.contas.fechadas_no_periodo(ini_utc, fim_utc)
        tipos = {t.id: t.descricao for t in TipoRepositorio(self.db).listar()}
        por_tipo: dict[int, int] = {}
        por_forma = {f: 0 for f in FormaPagamento}
        taxa = dispensadas = 0
        for c in contas:
            e = ext.calcular(c)
            taxa += e.taxa_servico_centavos
            dispensadas += int(c.taxa_dispensada)
            for tipo_id, v in e.por_tipo.items():
                por_tipo[tipo_id] = por_tipo.get(tipo_id, 0) + v
            for p in ext.pagamentos_ativos(c):
                por_forma[p.forma] += p.valor_centavos
        faturamento = sum(por_tipo.values()) + taxa
        n_est, v_est = LancamentoRepositorio(self.db).estornos_no_periodo(ini_utc, fim_utc)
        linhas_tipo = sorted(
            ({"tipo": tipos.get(k, str(k)), "valor_centavos": v} for k, v in por_tipo.items()), key=lambda x: -x["valor_centavos"]
        )
        return Relatorio(
            inicio=inicio,
            fim=fim,
            contas_fechadas=len(contas),
            faturamento_centavos=faturamento,
            ticket_medio_centavos=round(faturamento / len(contas)) if contas else 0,
            taxa_servico_centavos=taxa,
            por_tipo=linhas_tipo,
            por_forma=[{"forma": f.value, "valor_centavos": v} for f, v in por_forma.items()],
            contas_canceladas=self.contas.contar_canceladas(ini_utc, fim_utc),
            estornos_quantidade=n_est,
            estornos_valor_centavos=v_est,
            taxas_dispensadas=dispensadas,
            pagamentos_excluidos=PagamentoRepositorio(self.db).excluidos_no_periodo(ini_utc, fim_utc),
        )

    # ------------------------------------------------------------- exportações
    @staticmethod
    def _reais(c: int) -> str:
        return f"{c / 100:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")

    def csv(self, r: Relatorio) -> bytes:
        buf = io.StringIO()
        w = csv.writer(buf, delimiter=";")
        w.writerow(["MyBar - Relatório de contas", f"{r.inicio:%d/%m/%Y} a {r.fim:%d/%m/%Y}"])
        w.writerow([])
        w.writerow(["Indicador", "Valor"])
        for nome, v in (
            ("Contas fechadas", r.contas_fechadas),
            ("Faturamento total (R$)", self._reais(r.faturamento_centavos)),
            ("Ticket médio (R$)", self._reais(r.ticket_medio_centavos)),
            ("Taxa de serviço (R$)", self._reais(r.taxa_servico_centavos)),
            ("Contas canceladas", r.contas_canceladas),
            ("Itens estornados", r.estornos_quantidade),
            ("Valor estornado (R$)", self._reais(r.estornos_valor_centavos)),
            ("Taxas dispensadas", r.taxas_dispensadas),
            ("Pagamentos excluídos", r.pagamentos_excluidos),
        ):
            w.writerow([nome, v])
        w.writerow([])
        w.writerow(["Tipo de item", "Valor (R$)"])
        for linha in r.por_tipo:
            w.writerow([linha["tipo"], self._reais(linha["valor_centavos"])])
        w.writerow(["Taxa de serviço", self._reais(r.taxa_servico_centavos)])
        w.writerow([])
        w.writerow(["Forma de pagamento", "Valor (R$)"])
        for linha in r.por_forma:
            w.writerow([linha["forma"], self._reais(linha["valor_centavos"])])
        return ("﻿" + buf.getvalue()).encode("utf-8")  # BOM: abre corretamente no Excel/LibreOffice

    def pdf(self, r: Relatorio, emitido_por: str) -> bytes:
        from reportlab.lib import colors
        from reportlab.lib.pagesizes import A4
        from reportlab.lib.styles import getSampleStyleSheet
        from reportlab.lib.units import cm
        from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

        buf = io.BytesIO()
        doc = SimpleDocTemplate(
            buf, pagesize=A4, leftMargin=2 * cm, rightMargin=2 * cm, topMargin=1.8 * cm, title="MyBar - Relatório de contas"
        )
        est = getSampleStyleSheet()
        acento = colors.HexColor("#8a3b12")
        estilo = TableStyle(
            [
                ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#d8dee4")),
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#f6f8fa")),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("ALIGN", (1, 0), (-1, -1), "RIGHT"),
                ("FONTSIZE", (0, 0), (-1, -1), 10),
            ]
        )
        emissao = agora().astimezone(fuso())
        h = [
            Paragraph("<b>MyBar · Relatório de contas</b>", est["Title"]),
            Paragraph(
                f"Período: {r.inicio:%d/%m/%Y} a {r.fim:%d/%m/%Y} · emitido em {emissao:%d/%m/%Y %H:%M} por {emitido_por}", est["Normal"]
            ),
            Spacer(1, 12),
        ]
        kpis = [
            ["Contas fechadas", "Faturamento total", "Ticket médio", "Taxa de serviço"],
            [
                str(r.contas_fechadas),
                f"R$ {self._reais(r.faturamento_centavos)}",
                f"R$ {self._reais(r.ticket_medio_centavos)}",
                f"R$ {self._reais(r.taxa_servico_centavos)}",
            ],
        ]
        t = Table(kpis, colWidths=[4.2 * cm] * 4)
        t.setStyle(
            TableStyle(
                [
                    ("TEXTCOLOR", (0, 1), (-1, 1), acento),
                    ("FONTNAME", (0, 1), (-1, 1), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 1), (-1, 1), 12),
                    ("FONTSIZE", (0, 0), (-1, 0), 8),
                    ("BOX", (0, 0), (-1, -1), 0.4, colors.HexColor("#d8dee4")),
                ]
            )
        )
        tipo = (
            [["Faturamento por tipo de item", "Valor (R$)"]]
            + [[x["tipo"], self._reais(x["valor_centavos"])] for x in r.por_tipo]
            + [["Taxa de serviço", self._reais(r.taxa_servico_centavos)], ["Total", self._reais(r.faturamento_centavos)]]
        )
        forma = (
            [["Por forma de pagamento", "Valor (R$)"]]
            + [[x["forma"], self._reais(x["valor_centavos"])] for x in r.por_forma]
            + [["Total", self._reais(sum(x["valor_centavos"] for x in r.por_forma))]]
        )
        ctrl = [
            ["Indicadores de controle", ""],
            ["Contas canceladas", str(r.contas_canceladas)],
            ["Itens estornados (qtd. / valor)", f"{r.estornos_quantidade} / R$ {self._reais(r.estornos_valor_centavos)}"],
            ["Contas com taxa dispensada", str(r.taxas_dispensadas)],
            ["Pagamentos excluídos", str(r.pagamentos_excluidos)],
        ]
        corpo = []
        for dados in (tipo, forma, ctrl):
            tb = Table(dados, colWidths=[10 * cm, 6.8 * cm])
            tb.setStyle(estilo)
            corpo += [tb, Spacer(1, 12)]
        doc.build(h + [t, Spacer(1, 16)] + corpo)
        return buf.getvalue()
