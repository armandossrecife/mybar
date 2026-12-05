"""UC01, UC02 e UC03: contas, lançamentos e fechamento."""

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import GARCOM_ADMIN, Elevacao, elevacao_opcional, exigir_elevacao, exigir_operacao, exigir_perfil
from app.domain.enums import StatusConta
from app.domain.exceptions import ErroNaoEncontrado
from app.domain.regras import mascarar_cpf
from app.schemas.comum import Paginado
from app.schemas.contas import (
    AbrirContaEntrada,
    AlterarContaEntrada,
    CancelarEntrada,
    ClienteSaida,
    ContaDetalhe,
    ContaResumo,
    FecharEntrada,
    LancamentoSaida,
    PagamentoEntrada,
    PagamentoRegistrado,
    PedidoEntrada,
)
from app.services.contas import ContaService, DadosConta
from app.services.fechamento import FechamentoService
from app.services.lancamentos import ItemPedido, LancamentoService

router = APIRouter(tags=["Contas"])
garcom_admin = exigir_perfil(*GARCOM_ADMIN)


@router.get("/clientes/{cpf}", response_model=ClienteSaida, summary="Busca cliente pelo CPF")
def cliente(cpf: str, _=Depends(garcom_admin), db: Session = Depends(get_db)):
    c = ContaService(db).cliente_por_cpf(cpf)
    if c is None:
        raise ErroNaoEncontrado("CLIENTE_NAO_ENCONTRADO", "Cliente não cadastrado.")
    return ClienteSaida(id=c.id, nome=c.nome, celular=c.celular, cpf_mascarado=mascarar_cpf(c.cpf))


@router.get("/contas", response_model=Paginado[ContaResumo], summary="Pesquisa contas (RF-02)")
def pesquisar(
    numero: int | None = None,
    cpf: str | None = None,
    nome: str | None = None,
    status: StatusConta | None = None,
    pagina: int = Query(1, ge=1),
    tamanho: int = Query(50, ge=1, le=200),
    _=Depends(garcom_admin),
    db: Session = Depends(get_db),
):
    itens, total = ContaService(db).pesquisar(numero, cpf, nome, status, pagina, tamanho)
    return Paginado(itens=[ContaResumo.de(c) for c in itens], total=total, pagina=pagina, tamanho=tamanho)


@router.post("/contas", response_model=ContaDetalhe, status_code=201, summary="Abre conta e lança ingresso (RF-01)")
def abrir(
    entrada: AbrirContaEntrada,
    _=Depends(garcom_admin),
    operador=Depends(exigir_operacao("abrir_conta")),
    elev: Elevacao | None = Depends(elevacao_opcional("cortesia")),
    db: Session = Depends(get_db),
):
    conta = ContaService(db).abrir(DadosConta(**entrada.model_dump()), operador, elev.administrador if elev else None)
    return ContaDetalhe.de(conta)


@router.get("/contas/{conta_id}", response_model=ContaDetalhe, summary="Conta com extrato (RF-05)")
def obter(conta_id: int, _=Depends(garcom_admin), db: Session = Depends(get_db)):
    return ContaDetalhe.de(ContaService(db).obter(conta_id))


@router.patch("/contas/{conta_id}", response_model=ContaDetalhe, summary="Altera nome, celular ou comanda (RF-03)")
def alterar(
    conta_id: int,
    entrada: AlterarContaEntrada,
    _=Depends(garcom_admin),
    operador=Depends(exigir_operacao("alterar_conta")),
    db: Session = Depends(get_db),
):
    conta = ContaService(db).alterar(conta_id, entrada.versao, entrada.nome, entrada.celular, entrada.numero, operador)
    return ContaDetalhe.de(conta)


@router.post("/contas/{conta_id}/cancelar", response_model=ContaDetalhe, summary="Cancela conta sem consumo (RF-04)")
def cancelar(
    conta_id: int,
    entrada: CancelarEntrada,
    _=Depends(garcom_admin),
    operador=Depends(exigir_operacao("cancelar_conta")),
    db: Session = Depends(get_db),
):
    return ContaDetalhe.de(ContaService(db).cancelar(conta_id, entrada.motivo, operador))


@router.post(
    "/contas/{conta_id}/lancamentos",
    response_model=ContaDetalhe,
    status_code=201,
    summary="Lança um pedido com vários itens (RF-06, RF-08)",
)
def lancar(
    conta_id: int,
    entrada: PedidoEntrada,
    _=Depends(garcom_admin),
    operador=Depends(exigir_operacao("lancar")),
    db: Session = Depends(get_db),
):
    pedido = [ItemPedido(i.codigo, i.quantidade, i.observacao) for i in entrada.itens]
    return ContaDetalhe.de(LancamentoService(db).lancar(conta_id, pedido, operador))


@router.post("/lancamentos/{lancamento_id}/estornar", response_model=LancamentoSaida, summary="Estorna item (RF-07)")
def estornar(
    lancamento_id: int, usuario=Depends(garcom_admin), elev: Elevacao = Depends(exigir_elevacao("estornar")), db: Session = Depends(get_db)
):
    return LancamentoService(db).estornar(lancamento_id, elev.administrador, elev.motivo, usuario)


@router.post("/contas/{conta_id}/pagamentos", response_model=PagamentoRegistrado, status_code=201, summary="Registra pagamento (RF-12)")
def pagar(
    conta_id: int,
    entrada: PagamentoEntrada,
    _=Depends(garcom_admin),
    operador=Depends(exigir_operacao("pagar")),
    db: Session = Depends(get_db),
):
    conta, troco = FechamentoService(db).registrar_pagamento(
        conta_id, entrada.forma, entrada.valor_centavos, entrada.recebido_centavos, operador
    )
    return PagamentoRegistrado(troco_centavos=troco, conta=ContaDetalhe.de(conta))


@router.post("/pagamentos/{pagamento_id}/excluir", response_model=ContaDetalhe, summary="Exclui pagamento (RF-13)")
def excluir_pagamento(
    pagamento_id: int,
    usuario=Depends(garcom_admin),
    elev: Elevacao = Depends(exigir_elevacao("excluir_pagamento")),
    db: Session = Depends(get_db),
):
    return ContaDetalhe.de(FechamentoService(db).excluir_pagamento(pagamento_id, elev.administrador, elev.motivo, usuario))


@router.post("/contas/{conta_id}/taxa-servico/dispensar", response_model=ContaDetalhe, summary="Dispensa a taxa de serviço (RF-11)")
def dispensar_taxa(
    conta_id: int, _=Depends(garcom_admin), operador=Depends(exigir_operacao("dispensar_taxa")), db: Session = Depends(get_db)
):
    return ContaDetalhe.de(FechamentoService(db).dispensar_taxa(conta_id, operador))


@router.post("/contas/{conta_id}/fechar", response_model=ContaDetalhe, summary="Fecha a conta (RF-14)")
def fechar(
    conta_id: int,
    entrada: FecharEntrada | None = None,
    _=Depends(garcom_admin),
    operador=Depends(exigir_operacao("fechar")),
    db: Session = Depends(get_db),
):
    confirmar = entrada.confirmar_pendentes if entrada else False
    return ContaDetalhe.de(FechamentoService(db).fechar(conta_id, operador, confirmar))
