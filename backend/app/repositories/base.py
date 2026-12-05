from typing import Generic, TypeVar

from sqlalchemy import Select, func, select
from sqlalchemy.orm import Session

from app.domain.exceptions import ErroNaoEncontrado

M = TypeVar("M")


class Repositorio(Generic[M]):
    """Operações comuns. Repositórios não fazem commit: isso é papel do serviço."""

    modelo: type[M]
    nome: str = "Registro"

    def __init__(self, db: Session):
        self.db = db

    def obter(self, id_: int) -> M | None:
        return self.db.get(self.modelo, id_)

    def obter_ou_404(self, id_: int) -> M:
        obj = self.obter(id_)
        if obj is None:
            raise ErroNaoEncontrado("NAO_ENCONTRADO", f"{self.nome} {id_} não encontrado(a).")
        return obj

    def adicionar(self, obj: M) -> M:
        self.db.add(obj)
        self.db.flush()
        return obj

    def paginar(self, consulta: Select, pagina: int, tamanho: int) -> tuple[list[M], int]:
        total = self.db.scalar(select(func.count()).select_from(consulta.order_by(None).subquery())) or 0
        itens = self.db.scalars(consulta.limit(tamanho).offset((pagina - 1) * tamanho)).unique().all()
        return list(itens), total
