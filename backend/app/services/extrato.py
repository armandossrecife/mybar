"""Cálculo do extrato de uma conta (RF-05): itens, taxa de serviço, pagamentos e saldo."""

from dataclasses import dataclass, field

from app.domain import regras
from app.models import Conta, Lancamento, Pagamento


@dataclass
class Extrato:
    subtotal_centavos: int
    taxa_servico_centavos: int
    total_centavos: int
    pago_centavos: int
    saldo_centavos: int
    taxa_dispensada: bool
    por_tipo: dict[int, int] = field(default_factory=dict)  # tipo_id -> valor
    pendentes: list[Lancamento] = field(default_factory=list)


def calcular(conta: Conta) -> Extrato:
    ativos = [lancamento for lancamento in conta.lancamentos if lancamento.ativo]
    subtotal = regras.subtotal_centavos(ativos)
    taxa = 0 if conta.taxa_dispensada else regras.calcular_taxa_centavos(ativos)
    pago = sum(p.valor_centavos for p in pagamentos_ativos(conta))
    por_tipo: dict[int, int] = {}
    for item in ativos:
        por_tipo[item.tipo_id] = por_tipo.get(item.tipo_id, 0) + item.total_centavos
    pendentes = [item for item in ativos if item.status.value in ("SOLICITADO", "EM_PREPARO", "PRONTO")]
    return Extrato(subtotal, taxa, subtotal + taxa, pago, subtotal + taxa - pago, conta.taxa_dispensada, por_tipo, pendentes)


def pagamentos_ativos(conta: Conta) -> list[Pagamento]:
    return [p for p in conta.pagamentos if p.ativo]
