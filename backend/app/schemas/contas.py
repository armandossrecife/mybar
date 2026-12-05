from datetime import datetime

from pydantic import BaseModel, Field, field_validator

from app.domain import regras
from app.domain.enums import FormaPagamento, StatusConta, StatusPedido
from app.models import Conta, Lancamento, Pagamento
from app.schemas.comum import Saida
from app.services import extrato as ext


def _celular(v: str) -> str:
    d = regras.somente_digitos(v)
    if len(d) != 11 or d[2] != "9":
        raise ValueError("celular deve ter DDD + 9 dígitos, ex.: (86) 99999-9999")
    return d


class ClienteSaida(Saida):
    id: int
    nome: str
    celular: str
    cpf_mascarado: str


class AbrirContaEntrada(BaseModel):
    cpf: str = Field(min_length=11, max_length=14)
    nome: str = Field(min_length=2, max_length=120)
    celular: str
    numero: int = Field(ge=1, le=9999)
    categoria_ingresso_id: int | None = None

    @field_validator("celular")
    @classmethod
    def _v_cel(cls, v: str) -> str:
        return _celular(v)


class AlterarContaEntrada(BaseModel):
    versao: int | None = None
    nome: str | None = Field(default=None, min_length=2, max_length=120)
    celular: str | None = None
    numero: int | None = Field(default=None, ge=1, le=9999)

    @field_validator("celular")
    @classmethod
    def _v_cel(cls, v):
        return None if v is None else _celular(v)


class CancelarEntrada(BaseModel):
    motivo: str = Field(min_length=10, max_length=500)


class LancamentoSaida(Saida):
    id: int
    item_id: int | None
    tipo_id: int
    descricao: str
    quantidade: int
    preco_unit_centavos: int
    total_centavos: int
    percentual_servico_bp: int
    preparo_cozinha: bool
    observacao: str | None
    status: StatusPedido
    solicitado_em: datetime
    iniciado_em: datetime | None
    pronto_em: datetime | None
    entregue_em: datetime | None
    motivo_estorno: str | None


class PagamentoSaida(Saida):
    id: int
    forma: FormaPagamento
    valor_centavos: int
    recebido_centavos: int | None
    registrado_em: datetime
    ativo: bool
    motivo_exclusao: str | None


class ContaResumo(BaseModel):
    id: int
    numero: int
    status: StatusConta
    cliente_nome: str
    cpf_mascarado: str
    celular: str
    aberta_em: datetime
    fechada_em: datetime | None
    total_centavos: int
    saldo_centavos: int
    versao: int

    @classmethod
    def de(cls, c: Conta) -> "ContaResumo":
        e = ext.calcular(c)
        return cls(
            id=c.id,
            numero=c.numero,
            status=c.status,
            cliente_nome=c.cliente.nome,
            cpf_mascarado=regras.mascarar_cpf(c.cliente.cpf),
            celular=c.cliente.celular,
            aberta_em=c.aberta_em,
            fechada_em=c.fechada_em,
            total_centavos=e.total_centavos,
            saldo_centavos=e.saldo_centavos,
            versao=c.versao,
        )


class ContaDetalhe(ContaResumo):
    categoria_ingresso_id: int
    taxa_dispensada: bool
    motivo_cancelamento: str | None
    subtotal_centavos: int
    taxa_servico_centavos: int
    pago_centavos: int
    por_tipo: dict[int, int]
    lancamentos: list[LancamentoSaida]
    pagamentos: list[PagamentoSaida]

    @classmethod
    def de(cls, c: Conta) -> "ContaDetalhe":
        e = ext.calcular(c)
        base = ContaResumo.de(c).model_dump()
        return cls(
            **base,
            categoria_ingresso_id=c.categoria_ingresso_id,
            taxa_dispensada=c.taxa_dispensada,
            motivo_cancelamento=c.motivo_cancelamento,
            subtotal_centavos=e.subtotal_centavos,
            taxa_servico_centavos=e.taxa_servico_centavos,
            pago_centavos=e.pago_centavos,
            por_tipo=e.por_tipo,
            lancamentos=[LancamentoSaida.model_validate(item) for item in c.lancamentos],
            pagamentos=[PagamentoSaida.model_validate(p) for p in c.pagamentos],
        )


class ItemPedidoEntrada(BaseModel):
    codigo: int = Field(ge=1, le=9999)
    quantidade: int = Field(ge=1, le=99)
    observacao: str | None = Field(default=None, max_length=140)


class PedidoEntrada(BaseModel):
    itens: list[ItemPedidoEntrada] = Field(min_length=1, max_length=50)


class PagamentoEntrada(BaseModel):
    forma: FormaPagamento
    valor_centavos: int = Field(gt=0)
    recebido_centavos: int | None = Field(default=None, gt=0)


class PagamentoRegistrado(BaseModel):
    troco_centavos: int
    conta: ContaDetalhe


class FecharEntrada(BaseModel):
    confirmar_pendentes: bool = False


def lancamento_saida(lanc: Lancamento) -> LancamentoSaida:
    return LancamentoSaida.model_validate(lanc)


def pagamento_saida(p: Pagamento) -> PagamentoSaida:
    return PagamentoSaida.model_validate(p)
