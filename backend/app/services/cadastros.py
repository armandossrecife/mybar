"""UC06, UC07 e UC09 (ingressos) — Itens do cardápio, tipos de item e categorias de ingresso."""

from sqlalchemy.orm import Session

from app.domain.exceptions import ErroDominio, ErroValidacao
from app.models import CategoriaIngresso, ItemCardapio, TipoItem, Usuario
from app.repositories.cadastros import CategoriaRepositorio, ItemRepositorio, TipoRepositorio
from app.services.auditoria import AuditoriaService


def _snapshot(obj, campos) -> dict:
    return {c: getattr(obj, c) for c in campos}


class CadastroService:
    CAMPOS_TIPO = ("codigo", "descricao", "percentual_servico_bp", "preparo_cozinha", "ativo")
    CAMPOS_ITEM = ("codigo", "descricao", "tipo_id", "preco_centavos", "ativo")
    CAMPOS_CAT = ("nome", "valor_centavos", "padrao", "ativa")

    def __init__(self, db: Session):
        self.db = db
        self.tipos = TipoRepositorio(db)
        self.itens = ItemRepositorio(db)
        self.categorias = CategoriaRepositorio(db)
        self.auditoria = AuditoriaService(db)

    # ------------------------------------------------------------- consultas
    def listar_tipos(self, descricao: str | None, ativo: bool | None) -> list[TipoItem]:
        return self.tipos.listar(descricao, ativo)

    def pesquisar_itens(self, codigo, descricao, tipo_id, ativo, pagina: int, tamanho: int):
        return self.itens.paginar(self.itens.pesquisar(codigo, descricao, tipo_id, ativo), pagina, tamanho)

    def listar_categorias(self, ativa: bool | None) -> list[CategoriaIngresso]:
        return self.categorias.listar(ativa)

    # ------------------------------------------------------------- tipos (RF-18)
    def criar_tipo(self, dados: dict, admin: Usuario) -> TipoItem:
        if self.tipos.por_codigo(dados["codigo"]):
            raise ErroDominio("CODIGO_EM_USO", "Já existe um tipo com este código.")
        tipo = self.tipos.adicionar(TipoItem(**dados))
        self.auditoria.registrar("criar_tipo", "tipo_item", tipo.id, admin.id, depois=_snapshot(tipo, self.CAMPOS_TIPO))
        self.db.commit()
        return tipo

    def alterar_tipo(self, tipo_id: int, dados: dict, admin: Usuario) -> TipoItem:
        tipo = self.tipos.obter_ou_404(tipo_id)
        if tipo.sistema and dados.get("ativo") is False:
            raise ErroDominio("TIPO_DO_SISTEMA", "O tipo Ingresso não pode ser inativado.")
        antes = _snapshot(tipo, self.CAMPOS_TIPO)
        for k, v in dados.items():
            setattr(tipo, k, v)
        self.auditoria.registrar("alterar_tipo", "tipo_item", tipo.id, admin.id, antes=antes, depois=_snapshot(tipo, self.CAMPOS_TIPO))
        self.db.commit()
        return tipo

    def excluir_tipo(self, tipo_id: int, admin: Usuario) -> str:
        tipo = self.tipos.obter_ou_404(tipo_id)
        if tipo.sistema:
            raise ErroDominio("TIPO_DO_SISTEMA", "O tipo Ingresso não pode ser excluído.")
        return self._excluir_ou_inativar(tipo, self.tipos.tem_itens(tipo.id), "ativo", "tipo_item", admin)

    # ------------------------------------------------------------- itens (RF-17)
    def criar_item(self, dados: dict, admin: Usuario) -> ItemCardapio:
        if self.itens.por_codigo(dados["codigo"]):
            raise ErroDominio("CODIGO_EM_USO", "Já existe um item com este código.")
        self._tipo_valido(dados["tipo_id"])
        item = self.itens.adicionar(ItemCardapio(**dados))
        self.auditoria.registrar("criar_item", "item_cardapio", item.id, admin.id, depois=_snapshot(item, self.CAMPOS_ITEM))
        self.db.commit()
        self.db.refresh(item)
        return item

    def alterar_item(self, item_id: int, dados: dict, admin: Usuario) -> ItemCardapio:
        item = self.itens.obter_ou_404(item_id)
        if "tipo_id" in dados and dados["tipo_id"] != item.tipo_id:
            self._tipo_valido(dados["tipo_id"])
        antes = _snapshot(item, self.CAMPOS_ITEM)
        for k, v in dados.items():
            setattr(item, k, v)
        self.auditoria.registrar("alterar_item", "item_cardapio", item.id, admin.id, antes=antes, depois=_snapshot(item, self.CAMPOS_ITEM))
        self.db.commit()
        self.db.refresh(item)
        return item

    def excluir_item(self, item_id: int, admin: Usuario) -> str:
        item = self.itens.obter_ou_404(item_id)
        return self._excluir_ou_inativar(item, self.itens.ja_lancado(item.id), "ativo", "item_cardapio", admin)

    def _tipo_valido(self, tipo_id: int) -> None:
        tipo = self.tipos.obter(tipo_id)
        if tipo is None or not tipo.ativo:
            raise ErroValidacao("TIPO_INVALIDO", "Tipo de item inexistente ou inativo.")
        if tipo.sistema:
            raise ErroValidacao("TIPO_DO_SISTEMA", "Use as categorias de ingresso para configurar ingressos.")

    # ------------------------------------------------------------- categorias de ingresso (RF-20)
    def criar_categoria(self, dados: dict, admin: Usuario) -> CategoriaIngresso:
        cat = self.categorias.adicionar(CategoriaIngresso(**dados))
        self._ajustar_padrao(cat)
        self.auditoria.registrar("criar_categoria", "categoria_ingresso", cat.id, admin.id, depois=_snapshot(cat, self.CAMPOS_CAT))
        self.db.commit()
        return cat

    def alterar_categoria(self, cat_id: int, dados: dict, admin: Usuario) -> CategoriaIngresso:
        cat = self.categorias.obter_ou_404(cat_id)
        antes = _snapshot(cat, self.CAMPOS_CAT)
        for k, v in dados.items():
            setattr(cat, k, v)
        self._ajustar_padrao(cat)
        self.auditoria.registrar(
            "alterar_categoria", "categoria_ingresso", cat.id, admin.id, antes=antes, depois=_snapshot(cat, self.CAMPOS_CAT)
        )
        self.db.commit()
        return cat

    def _ajustar_padrao(self, cat: CategoriaIngresso) -> None:
        """Exatamente uma categoria padrão ativa (RF-20)."""
        if cat.padrao and not cat.ativa:
            raise ErroValidacao("PADRAO_INATIVA", "A categoria padrão precisa estar ativa.")
        if cat.padrao:
            for outra in self.categorias.listar():
                if outra.id != cat.id and outra.padrao:
                    outra.padrao = False
        self.db.flush()
        if self.categorias.padrao() is None:
            raise ErroValidacao("SEM_CATEGORIA_PADRAO", "Defina outra categoria como padrão antes de retirar esta.")

    # ------------------------------------------------------------- RN12
    def _excluir_ou_inativar(self, obj, tem_vinculo: bool, campo_ativo: str, entidade: str, admin: Usuario) -> str:
        if tem_vinculo:
            setattr(obj, campo_ativo, False)
            self.auditoria.registrar("inativar", entidade, obj.id, admin.id)
            self.db.commit()
            return "inativado"
        self.auditoria.registrar("excluir", entidade, obj.id, admin.id)
        self.db.delete(obj)
        self.db.commit()
        return "excluido"
