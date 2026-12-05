"""UC04 e UC05: filas da cozinha e do balcão."""

from datetime import datetime

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.clock import agora
from app.core.database import get_db
from app.core.deps import exigir_operacao, exigir_perfil
from app.domain.enums import Perfil
from app.schemas.contas import LancamentoSaida
from app.schemas.outros import EntregaEntrada, FilaBalcao, FilaCozinha, ItemFila
from app.services.producao import ProducaoService

router = APIRouter(tags=["Produção"])


@router.get("/producao/cozinha", response_model=FilaCozinha, summary="Fila da cozinha; desde= traz só mudanças (RF-15)")
def fila_cozinha(desde: datetime | None = None, _=Depends(exigir_perfil(Perfil.COZINHA, Perfil.ADMIN)), db: Session = Depends(get_db)):
    carimbo = agora()
    return FilaCozinha(itens=[ItemFila.de(x) for x in ProducaoService(db).fila_cozinha(desde)], carimbo=carimbo)


@router.get("/producao/balcao", response_model=FilaBalcao, summary="Listas do balcão (RF-16)")
def fila_balcao(desde: datetime | None = None, _=Depends(exigir_perfil(Perfil.BALCAO, Perfil.ADMIN)), db: Session = Depends(get_db)):
    carimbo = agora()
    bar, prontos = ProducaoService(db).fila_balcao(desde)
    return FilaBalcao(preparar_no_bar=[ItemFila.de(x) for x in bar], prontos_cozinha=[ItemFila.de(x) for x in prontos], carimbo=carimbo)


@router.post("/lancamentos/{lancamento_id}/iniciar", response_model=LancamentoSaida, summary="Solicitado → Em preparo")
def iniciar(lancamento_id: int, usuario=Depends(exigir_perfil(Perfil.COZINHA, Perfil.BALCAO, Perfil.ADMIN)), db: Session = Depends(get_db)):
    return ProducaoService(db).iniciar(lancamento_id, usuario)


@router.post("/lancamentos/{lancamento_id}/pronto", response_model=LancamentoSaida, summary="Em preparo → Pronto")
def pronto(lancamento_id: int, usuario=Depends(exigir_perfil(Perfil.COZINHA, Perfil.ADMIN)), db: Session = Depends(get_db)):
    return ProducaoService(db).pronto(lancamento_id, usuario)


@router.post("/producao/entregas", response_model=list[LancamentoSaida], summary="Entrega itens ao garçom (RF-16)")
def entregar(
    entrada: EntregaEntrada,
    _=Depends(exigir_perfil(Perfil.BALCAO, Perfil.ADMIN)),
    operador=Depends(exigir_operacao("entregar")),
    db: Session = Depends(get_db),
):
    return ProducaoService(db).entregar(entrada.lancamentos, entrada.garcom_codigo, operador)
