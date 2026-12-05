from datetime import datetime

from sqlalchemy import JSON, ForeignKey, Index, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.clock import agora
from app.models.base import Base, UTCDateTime


class Auditoria(Base):
    """Trilha somente de inclusão (RF-24). Gatilhos criados na migração impedem UPDATE e DELETE."""

    __tablename__ = "auditoria"
    __table_args__ = (Index("ix_auditoria_entidade", "entidade", "entidade_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    ocorrido_em: Mapped[datetime] = mapped_column(UTCDateTime, default=agora, index=True)
    usuario_id: Mapped[int | None]
    autorizador_id: Mapped[int | None]
    acao: Mapped[str] = mapped_column(String(60))
    entidade: Mapped[str] = mapped_column(String(40))
    entidade_id: Mapped[str | None] = mapped_column(String(40))
    antes: Mapped[dict | None] = mapped_column(JSON)
    depois: Mapped[dict | None] = mapped_column(JSON)
    motivo: Mapped[str | None] = mapped_column(Text)
    ip: Mapped[str | None] = mapped_column(String(45))
    user_agent: Mapped[str | None] = mapped_column(String(255))
    request_id: Mapped[str | None] = mapped_column(String(36))


class Arquivo(Base):
    """Metadados de arquivos guardados no diretório de armazenamento local (ADR-11)."""

    __tablename__ = "arquivo"

    id: Mapped[int] = mapped_column(primary_key=True)
    finalidade: Mapped[str] = mapped_column(String(30))
    nome_original: Mapped[str] = mapped_column(String(200))
    caminho_relativo: Mapped[str] = mapped_column(String(300))
    mime: Mapped[str] = mapped_column(String(100))
    tamanho: Mapped[int]
    sha256: Mapped[str] = mapped_column(String(64))
    criado_por: Mapped[int] = mapped_column(ForeignKey("usuario.id"))
    criado_em: Mapped[datetime] = mapped_column(UTCDateTime, default=agora)
    expira_em: Mapped[datetime | None] = mapped_column(UTCDateTime, index=True)
