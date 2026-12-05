"""Dados da requisição corrente (IP, navegador, request_id) usados pela auditoria e pelos logs."""

from contextvars import ContextVar
from dataclasses import dataclass


@dataclass
class ContextoRequisicao:
    request_id: str | None = None
    ip: str | None = None
    user_agent: str | None = None


_ctx: ContextVar[ContextoRequisicao | None] = ContextVar("ctx_requisicao", default=None)


def definir(ctx: ContextoRequisicao) -> None:
    _ctx.set(ctx)


def atual() -> ContextoRequisicao:
    return _ctx.get() or ContextoRequisicao()
