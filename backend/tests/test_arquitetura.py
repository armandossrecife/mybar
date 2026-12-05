"""Regras de dependência entre camadas (Documento de Arquitetura, seção 5.1) e RBAC em todas as rotas."""

import ast
import pathlib

from fastapi.routing import APIRoute

from app.main import app

APP = pathlib.Path(__file__).resolve().parents[1] / "app"
PUBLICAS = {"/api/v1/auth/login", "/api/v1/auth/refresh", "/api/v1/health"}


def _imports(pasta: str) -> set[tuple[str, str]]:
    achados = set()
    for arq in (APP / pasta).rglob("*.py"):
        for no in ast.walk(ast.parse(arq.read_text(encoding="utf-8"))):
            if isinstance(no, ast.ImportFrom) and no.module:
                achados.add((arq.name, no.module))
            elif isinstance(no, ast.Import):
                achados.update((arq.name, n.name) for n in no.names)
    return achados


def _violacoes(pasta: str, proibidos: tuple[str, ...]) -> list:
    return sorted((a, m) for a, m in _imports(pasta) if m.startswith(proibidos))


def test_rotas_nao_acessam_orm_nem_repositorios():
    assert _violacoes("api", ("app.models", "app.repositories", "sqlalchemy.orm.query")) == []


def test_dominio_e_puro():
    assert _violacoes("domain", ("sqlalchemy", "fastapi", "app.models", "app.repositories", "app.services")) == []


def test_servicos_nao_conhecem_http():
    assert _violacoes("services", ("fastapi", "starlette", "app.api")) == []


def test_repositorios_nao_conhecem_servicos_nem_http():
    assert _violacoes("repositories", ("fastapi", "app.services", "app.api")) == []


def _rotas():
    """Percorre as rotas, inclusive as de routers incluídos de forma preguiçosa (FastAPI recente)."""
    from app.api.v1.routers import auth, cadastros, contas, gestao, producao

    for mod in (auth, cadastros, contas, gestao, producao):
        for r in mod.router.routes:
            if isinstance(r, APIRoute):
                yield "/api/v1" + r.path, r


def _tem_perfil(rota: APIRoute) -> bool:
    pilha = list(rota.dependant.dependencies)
    while pilha:
        d = pilha.pop()
        if getattr(d.call, "perfis", None):
            return True
        pilha.extend(d.dependencies)
    return False


def test_toda_rota_declara_perfil():
    sem_perfil = [p for p, r in _rotas() if p not in PUBLICAS and not _tem_perfil(r)]
    assert sem_perfil == []


def test_openapi_documenta_todas_as_rotas():
    caminhos = app.openapi()["paths"]
    assert {p for p, _ in _rotas()} <= set(caminhos)
