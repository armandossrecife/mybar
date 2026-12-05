"""Infraestrutura de testes.

Por padrão os testes usam SQLite: um banco-modelo é migrado e populado uma vez e copiado para cada teste.
Para rodar contra PostgreSQL (ou MySQL), defina MYBAR_TEST_DATABASE_URL; nesse caso as tabelas são
esvaziadas (TRUNCATE) e repopuladas antes de cada teste.
"""

import os
import shutil
import tempfile

os.environ.update(
    {
        "MYBAR_AMBIENTE": "teste",
        "MYBAR_RATE_LIMIT_ENABLED": "false",
        "MYBAR_JWT_SECRET": "segredo-de-teste-com-mais-de-32-caracteres-123",
        "MYBAR_STORAGE_DIR": tempfile.mkdtemp(prefix="mybar-storage-"),
        "MYBAR_DATABASE_URL": "sqlite:///" + os.path.join(tempfile.mkdtemp(prefix="mybar-boot-"), "boot.db"),
    }
)

import pytest  # noqa: E402
from alembic import command  # noqa: E402
from alembic.config import Config  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import create_engine, text  # noqa: E402

from app.core import database  # noqa: E402
from app.main import app  # noqa: E402
from scripts.seed import semear  # noqa: E402

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
URL_EXTERNA = os.environ.get("MYBAR_TEST_DATABASE_URL")

ADMIN = ("admin@mybar.local", "Gestao#2026", 1, "9071")
GARCOM = ("garcom@mybar.local", "Atende#2026", 10, "2468")
COZINHA = ("cozinha@mybar.local", "Panela#2026", 20, "3579")
BALCAO = ("balcao@mybar.local", "Drinks#2026", 30, "8642")


def migrar(url: str) -> None:
    cfg = Config(os.path.join(RAIZ, "alembic.ini"))
    cfg.set_main_option("script_location", os.path.join(RAIZ, "alembic"))
    cfg.attributes["url"] = url
    cfg.attributes["configurar_logs"] = False
    command.upgrade(cfg, "head")


@pytest.fixture(scope="session")
def banco_modelo(tmp_path_factory):
    if URL_EXTERNA:
        migrar(URL_EXTERNA)
        return URL_EXTERNA
    caminho = tmp_path_factory.mktemp("modelo") / "modelo.db"
    url = f"sqlite:///{caminho}"
    migrar(url)
    database.configurar(url)
    with database.SessionLocal() as db:
        semear(db, demo=True)
    database.engine().dispose()
    return str(caminho)


@pytest.fixture
def client(banco_modelo, tmp_path):
    if URL_EXTERNA:
        eng = create_engine(URL_EXTERNA)
        with eng.begin() as c:
            tabelas = [
                r[0]
                for r in c.execute(text("SELECT tablename FROM pg_tables WHERE schemaname = 'public' AND tablename <> 'alembic_version'"))
            ]
            c.execute(text(f"TRUNCATE {', '.join(tabelas)} RESTART IDENTITY CASCADE"))
        eng.dispose()
        database.configurar(URL_EXTERNA)
        with database.SessionLocal() as db:
            semear(db, demo=True)
    else:
        destino = tmp_path / "teste.db"
        shutil.copy(banco_modelo, destino)
        database.configurar(f"sqlite:///{destino}")
    with TestClient(app, raise_server_exceptions=False) as c:
        yield c
    database.engine().dispose()


# ------------------------------------------------------------------ auxiliares
def login(client, credenciais) -> dict:
    r = client.post("/api/v1/auth/login", json={"identificador": credenciais[0], "senha": credenciais[1]})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def token_pin(client, headers, credenciais, acao) -> str:
    r = client.post("/api/v1/auth/pin", headers=headers, json={"codigo": credenciais[2], "pin": credenciais[3], "acao": acao})
    assert r.status_code == 200, r.text
    return r.json()["token"]


def com_pin(client, headers, credenciais, acao) -> dict:
    return {**headers, "X-Operation-Token": token_pin(client, headers, credenciais, acao)}


def com_elevacao(client, headers, acao, motivo="Item lançado na conta errada") -> dict:
    r = client.post(
        "/api/v1/auth/elevar", headers=headers, json={"identificador": ADMIN[0], "senha": ADMIN[1], "motivo": motivo, "acao": acao}
    )
    assert r.status_code == 200, r.text
    return {**headers, "X-Elevation-Token": r.json()["token"]}


def gerar_cpf(base: int) -> str:
    d = [int(c) for c in f"{base:09d}"]
    for n in (9, 10):
        soma = sum(d[i] * (n + 1 - i) for i in range(n))
        d.append((soma * 10) % 11 % 10)
    return "".join(map(str, d))


@pytest.fixture
def admin(client):
    return login(client, ADMIN)


@pytest.fixture
def garcom(client):
    return login(client, GARCOM)


@pytest.fixture
def cozinha(client):
    return login(client, COZINHA)


@pytest.fixture
def balcao(client):
    return login(client, BALCAO)


@pytest.fixture
def expediente(client, admin):
    r = client.post("/api/v1/expediente/abrir", headers=admin)
    assert r.status_code == 200, r.text
    return r.json()


@pytest.fixture
def abrir_conta(client, garcom, expediente):
    contador = iter(range(1, 10_000))

    def _abrir(numero=None, cpf=None, nome="Raimundo Moura", categoria_id=None, headers_extra=None):
        n = next(contador)
        corpo = {"cpf": cpf or gerar_cpf(123456000 + n), "nome": nome, "celular": "86999990000", "numero": numero or 100 + n}
        if categoria_id:
            corpo["categoria_ingresso_id"] = categoria_id
        h = {**com_pin(client, garcom, GARCOM, "abrir_conta"), **(headers_extra or {})}
        r = client.post("/api/v1/contas", headers=h, json=corpo)
        assert r.status_code == 201, r.text
        return r.json()

    return _abrir


@pytest.fixture
def lancar(client, garcom):
    def _lancar(conta_id, itens):
        r = client.post(
            f"/api/v1/contas/{conta_id}/lancamentos",
            headers=com_pin(client, garcom, GARCOM, "lancar"),
            json={"itens": [{"codigo": c, "quantidade": q} for c, q in itens]},
        )
        assert r.status_code == 201, r.text
        return r.json()

    return _lancar
