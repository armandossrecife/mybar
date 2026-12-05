"""Autenticação, sessão, PIN (SF01) e elevação (SF02)."""

from datetime import timedelta

from app.core.config import get_settings
from tests.conftest import ADMIN, BALCAO, GARCOM, com_pin, login, token_pin


def test_login_devolve_access_e_cookie_httponly(client):
    r = client.post("/api/v1/auth/login", json={"identificador": "garcom@mybar.local", "senha": "Atende#2026"})
    assert r.status_code == 200
    corpo = r.json()
    assert corpo["usuario"]["perfil"] == "GARCOM" and corpo["expira_em_s"] == 900
    cookie = r.headers["set-cookie"]
    assert "mybar_refresh=" in cookie and "HttpOnly" in cookie and "SameSite=strict" in cookie
    assert "Path=/api/v1/auth" in cookie


def test_login_por_codigo(client):
    assert client.post("/api/v1/auth/login", json={"identificador": "10", "senha": "Atende#2026"}).status_code == 200


def test_login_invalido_e_generico_e_problem_json(client):
    r = client.post("/api/v1/auth/login", json={"identificador": "garcom@mybar.local", "senha": "errada123"})
    assert r.status_code == 401
    assert r.headers["content-type"].startswith("application/problem+json")
    assert r.json()["codigo"] == "CREDENCIAIS_INVALIDAS"
    r2 = client.post("/api/v1/auth/login", json={"identificador": "ninguem@x.com", "senha": "errada123"})
    assert r2.json()["detail"] == r.json()["detail"]  # não revela se o usuário existe


def test_rn15_bloqueio_apos_cinco_falhas(client):
    for _ in range(5):
        client.post("/api/v1/auth/login", json={"identificador": "10", "senha": "errada123"})
    r = client.post("/api/v1/auth/login", json={"identificador": "10", "senha": "Atende#2026"})
    assert r.status_code == 429 and r.json()["codigo"] == "CREDENCIAL_BLOQUEADA"


def test_rota_protegida_exige_token(client):
    r = client.get("/api/v1/contas")
    assert r.status_code == 401 and r.json()["codigo"] == "NAO_AUTENTICADO"
    r = client.get("/api/v1/contas", headers={"Authorization": "Bearer invalido"})
    assert r.status_code == 401 and r.json()["codigo"] == "TOKEN_INVALIDO"


def test_me(client, garcom):
    assert client.get("/api/v1/auth/me", headers=garcom).json()["codigo"] == 10


def test_refresh_rotativo(client):
    login(client, GARCOM)  # grava o cookie no cliente
    primeiro = client.cookies.get("mybar_refresh")
    r = client.post("/api/v1/auth/refresh")
    assert r.status_code == 200 and r.json()["access_token"]
    assert client.cookies.get("mybar_refresh") != primeiro


def test_refresh_reutilizado_apos_carencia_revoga_a_familia(client, monkeypatch):
    login(client, GARCOM)
    antigo = client.cookies.get("mybar_refresh")
    assert client.post("/api/v1/auth/refresh").status_code == 200
    novo = client.cookies.get("mybar_refresh")
    monkeypatch.setattr(get_settings(), "refresh_grace_s", -1)  # sem carência
    client.cookies.set("mybar_refresh", antigo, path="/api/v1/auth")
    r = client.post("/api/v1/auth/refresh")
    assert r.status_code == 401 and r.json()["codigo"] == "SESSAO_REVOGADA"
    client.cookies.set("mybar_refresh", novo, path="/api/v1/auth")
    assert client.post("/api/v1/auth/refresh").status_code == 401  # a família inteira caiu


def test_refresh_reutilizado_dentro_da_carencia_e_tolerado(client):
    login(client, GARCOM)
    antigo = client.cookies.get("mybar_refresh")
    assert client.post("/api/v1/auth/refresh").status_code == 200
    client.cookies.set("mybar_refresh", antigo, path="/api/v1/auth")
    assert client.post("/api/v1/auth/refresh").status_code == 200  # outra aba renovando junto


def test_logout_revoga_refresh(client):
    h = login(client, GARCOM)
    assert client.post("/api/v1/auth/logout", headers=h).status_code == 204
    assert client.post("/api/v1/auth/refresh").status_code == 401


def test_access_expirado(client, garcom, monkeypatch):
    from app.core import security

    real = security.agora
    monkeypatch.setattr(security, "agora", lambda: real() - timedelta(hours=1))
    token, _ = security.criar_jwt(2, "access", 60, perfil="GARCOM")
    r = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert r.status_code == 401 and r.json()["codigo"] == "TOKEN_EXPIRADO"


def test_pin_errado_e_perfil_sem_permissao(client, garcom):
    r = client.post("/api/v1/auth/pin", headers=garcom, json={"codigo": 10, "pin": "9999", "acao": "lancar"})
    assert r.status_code == 401 and r.json()["codigo"] == "PIN_INVALIDO"
    r = client.post("/api/v1/auth/pin", headers=garcom, json={"codigo": 30, "pin": "8642", "acao": "lancar"})
    assert r.status_code == 403  # Atendente de Balcão não lança itens


def test_token_de_operacao_e_de_uso_unico_e_ligado_a_acao(client, garcom, expediente):
    h = com_pin(client, garcom, GARCOM, "fechar")
    corpo = {"cpf": "52998224725", "nome": "Ana", "celular": "86999990000", "numero": 7}
    r = client.post("/api/v1/contas", headers=h, json=corpo)
    assert r.status_code == 401 and r.json()["codigo"] == "TOKEN_ACAO_DIFERENTE"
    h = com_pin(client, garcom, GARCOM, "abrir_conta")
    assert client.post("/api/v1/contas", headers=h, json=corpo).status_code == 201
    corpo2 = {**corpo, "cpf": "11144477735", "numero": 8}
    r = client.post("/api/v1/contas", headers=h, json=corpo2)
    assert r.status_code == 401 and r.json()["codigo"] == "TOKEN_JA_USADO"


def test_operacao_sem_pin(client, garcom, expediente):
    r = client.post("/api/v1/contas", headers=garcom, json={"cpf": "52998224725", "nome": "Ana", "celular": "86999990000", "numero": 7})
    assert r.status_code == 401 and r.json()["codigo"] == "PIN_NECESSARIO"


def test_elevacao_exige_admin_e_motivo(client, garcom):
    r = client.post(
        "/api/v1/auth/elevar",
        headers=garcom,
        json={"identificador": GARCOM[0], "senha": GARCOM[1], "motivo": "motivo suficiente", "acao": "estornar"},
    )
    assert r.status_code == 401 and r.json()["codigo"] == "ADMIN_INVALIDO"
    r = client.post(
        "/api/v1/auth/elevar", headers=garcom, json={"identificador": ADMIN[0], "senha": ADMIN[1], "motivo": "curto", "acao": "estornar"}
    )
    assert r.status_code == 422
    r = client.post(
        "/api/v1/auth/elevar",
        headers=garcom,
        json={"identificador": ADMIN[0], "senha": ADMIN[1], "motivo": "Item lançado errado", "acao": "estornar"},
    )
    assert r.status_code == 200 and r.json()["operador"]["perfil"] == "ADMIN"


def test_balcao_obtem_pin_para_entregar(client, balcao):
    assert token_pin(client, balcao, BALCAO, "entregar")
