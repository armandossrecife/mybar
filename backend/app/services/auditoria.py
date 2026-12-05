"""Registro da trilha de auditoria (RF-24). Sempre chamado na mesma transação da operação auditada."""

from sqlalchemy.orm import Session

from app.core import contexto
from app.models import Auditoria


class AuditoriaService:
    def __init__(self, db: Session):
        self.db = db

    def registrar(
        self,
        acao: str,
        entidade: str,
        entidade_id: int | str | None,
        usuario_id: int | None,
        *,
        autorizador_id: int | None = None,
        antes: dict | None = None,
        depois: dict | None = None,
        motivo: str | None = None,
    ) -> None:
        ctx = contexto.atual()
        self.db.add(
            Auditoria(
                acao=acao,
                entidade=entidade,
                entidade_id=None if entidade_id is None else str(entidade_id),
                usuario_id=usuario_id,
                autorizador_id=autorizador_id,
                antes=antes,
                depois=depois,
                motivo=motivo,
                ip=ctx.ip,
                user_agent=ctx.user_agent,
                request_id=ctx.request_id,
            )
        )
