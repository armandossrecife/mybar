"""UC09 (parte) — Abrir e encerrar expediente (RF-21, RN13, RN14)."""

from sqlalchemy.orm import Session

from app.core.clock import agora
from app.domain.enums import StatusExpediente
from app.domain.exceptions import ErroDominio
from app.models import Expediente, Usuario
from app.repositories.contas import ContaRepositorio, ExpedienteRepositorio
from app.services.auditoria import AuditoriaService


class ExpedienteService:
    def __init__(self, db: Session):
        self.db = db
        self.repo = ExpedienteRepositorio(db)
        self.auditoria = AuditoriaService(db)

    def atual(self) -> Expediente | None:
        return self.repo.aberto()

    def ultimo(self) -> Expediente | None:
        return self.repo.ultimo()

    def exigir_aberto(self) -> Expediente:
        exp = self.repo.aberto()
        if exp is None:
            raise ErroDominio("RN13_EXPEDIENTE_FECHADO", "O expediente está encerrado. Peça ao Administrador para abri-lo.")
        return exp

    def abrir(self, admin: Usuario) -> Expediente:
        if self.repo.aberto():
            raise ErroDominio("EXPEDIENTE_JA_ABERTO", "Já existe um expediente aberto.")
        exp = self.repo.adicionar(Expediente(status=StatusExpediente.ABERTO, aberto_por=admin.id))
        self.auditoria.registrar("abrir_expediente", "expediente", exp.id, admin.id)
        self.db.commit()
        return exp

    def encerrar(self, admin: Usuario) -> Expediente:
        exp = self.exigir_aberto()
        contas = ContaRepositorio(self.db)
        if contas.contar_abertas():
            raise ErroDominio(
                "RN14_CONTAS_ABERTAS",
                "Feche ou cancele as contas abertas antes de encerrar o expediente.",
                comandas=contas.numeros_abertas(),
            )
        exp.status, exp.encerrado_em, exp.encerrado_por = StatusExpediente.ENCERRADO, agora(), admin.id
        self.auditoria.registrar("encerrar_expediente", "expediente", exp.id, admin.id)
        self.db.commit()
        return exp
