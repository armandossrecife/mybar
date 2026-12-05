"""Logs estruturados em JSON, com request_id, sem dados pessoais (RNF-12, RNF-20)."""

import json
import logging
import sys
import time
import uuid

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request

from app.core import contexto


class FormatoJSON(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        dados = {"nivel": record.levelname, "logger": record.name, "msg": record.getMessage(), "request_id": contexto.atual().request_id}
        dados.update(getattr(record, "extra_campos", {}))
        if record.exc_info:
            dados["exc"] = self.formatException(record.exc_info)
        return json.dumps(dados, ensure_ascii=False)


def configurar_logs() -> None:
    h = logging.StreamHandler(sys.stdout)
    h.setFormatter(FormatoJSON())
    raiz = logging.getLogger("mybar")
    raiz.handlers = [h]
    raiz.setLevel(logging.INFO)
    raiz.propagate = False


class ContextoMiddleware(BaseHTTPMiddleware):
    """Define request_id, IP e navegador da requisição e registra uma linha de log por chamada."""

    async def dispatch(self, request: Request, call_next):
        rid = request.headers.get("x-request-id") or str(uuid.uuid4())
        ip = request.client.host if request.client else None
        contexto.definir(contexto.ContextoRequisicao(rid, ip, (request.headers.get("user-agent") or "")[:255]))
        inicio = time.perf_counter()
        resposta = await call_next(request)
        ms = round((time.perf_counter() - inicio) * 1000, 1)
        resposta.headers["X-Request-ID"] = rid
        logging.getLogger("mybar.http").info(
            "requisicao",
            extra={"extra_campos": {"metodo": request.method, "rota": request.url.path, "status": resposta.status_code, "ms": ms}},
        )
        return resposta
