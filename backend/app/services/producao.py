"""UC04 e UC05 — Filas da cozinha e do balcão (RF-15, RF-16; RN11)."""

from datetime import datetime

from sqlalchemy.orm import Session

from app.core.clock import agora
from app.domain import regras
from app.domain.enums import Perfil, StatusPedido
from app.domain.exceptions import ErroAcesso, ErroDominio, ErroValidacao
from app.models import Lancamento, Usuario
from app.repositories.contas import LancamentoRepositorio
from app.repositories.usuarios import UsuarioRepositorio
from app.services.auditoria import AuditoriaService
from app.services.expediente import ExpedienteService

S = StatusPedido


class ProducaoService:
    def __init__(self, db: Session):
        self.db = db
        self.repo = LancamentoRepositorio(db)
        self.usuarios = UsuarioRepositorio(db)
        self.expediente = ExpedienteService(db)
        self.auditoria = AuditoriaService(db)

    def fila_cozinha(self, desde: datetime | None) -> list[Lancamento]:
        return self.repo.fila(True, (S.SOLICITADO, S.EM_PREPARO), desde)

    def fila_balcao(self, desde: datetime | None) -> tuple[list[Lancamento], list[Lancamento]]:
        """Devolve (a preparar no bar, prontos para entrega)."""
        if desde is not None:
            mudou = self.repo.fila(None, (), desde)
            return [x for x in mudou if not x.preparo_cozinha], [x for x in mudou if x.preparo_cozinha]
        bar = self.repo.fila(False, (S.SOLICITADO, S.EM_PREPARO), None)
        prontos_cozinha = self.repo.fila(True, (S.PRONTO,), None)
        return bar, prontos_cozinha

    def iniciar(self, lancamento_id: int, usuario: Usuario) -> Lancamento:
        lanc = self._obter(lancamento_id)
        if usuario.perfil == Perfil.COZINHA and not lanc.preparo_cozinha:
            raise ErroAcesso("ITEM_DO_BAR", "Este item é preparado no balcão.")
        if usuario.perfil == Perfil.BALCAO and lanc.preparo_cozinha:
            raise ErroAcesso("ITEM_DA_COZINHA", "Este item é preparado na cozinha.")
        lanc.status = regras.transicao(lanc.status, "iniciar", lanc.preparo_cozinha)
        lanc.iniciado_em = agora()
        self.auditoria.registrar("iniciar_preparo", "lancamento", lanc.id, usuario.id)
        self.db.commit()
        return lanc

    def pronto(self, lancamento_id: int, usuario: Usuario) -> Lancamento:
        lanc = self._obter(lancamento_id)
        lanc.status = regras.transicao(lanc.status, "pronto", lanc.preparo_cozinha)
        lanc.pronto_em = agora()
        self.auditoria.registrar("concluir_preparo", "lancamento", lanc.id, usuario.id)
        self.db.commit()
        return lanc

    def entregar(self, ids: list[int], garcom_codigo: int, operador: Usuario) -> list[Lancamento]:
        if not ids:
            raise ErroValidacao("NENHUM_ITEM", "Selecione ao menos um item para entregar.")
        garcom = self.usuarios.por_codigo(garcom_codigo)
        if garcom is None or not garcom.ativo or garcom.perfil not in (Perfil.GARCOM, Perfil.ADMIN):
            raise ErroValidacao("GARCOM_INVALIDO", "Código de garçom inexistente ou inativo.")
        t = agora()
        entregues = []
        for i in dict.fromkeys(ids):
            lanc = self._obter(i)
            lanc.status = regras.transicao(lanc.status, "entregar", lanc.preparo_cozinha)
            lanc.entregue_em, lanc.entregue_por, lanc.entregue_a = t, operador.id, garcom.id
            entregues.append(lanc)
        self.auditoria.registrar(
            "entregar",
            "lancamento",
            ",".join(str(x.id) for x in entregues)[:40],
            operador.id,
            depois={"garcom": garcom.codigo, "itens": [x.id for x in entregues]},
        )
        self.db.commit()
        return entregues

    def _obter(self, lancamento_id: int) -> Lancamento:
        self.expediente.exigir_aberto()
        lanc = self.repo.obter_ou_404(lancamento_id)
        if lanc.item_id is None:
            raise ErroDominio("ITEM_SEM_PREPARO", "O ingresso não passa pelas filas de preparo.")
        return lanc
