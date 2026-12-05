from sqlalchemy import exists, func, select

from app.models import CategoriaIngresso, ItemCardapio, Lancamento, TipoItem
from app.repositories.base import Repositorio


class TipoRepositorio(Repositorio[TipoItem]):
    modelo, nome = TipoItem, "Tipo de item"

    def por_codigo(self, codigo: int) -> TipoItem | None:
        return self.db.scalar(select(TipoItem).where(TipoItem.codigo == codigo))

    def do_sistema(self) -> TipoItem | None:
        return self.db.scalar(select(TipoItem).where(TipoItem.sistema.is_(True)))

    def listar(self, descricao: str | None = None, ativo: bool | None = None) -> list[TipoItem]:
        q = select(TipoItem).order_by(TipoItem.descricao)
        if descricao:
            q = q.where(func.lower(TipoItem.descricao).contains(descricao.lower()))
        if ativo is not None:
            q = q.where(TipoItem.ativo.is_(ativo))
        return list(self.db.scalars(q))

    def tem_itens(self, tipo_id: int) -> bool:
        return bool(self.db.scalar(select(exists().where(ItemCardapio.tipo_id == tipo_id))))


class ItemRepositorio(Repositorio[ItemCardapio]):
    modelo, nome = ItemCardapio, "Item"

    def por_codigo(self, codigo: int) -> ItemCardapio | None:
        return self.db.scalar(select(ItemCardapio).where(ItemCardapio.codigo == codigo))

    def pesquisar(self, codigo: int | None, descricao: str | None, tipo_id: int | None, ativo: bool | None):
        q = select(ItemCardapio).order_by(ItemCardapio.descricao)
        if codigo:
            q = q.where(ItemCardapio.codigo == codigo)
        if descricao:
            q = q.where(func.lower(ItemCardapio.descricao).contains(descricao.lower()))
        if tipo_id:
            q = q.where(ItemCardapio.tipo_id == tipo_id)
        if ativo is not None:
            q = q.where(ItemCardapio.ativo.is_(ativo))
        return q

    def ja_lancado(self, item_id: int) -> bool:
        return bool(self.db.scalar(select(exists().where(Lancamento.item_id == item_id))))


class CategoriaRepositorio(Repositorio[CategoriaIngresso]):
    modelo, nome = CategoriaIngresso, "Categoria de ingresso"

    def listar(self, ativa: bool | None = None) -> list[CategoriaIngresso]:
        q = select(CategoriaIngresso).order_by(CategoriaIngresso.valor_centavos.desc())
        if ativa is not None:
            q = q.where(CategoriaIngresso.ativa.is_(ativa))
        return list(self.db.scalars(q))

    def padrao(self) -> CategoriaIngresso | None:
        return self.db.scalar(select(CategoriaIngresso).where(CategoriaIngresso.padrao.is_(True), CategoriaIngresso.ativa.is_(True)))
