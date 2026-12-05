"""Contratos de usuários, expediente, produção, relatórios e auditoria."""

from datetime import date, datetime

from pydantic import BaseModel, Field

from app.domain.enums import Perfil, StatusExpediente, StatusPedido
from app.models import Lancamento
from app.schemas.comum import Saida

EMAIL = r"^[^@\s]+@[^@\s]+\.[^@\s]+$"


# ------------------------------------------------------------- usuários
class UsuarioEntrada(BaseModel):
    codigo: int = Field(ge=1, le=9999)
    nome: str = Field(min_length=2, max_length=120)
    email: str = Field(pattern=EMAIL, max_length=254)
    perfil: Perfil
    senha: str = Field(min_length=8, max_length=128)
    pin: str = Field(min_length=4, max_length=6)


class UsuarioAlteracao(BaseModel):
    nome: str | None = Field(default=None, min_length=2, max_length=120)
    email: str | None = Field(default=None, pattern=EMAIL, max_length=254)
    perfil: Perfil | None = None
    ativo: bool | None = None
    nova_senha: str | None = Field(default=None, min_length=8, max_length=128)
    novo_pin: str | None = Field(default=None, min_length=4, max_length=6)


class UsuarioSaida(Saida):
    id: int
    codigo: int
    nome: str
    email: str
    perfil: Perfil
    ativo: bool
    criado_em: datetime


# ------------------------------------------------------------- expediente
class ExpedienteSaida(Saida):
    id: int
    status: StatusExpediente
    aberto_em: datetime
    encerrado_em: datetime | None


class SituacaoExpediente(BaseModel):
    modo: str  # ATENDIMENTO | GESTAO
    atual: ExpedienteSaida | None
    ultimo: ExpedienteSaida | None


# ------------------------------------------------------------- produção
class ItemFila(BaseModel):
    id: int
    conta_id: int
    numero_comanda: int
    cliente_nome: str
    descricao: str
    quantidade: int
    observacao: str | None
    status: StatusPedido
    preparo_cozinha: bool
    solicitado_em: datetime
    iniciado_em: datetime | None
    pronto_em: datetime | None

    @classmethod
    def de(cls, x: Lancamento) -> "ItemFila":
        return cls(
            id=x.id,
            conta_id=x.conta_id,
            numero_comanda=x.conta.numero,
            cliente_nome=x.conta.cliente.nome,
            descricao=x.descricao,
            quantidade=x.quantidade,
            observacao=x.observacao,
            status=x.status,
            preparo_cozinha=x.preparo_cozinha,
            solicitado_em=x.solicitado_em,
            iniciado_em=x.iniciado_em,
            pronto_em=x.pronto_em,
        )


class FilaCozinha(BaseModel):
    itens: list[ItemFila]
    carimbo: datetime


class FilaBalcao(BaseModel):
    preparar_no_bar: list[ItemFila]
    prontos_cozinha: list[ItemFila]
    carimbo: datetime


class EntregaEntrada(BaseModel):
    lancamentos: list[int] = Field(min_length=1, max_length=50)
    garcom_codigo: int = Field(ge=1, le=9999)


# ------------------------------------------------------------- relatório
class LinhaValor(BaseModel):
    rotulo: str
    valor_centavos: int


class RelatorioSaida(BaseModel):
    inicio: date
    fim: date
    contas_fechadas: int
    faturamento_centavos: int
    ticket_medio_centavos: int
    taxa_servico_centavos: int
    por_tipo: list[dict]
    por_forma: list[dict]
    contas_canceladas: int
    estornos_quantidade: int
    estornos_valor_centavos: int
    taxas_dispensadas: int
    pagamentos_excluidos: int


# ------------------------------------------------------------- auditoria
class AuditoriaSaida(Saida):
    id: int
    ocorrido_em: datetime
    usuario_id: int | None
    autorizador_id: int | None
    acao: str
    entidade: str
    entidade_id: str | None
    antes: dict | None
    depois: dict | None
    motivo: str | None
    ip: str | None
    request_id: str | None
