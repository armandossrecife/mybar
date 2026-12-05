"""UC06, UC07 e categorias de ingresso (UC09)."""

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import QUALQUER, exigir_perfil
from app.domain.enums import Perfil
from app.schemas.cadastros import (
    CategoriaAlteracao,
    CategoriaEntrada,
    CategoriaSaida,
    ItemAlteracao,
    ItemEntrada,
    ItemSaida,
    TipoAlteracao,
    TipoEntrada,
    TipoSaida,
)
from app.schemas.comum import Mensagem, Paginado
from app.services.cadastros import CadastroService

router = APIRouter(tags=["Cadastros"])
admin = exigir_perfil(Perfil.ADMIN)
leitura = exigir_perfil(*QUALQUER)


# ------------------------------------------------------------- tipos
@router.get("/tipos", response_model=list[TipoSaida], summary="Lista tipos de item")
def listar_tipos(descricao: str | None = None, ativo: bool | None = None, _=Depends(leitura), db: Session = Depends(get_db)):
    return CadastroService(db).listar_tipos(descricao, ativo)


@router.post("/tipos", response_model=TipoSaida, status_code=201, summary="Inclui tipo (RF-18)")
def criar_tipo(entrada: TipoEntrada, u=Depends(admin), db: Session = Depends(get_db)):
    return CadastroService(db).criar_tipo(entrada.model_dump(), u)


@router.patch("/tipos/{tipo_id}", response_model=TipoSaida, summary="Altera tipo")
def alterar_tipo(tipo_id: int, entrada: TipoAlteracao, u=Depends(admin), db: Session = Depends(get_db)):
    return CadastroService(db).alterar_tipo(tipo_id, entrada.model_dump(exclude_unset=True), u)


@router.delete("/tipos/{tipo_id}", response_model=Mensagem, summary="Exclui ou inativa tipo (RN12)")
def excluir_tipo(tipo_id: int, u=Depends(admin), db: Session = Depends(get_db)):
    return Mensagem(resultado=CadastroService(db).excluir_tipo(tipo_id, u))


# ------------------------------------------------------------- itens
@router.get("/itens", response_model=Paginado[ItemSaida], summary="Pesquisa itens do cardápio")
def listar_itens(
    codigo: int | None = None,
    descricao: str | None = None,
    tipo_id: int | None = None,
    ativo: bool | None = None,
    pagina: int = Query(1, ge=1),
    tamanho: int = Query(100, ge=1, le=500),
    _=Depends(leitura),
    db: Session = Depends(get_db),
):
    itens, total = CadastroService(db).pesquisar_itens(codigo, descricao, tipo_id, ativo, pagina, tamanho)
    return Paginado(itens=[ItemSaida.de(i) for i in itens], total=total, pagina=pagina, tamanho=tamanho)


@router.post("/itens", response_model=ItemSaida, status_code=201, summary="Inclui item (RF-17)")
def criar_item(entrada: ItemEntrada, u=Depends(admin), db: Session = Depends(get_db)):
    return ItemSaida.de(CadastroService(db).criar_item(entrada.model_dump(), u))


@router.patch("/itens/{item_id}", response_model=ItemSaida, summary="Altera item")
def alterar_item(item_id: int, entrada: ItemAlteracao, u=Depends(admin), db: Session = Depends(get_db)):
    return ItemSaida.de(CadastroService(db).alterar_item(item_id, entrada.model_dump(exclude_unset=True), u))


@router.delete("/itens/{item_id}", response_model=Mensagem, summary="Exclui ou inativa item (RN12)")
def excluir_item(item_id: int, u=Depends(admin), db: Session = Depends(get_db)):
    return Mensagem(resultado=CadastroService(db).excluir_item(item_id, u))


# ------------------------------------------------------------- categorias de ingresso
@router.get("/categorias-ingresso", response_model=list[CategoriaSaida], summary="Lista categorias de ingresso")
def listar_categorias(ativa: bool | None = None, _=Depends(leitura), db: Session = Depends(get_db)):
    return CadastroService(db).listar_categorias(ativa)


@router.post("/categorias-ingresso", response_model=CategoriaSaida, status_code=201, summary="Inclui categoria (RF-20)")
def criar_categoria(entrada: CategoriaEntrada, u=Depends(admin), db: Session = Depends(get_db)):
    return CadastroService(db).criar_categoria(entrada.model_dump(), u)


@router.patch("/categorias-ingresso/{cat_id}", response_model=CategoriaSaida, summary="Altera categoria")
def alterar_categoria(cat_id: int, entrada: CategoriaAlteracao, u=Depends(admin), db: Session = Depends(get_db)):
    return CadastroService(db).alterar_categoria(cat_id, entrada.model_dump(exclude_unset=True), u)
