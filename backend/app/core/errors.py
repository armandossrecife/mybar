"""Conversão de erros em respostas application/problem+json (RFC 9457, ADR-09)."""

import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from slowapi.errors import RateLimitExceeded
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm.exc import StaleDataError
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.core import contexto
from app.domain.exceptions import ErroDominio

log = logging.getLogger("mybar")

TITULOS = {
    400: "Requisição inválida",
    401: "Não autenticado",
    403: "Acesso negado",
    404: "Não encontrado",
    405: "Método não permitido",
    409: "Conflito",
    422: "Dados inválidos",
    429: "Muitas tentativas",
    500: "Erro interno",
}


def problema(status: int, codigo: str, detalhe: str, **extras) -> JSONResponse:
    corpo = {
        "type": f"/erros/{codigo}",
        "title": TITULOS.get(status, "Erro"),
        "status": status,
        "codigo": codigo,
        "detail": detalhe,
        "request_id": contexto.atual().request_id,
        **extras,
    }
    return JSONResponse(corpo, status_code=status, media_type="application/problem+json")


def registrar_handlers(app: FastAPI) -> None:
    @app.exception_handler(ErroDominio)
    async def _dominio(_: Request, exc: ErroDominio):
        return problema(exc.status, exc.codigo, exc.mensagem, **exc.extras)

    @app.exception_handler(RequestValidationError)
    async def _validacao(_: Request, exc: RequestValidationError):
        erros = [{"campo": ".".join(str(p) for p in e["loc"][1:]), "mensagem": e["msg"]} for e in exc.errors()]
        return problema(422, "VALIDACAO", "Verifique os campos informados.", erros=erros)

    @app.exception_handler(StarletteHTTPException)
    async def _http(_: Request, exc: StarletteHTTPException):
        return problema(exc.status_code, f"HTTP_{exc.status_code}", str(exc.detail))

    @app.exception_handler(StaleDataError)
    async def _versao(_: Request, exc: StaleDataError):
        return problema(409, "CONFLITO_VERSAO", "O registro foi alterado por outro usuário. Recarregue e tente de novo.")

    @app.exception_handler(IntegrityError)
    async def _integridade(_: Request, exc: IntegrityError):
        log.warning("Violação de integridade: %s", exc.orig)
        return problema(409, "CONFLITO_INTEGRIDADE", "A operação viola uma regra de unicidade ou integridade.")

    @app.exception_handler(RateLimitExceeded)
    async def _limite(_: Request, exc: RateLimitExceeded):
        return problema(429, "LIMITE_REQUISICOES", "Muitas tentativas. Aguarde um minuto e tente novamente.")

    @app.exception_handler(Exception)
    async def _inesperado(_: Request, exc: Exception):
        log.exception("Erro não tratado")
        return problema(500, "ERRO_INTERNO", "Erro inesperado. Informe o request_id ao suporte.")
