from sqlalchemy import CheckConstraint, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base


class TipoItem(Base):
    __tablename__ = "tipo_item"
    __table_args__ = (CheckConstraint("percentual_servico_bp BETWEEN 0 AND 3000", name="percentual_faixa"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    codigo: Mapped[int] = mapped_column(unique=True)
    descricao: Mapped[str] = mapped_column(String(60))
    percentual_servico_bp: Mapped[int] = mapped_column(default=0)  # 1000 = 10,00%
    preparo_cozinha: Mapped[bool] = mapped_column(default=False)
    sistema: Mapped[bool] = mapped_column(default=False)  # tipo "Ingresso": não pode ser excluído
    ativo: Mapped[bool] = mapped_column(default=True)


class ItemCardapio(Base):
    __tablename__ = "item_cardapio"
    __table_args__ = (CheckConstraint("preco_centavos >= 0", name="preco_positivo"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    codigo: Mapped[int] = mapped_column(unique=True)
    descricao: Mapped[str] = mapped_column(String(120), index=True)
    tipo_id: Mapped[int] = mapped_column(ForeignKey("tipo_item.id"), index=True)
    preco_centavos: Mapped[int]
    ativo: Mapped[bool] = mapped_column(default=True)

    tipo: Mapped[TipoItem] = relationship(lazy="joined")


class CategoriaIngresso(Base):
    __tablename__ = "categoria_ingresso"
    __table_args__ = (CheckConstraint("valor_centavos >= 0", name="valor_positivo"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    nome: Mapped[str] = mapped_column(String(60), unique=True)
    valor_centavos: Mapped[int]
    padrao: Mapped[bool] = mapped_column(default=False)
    ativa: Mapped[bool] = mapped_column(default=True)
