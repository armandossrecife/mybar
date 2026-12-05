from datetime import datetime

from sqlalchemy import ForeignKey, Index, String, Text, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.clock import agora
from app.domain.enums import FormaPagamento, StatusConta, StatusExpediente, StatusPedido
from app.models.base import Base, UTCDateTime, tipo_enum

_ABERTA = text("status = 'ABERTA'")


class Cliente(Base):
    __tablename__ = "cliente"

    id: Mapped[int] = mapped_column(primary_key=True)
    cpf: Mapped[str] = mapped_column(String(11), unique=True)
    nome: Mapped[str] = mapped_column(String(120), index=True)
    celular: Mapped[str] = mapped_column(String(11))
    criado_em: Mapped[datetime] = mapped_column(UTCDateTime, default=agora)
    anonimizado_em: Mapped[datetime | None] = mapped_column(UTCDateTime)


class Expediente(Base):
    __tablename__ = "expediente"
    __table_args__ = (
        Index(
            "uq_expediente_aberto",
            "status",
            unique=True,
            sqlite_where=text("status = 'ABERTO'"),
            postgresql_where=text("status = 'ABERTO'"),
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    status: Mapped[StatusExpediente] = mapped_column(tipo_enum(StatusExpediente, "status_expediente"))
    aberto_em: Mapped[datetime] = mapped_column(UTCDateTime, default=agora)
    aberto_por: Mapped[int] = mapped_column(ForeignKey("usuario.id"))
    encerrado_em: Mapped[datetime | None] = mapped_column(UTCDateTime)
    encerrado_por: Mapped[int | None] = mapped_column(ForeignKey("usuario.id"))


class Conta(Base):
    __tablename__ = "conta"
    __table_args__ = (
        # RN01 e RN02 garantidas também pelo banco (índices únicos parciais).
        Index("uq_conta_cliente_aberta", "cliente_id", unique=True, sqlite_where=_ABERTA, postgresql_where=_ABERTA),
        Index("uq_conta_numero_aberta", "numero", unique=True, sqlite_where=_ABERTA, postgresql_where=_ABERTA),
        Index("ix_conta_status_fechada_em", "status", "fechada_em"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    numero: Mapped[int]
    cliente_id: Mapped[int] = mapped_column(ForeignKey("cliente.id"))
    expediente_id: Mapped[int] = mapped_column(ForeignKey("expediente.id"), index=True)
    categoria_ingresso_id: Mapped[int] = mapped_column(ForeignKey("categoria_ingresso.id"))
    status: Mapped[StatusConta] = mapped_column(tipo_enum(StatusConta, "status_conta"), default=StatusConta.ABERTA)
    aberta_em: Mapped[datetime] = mapped_column(UTCDateTime, default=agora)
    aberta_por: Mapped[int] = mapped_column(ForeignKey("usuario.id"))
    fechada_em: Mapped[datetime | None] = mapped_column(UTCDateTime)
    fechada_por: Mapped[int | None] = mapped_column(ForeignKey("usuario.id"))
    cancelada_em: Mapped[datetime | None] = mapped_column(UTCDateTime)
    cancelada_por: Mapped[int | None] = mapped_column(ForeignKey("usuario.id"))
    motivo_cancelamento: Mapped[str | None] = mapped_column(Text)
    taxa_dispensada: Mapped[bool] = mapped_column(default=False)
    taxa_dispensada_por: Mapped[int | None] = mapped_column(ForeignKey("usuario.id"))
    versao: Mapped[int] = mapped_column(default=1)

    cliente: Mapped[Cliente] = relationship(lazy="joined")
    lancamentos: Mapped[list["Lancamento"]] = relationship(back_populates="conta", order_by="Lancamento.id")
    pagamentos: Mapped[list["Pagamento"]] = relationship(back_populates="conta", order_by="Pagamento.id")

    __mapper_args__ = {"version_id_col": versao}  # controle otimista de concorrência


class Lancamento(Base):
    __tablename__ = "lancamento"
    __table_args__ = (Index("ix_lancamento_fila", "status", "preparo_cozinha", "solicitado_em"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    conta_id: Mapped[int] = mapped_column(ForeignKey("conta.id"), index=True)
    item_id: Mapped[int | None] = mapped_column(ForeignKey("item_cardapio.id"))  # nulo no ingresso
    tipo_id: Mapped[int] = mapped_column(ForeignKey("tipo_item.id"))
    descricao: Mapped[str] = mapped_column(String(120))
    quantidade: Mapped[int]
    preco_unit_centavos: Mapped[int]  # congelado (RN05)
    percentual_servico_bp: Mapped[int]  # congelado (RN05)
    preparo_cozinha: Mapped[bool]
    observacao: Mapped[str | None] = mapped_column(String(140))
    status: Mapped[StatusPedido] = mapped_column(tipo_enum(StatusPedido, "status_pedido"))
    solicitado_em: Mapped[datetime] = mapped_column(UTCDateTime, default=agora)
    iniciado_em: Mapped[datetime | None] = mapped_column(UTCDateTime)
    pronto_em: Mapped[datetime | None] = mapped_column(UTCDateTime)
    entregue_em: Mapped[datetime | None] = mapped_column(UTCDateTime)
    atualizado_em: Mapped[datetime] = mapped_column(UTCDateTime, default=agora, onupdate=agora, index=True)
    lancado_por: Mapped[int] = mapped_column(ForeignKey("usuario.id"))
    entregue_por: Mapped[int | None] = mapped_column(ForeignKey("usuario.id"))
    entregue_a: Mapped[int | None] = mapped_column(ForeignKey("usuario.id"))
    estornado_em: Mapped[datetime | None] = mapped_column(UTCDateTime)
    estornado_por: Mapped[int | None] = mapped_column(ForeignKey("usuario.id"))
    motivo_estorno: Mapped[str | None] = mapped_column(Text)

    conta: Mapped[Conta] = relationship(back_populates="lancamentos")

    @property
    def ativo(self) -> bool:
        return self.status != StatusPedido.ESTORNADO

    @property
    def total_centavos(self) -> int:
        return self.quantidade * self.preco_unit_centavos


class Pagamento(Base):
    __tablename__ = "pagamento"

    id: Mapped[int] = mapped_column(primary_key=True)
    conta_id: Mapped[int] = mapped_column(ForeignKey("conta.id"), index=True)
    forma: Mapped[FormaPagamento] = mapped_column(tipo_enum(FormaPagamento, "forma_pagamento"))
    valor_centavos: Mapped[int]
    recebido_centavos: Mapped[int | None]
    registrado_em: Mapped[datetime] = mapped_column(UTCDateTime, default=agora, index=True)
    registrado_por: Mapped[int] = mapped_column(ForeignKey("usuario.id"))
    ativo: Mapped[bool] = mapped_column(default=True)
    excluido_em: Mapped[datetime | None] = mapped_column(UTCDateTime)
    excluido_por: Mapped[int | None] = mapped_column(ForeignKey("usuario.id"))
    motivo_exclusao: Mapped[str | None] = mapped_column(Text)

    conta: Mapped[Conta] = relationship(back_populates="pagamentos")
