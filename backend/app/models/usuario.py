from datetime import datetime

from sqlalchemy import ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column

from app.core.clock import agora
from app.domain.enums import Perfil
from app.models.base import Base, UTCDateTime, tipo_enum


class Usuario(Base):
    __tablename__ = "usuario"

    id: Mapped[int] = mapped_column(primary_key=True)
    codigo: Mapped[int] = mapped_column(unique=True)
    nome: Mapped[str] = mapped_column(String(120))
    email: Mapped[str] = mapped_column(String(254), unique=True)
    perfil: Mapped[Perfil] = mapped_column(tipo_enum(Perfil, "perfil"))
    senha_hash: Mapped[str] = mapped_column(String(255))
    pin_hash: Mapped[str] = mapped_column(String(255))
    ativo: Mapped[bool] = mapped_column(default=True)
    falhas_senha: Mapped[int] = mapped_column(default=0)
    falhas_pin: Mapped[int] = mapped_column(default=0)
    senha_bloqueada_ate: Mapped[datetime | None] = mapped_column(UTCDateTime)
    pin_bloqueado_ate: Mapped[datetime | None] = mapped_column(UTCDateTime)
    criado_em: Mapped[datetime] = mapped_column(UTCDateTime, default=agora)
    atualizado_em: Mapped[datetime] = mapped_column(UTCDateTime, default=agora, onupdate=agora)


class RefreshToken(Base):
    """Refresh token opaco: só o hash SHA-256 fica no banco. Tokens da mesma sessão formam uma família."""

    __tablename__ = "refresh_token"

    id: Mapped[int] = mapped_column(primary_key=True)
    usuario_id: Mapped[int] = mapped_column(ForeignKey("usuario.id"), index=True)
    familia: Mapped[str] = mapped_column(String(36), index=True)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    criado_em: Mapped[datetime] = mapped_column(UTCDateTime, default=agora)
    expira_em: Mapped[datetime] = mapped_column(UTCDateTime)
    substituido_em: Mapped[datetime | None] = mapped_column(UTCDateTime)
    revogado_em: Mapped[datetime | None] = mapped_column(UTCDateTime)
    user_agent: Mapped[str | None] = mapped_column(String(255))


class TokenOperacaoUsado(Base):
    """jti dos tokens de operação/elevação já usados (uso único, ADR-07)."""

    __tablename__ = "token_operacao_usado"

    jti: Mapped[str] = mapped_column(String(36), primary_key=True)
    usado_em: Mapped[datetime] = mapped_column(UTCDateTime, default=agora)
    expira_em: Mapped[datetime] = mapped_column(UTCDateTime)
