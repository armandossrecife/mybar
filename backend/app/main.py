"""Ponto de entrada da API MyBar (monólito em camadas)."""

from fastapi import FastAPI

from app.api.v1.routers import auth, cadastros, contas, gestao, producao
from app.core import database
from app.core.config import get_settings
from app.core.errors import registrar_handlers
from app.core.limiter import limiter
from app.core.logging import ContextoMiddleware, configurar_logs

DESCRICAO = """API REST do **MyBar — Sistema Gerenciador de Bares e Restaurantes**.

* Autenticação com JWT (access token de 15 min) e refresh token rotativo em cookie HttpOnly.
* Operações sensíveis exigem `X-Operation-Token` (PIN, SF01) ou `X-Elevation-Token` (Administrador, SF02).
* Valores monetários em **centavos**; percentuais em **pontos-base** (1000 = 10,00%).
* Erros em `application/problem+json` com `codigo` da regra de negócio violada.
"""


def create_app() -> FastAPI:
    cfg = get_settings()
    cfg.validar()
    configurar_logs()
    if database._engine is None:
        database.configurar(cfg.database_url)

    app = FastAPI(
        title="MyBar API", version="1.0.0", description=DESCRICAO, docs_url="/api/docs", redoc_url=None, openapi_url="/api/openapi.json"
    )
    app.state.limiter = limiter
    app.add_middleware(ContextoMiddleware)
    registrar_handlers(app)
    for r in (auth.router, contas.router, producao.router, cadastros.router, gestao.router):
        app.include_router(r, prefix="/api/v1")
    return app


app = create_app()
