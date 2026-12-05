"""UC03 — Fechar Conta e Registrar Pagamentos (RF-10 a RF-14; RN06, RN08, RN09, RN10)."""

from sqlalchemy.orm import Session

from app.core.clock import agora
from app.domain import regras
from app.domain.enums import FormaPagamento, StatusConta
from app.domain.exceptions import ErroDominio
from app.models import Conta, Pagamento, Usuario
from app.repositories.contas import ContaRepositorio, PagamentoRepositorio
from app.services import extrato as ext
from app.services.auditoria import AuditoriaService
from app.services.expediente import ExpedienteService


class FechamentoService:
    def __init__(self, db: Session):
        self.db = db
        self.contas = ContaRepositorio(db)
        self.pagamentos = PagamentoRepositorio(db)
        self.expediente = ExpedienteService(db)
        self.auditoria = AuditoriaService(db)

    def registrar_pagamento(
        self, conta_id: int, forma: FormaPagamento, valor: int, recebido: int | None, operador: Usuario
    ) -> tuple[Conta, int]:
        self.expediente.exigir_aberto()
        conta = self._aberta(conta_id)
        saldo = ext.calcular(conta).saldo_centavos
        troco = regras.calcular_pagamento(saldo, forma, valor, recebido)
        pg = Pagamento(
            conta_id=conta.id,
            forma=forma,
            valor_centavos=valor,
            recebido_centavos=(recebido if recebido is not None else valor) if forma == FormaPagamento.DINHEIRO else None,
            registrado_por=operador.id,
        )
        self.db.add(pg)
        self.contas.tocar(conta)
        self.db.flush()
        self.auditoria.registrar(
            "pagar", "pagamento", pg.id, operador.id, depois={"conta_id": conta.id, "forma": forma.value, "valor": valor, "troco": troco}
        )
        self.db.commit()
        return self._recarregar(conta.id), troco

    def excluir_pagamento(self, pagamento_id: int, admin: Usuario, motivo: str, solicitante: Usuario) -> Conta:
        pg = self.pagamentos.obter_ou_404(pagamento_id)
        conta = self._aberta(pg.conta_id)
        if not pg.ativo:
            raise ErroDominio("PAGAMENTO_JA_EXCLUIDO", "Este pagamento já foi excluído.")
        pg.ativo, pg.excluido_em, pg.excluido_por, pg.motivo_exclusao = False, agora(), admin.id, motivo
        self.contas.tocar(conta)
        self.auditoria.registrar(
            "excluir_pagamento",
            "pagamento",
            pg.id,
            solicitante.id,
            autorizador_id=admin.id,
            antes={"valor": pg.valor_centavos, "forma": pg.forma.value},
            motivo=motivo,
        )
        self.db.commit()
        return self._recarregar(conta.id)

    def dispensar_taxa(self, conta_id: int, operador: Usuario) -> Conta:
        conta = self._aberta(conta_id)
        if conta.taxa_dispensada:
            raise ErroDominio("TAXA_JA_DISPENSADA", "A taxa de serviço já foi dispensada.")
        e = ext.calcular(conta)
        if e.pago_centavos > e.subtotal_centavos:
            raise ErroDominio("PAGO_MAIOR_QUE_TOTAL", "Os pagamentos já registrados superam o total sem taxa. Exclua um pagamento antes.")
        conta.taxa_dispensada, conta.taxa_dispensada_por = True, operador.id
        self.auditoria.registrar("dispensar_taxa", "conta", conta.id, operador.id, antes={"taxa": e.taxa_servico_centavos})
        self.db.commit()
        return self._recarregar(conta.id)

    def fechar(self, conta_id: int, operador: Usuario, confirmar_pendentes: bool = False) -> Conta:
        conta = self._aberta(conta_id)
        e = ext.calcular(conta)
        if e.saldo_centavos != 0:
            raise ErroDominio(
                "RN10_SALDO_DIFERENTE_DE_ZERO", "A soma dos pagamentos deve ser igual ao total da conta.", saldo_centavos=e.saldo_centavos
            )
        if e.pendentes and not confirmar_pendentes:
            raise ErroDominio(
                "ITENS_NAO_ENTREGUES",
                "Há itens ainda não entregues. Confirme para fechar mesmo assim.",
                itens=[f"{p.quantidade}× {p.descricao} ({p.status.value})" for p in e.pendentes],
            )
        conta.status, conta.fechada_em, conta.fechada_por = StatusConta.FECHADA, agora(), operador.id
        self.auditoria.registrar(
            "fechar_conta", "conta", conta.id, operador.id, depois={"total": e.total_centavos, "taxa": e.taxa_servico_centavos}
        )
        self.db.commit()
        return self._recarregar(conta.id)

    def _aberta(self, conta_id: int) -> Conta:
        conta = self.contas.completa(conta_id) or self.contas.obter_ou_404(conta_id)
        if conta.status != StatusConta.ABERTA:
            raise ErroDominio("CONTA_NAO_ABERTA", f"A conta está {conta.status.value.lower()}.")
        return conta

    def _recarregar(self, conta_id: int) -> Conta:
        self.db.expire_all()
        return self.contas.completa(conta_id)
