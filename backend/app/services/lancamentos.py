"""UC02 — Lançar e Estornar Itens (RF-06 a RF-08; RN05, RN06, RN11, RN13)."""

from dataclasses import dataclass

from sqlalchemy.orm import Session

from app.core.clock import agora
from app.domain import regras
from app.domain.enums import StatusConta, StatusPedido
from app.domain.exceptions import ErroDominio, ErroValidacao
from app.models import Conta, Lancamento, Usuario
from app.repositories.cadastros import ItemRepositorio
from app.repositories.contas import ContaRepositorio, LancamentoRepositorio
from app.services.auditoria import AuditoriaService
from app.services.expediente import ExpedienteService


@dataclass
class ItemPedido:
    codigo: int
    quantidade: int
    observacao: str | None = None


class LancamentoService:
    def __init__(self, db: Session):
        self.db = db
        self.contas = ContaRepositorio(db)
        self.itens = ItemRepositorio(db)
        self.lancamentos = LancamentoRepositorio(db)
        self.expediente = ExpedienteService(db)
        self.auditoria = AuditoriaService(db)

    def lancar(self, conta_id: int, pedido: list[ItemPedido], operador: Usuario) -> Conta:
        """Grava todos os itens do pedido numa única transação, com preço e taxa congelados (RN05)."""
        self.expediente.exigir_aberto()
        if not pedido:
            raise ErroValidacao("PEDIDO_VAZIO", "Adicione pelo menos um item ao pedido.")
        conta = self._conta_aberta(conta_id)
        t = agora()
        novos = []
        for p in pedido:
            if not 1 <= p.quantidade <= 99:
                raise ErroValidacao("QUANTIDADE_INVALIDA", "A quantidade deve estar entre 1 e 99.")
            item = self.itens.por_codigo(p.codigo)
            if item is None or not item.ativo or not item.tipo.ativo:
                raise ErroValidacao("ITEM_INDISPONIVEL", f"Item {p.codigo} inexistente ou inativo.", item_codigo=p.codigo)
            novos.append(
                Lancamento(
                    conta_id=conta.id,
                    item_id=item.id,
                    tipo_id=item.tipo_id,
                    descricao=item.descricao,
                    quantidade=p.quantidade,
                    preco_unit_centavos=item.preco_centavos,
                    percentual_servico_bp=item.tipo.percentual_servico_bp,
                    preparo_cozinha=item.tipo.preparo_cozinha,
                    observacao=(p.observacao or "").strip()[:140] or None,
                    status=StatusPedido.SOLICITADO,
                    solicitado_em=t,
                    atualizado_em=t,
                    lancado_por=operador.id,
                )
            )
        self.db.add_all(novos)
        self.contas.tocar(conta)
        self.db.flush()
        self.auditoria.registrar(
            "lancar",
            "conta",
            conta.id,
            operador.id,
            depois={"itens": [{"id": n.id, "descricao": n.descricao, "qtd": n.quantidade, "preco": n.preco_unit_centavos} for n in novos]},
        )
        self.db.commit()
        return self.contas.completa(conta.id)

    def estornar(self, lancamento_id: int, admin: Usuario, motivo: str, solicitante: Usuario) -> Lancamento:
        lanc = self.lancamentos.obter_ou_404(lancamento_id)
        if lanc.item_id is None:
            raise ErroDominio("ESTORNO_INGRESSO", "O ingresso só é estornado pelo cancelamento da conta.")
        conta = self._conta_aberta(lanc.conta_id)
        status_antes = lanc.status
        lanc.status = regras.transicao(lanc.status, "estornar", lanc.preparo_cozinha)
        lanc.estornado_em, lanc.estornado_por, lanc.motivo_estorno = agora(), admin.id, motivo
        self.contas.tocar(conta)
        self.auditoria.registrar(
            "estornar",
            "lancamento",
            lanc.id,
            solicitante.id,
            autorizador_id=admin.id,
            antes={"status": status_antes.value},
            depois={"status": lanc.status.value},
            motivo=motivo,
        )
        self.db.commit()
        return lanc

    def _conta_aberta(self, conta_id: int) -> Conta:
        conta = self.contas.completa(conta_id) or self.contas.obter_ou_404(conta_id)
        if conta.status != StatusConta.ABERTA:
            raise ErroDominio("CONTA_NAO_ABERTA", f"A conta está {conta.status.value.lower()}.")
        return conta
