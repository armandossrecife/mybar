"""Cadastros (UC06–UC09), perfis (RBAC) e auditoria (RF-24)."""

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from app.core import database
from tests.conftest import login


@pytest.mark.parametrize(
    "perfil,metodo,rota",
    [
        ("cozinha", "get", "/api/v1/contas"),
        ("balcao", "post", "/api/v1/expediente/abrir"),
        ("garcom", "post", "/api/v1/tipos"),
        ("garcom", "get", "/api/v1/usuarios"),
        ("garcom", "get", "/api/v1/producao/cozinha"),
        ("cozinha", "get", "/api/v1/producao/balcao"),
        ("garcom", "get", "/api/v1/auditoria"),
    ],
)
def test_rbac_perfis(client, request, perfil, metodo, rota):
    headers = request.getfixturevalue(perfil)
    r = client.request(metodo.upper(), rota, headers=headers, json={} if metodo == "post" else None)
    assert r.status_code == 403 and r.json()["codigo"] == "PERFIL_NAO_AUTORIZADO"


def test_tipo_crud_e_rn12(client, admin, abrir_conta, lancar):
    r = client.post(
        "/api/v1/tipos", headers=admin, json={"codigo": 40, "descricao": "Petiscos", "percentual_servico_bp": 1200, "preparo_cozinha": True}
    )
    assert r.status_code == 201
    tipo = r.json()
    assert (
        client.post("/api/v1/tipos", headers=admin, json={"codigo": 40, "descricao": "Outro", "percentual_servico_bp": 0}).status_code
        == 409
    )
    r = client.post(
        "/api/v1/itens", headers=admin, json={"codigo": 4001, "descricao": "Amendoim", "tipo_id": tipo["id"], "preco_centavos": 900}
    )
    assert r.status_code == 201 and r.json()["percentual_servico_bp"] == 1200  # herdado do tipo
    item = r.json()
    assert client.delete(f"/api/v1/tipos/{tipo['id']}", headers=admin).json()["resultado"] == "inativado"
    vazio = client.post("/api/v1/tipos", headers=admin, json={"codigo": 41, "descricao": "Vazio", "percentual_servico_bp": 0}).json()
    assert client.delete(f"/api/v1/tipos/{vazio['id']}", headers=admin).json()["resultado"] == "excluido"

    c = abrir_conta()
    lancar(c["id"], [(1001, 1)])
    refri = client.get("/api/v1/itens", headers=admin, params={"codigo": 1001}).json()["itens"][0]
    assert client.delete(f"/api/v1/itens/{refri['id']}", headers=admin).json()["resultado"] == "inativado"
    assert client.delete(f"/api/v1/itens/{item['id']}", headers=admin).json()["resultado"] == "excluido"


def test_tipo_ingresso_e_protegido(client, admin):
    ingresso = next(t for t in client.get("/api/v1/tipos", headers=admin).json() if t["sistema"])
    assert client.delete(f"/api/v1/tipos/{ingresso['id']}", headers=admin).status_code == 409
    assert client.patch(f"/api/v1/tipos/{ingresso['id']}", headers=admin, json={"ativo": False}).status_code == 409


def test_percentual_fora_da_faixa(client, admin):
    r = client.post("/api/v1/tipos", headers=admin, json={"codigo": 50, "descricao": "X", "percentual_servico_bp": 5000})
    assert r.status_code == 422


def test_categoria_padrao_unica(client, admin):
    cats = client.get("/api/v1/categorias-ingresso", headers=admin).json()
    promo = next(c for c in cats if c["nome"] == "Promocional")
    client.patch(f"/api/v1/categorias-ingresso/{promo['id']}", headers=admin, json={"padrao": True})
    cats = client.get("/api/v1/categorias-ingresso", headers=admin).json()
    assert [c["nome"] for c in cats if c["padrao"]] == ["Promocional"]
    r = client.patch(f"/api/v1/categorias-ingresso/{promo['id']}", headers=admin, json={"padrao": False})
    assert r.status_code == 422 and r.json()["codigo"] == "SEM_CATEGORIA_PADRAO"


def test_usuario_crud_credenciais_e_ultimo_admin(client, admin):
    novo = {"codigo": 11, "nome": "Pedro Neto", "email": "pedro@mybar.local", "perfil": "GARCOM", "senha": "Bandeja2026", "pin": "5173"}
    r = client.post("/api/v1/usuarios", headers=admin, json={**novo, "senha": "pedro2026"})
    assert r.status_code == 422 and r.json()["codigo"] == "RN15_CREDENCIAIS_FRACAS"
    r = client.post("/api/v1/usuarios", headers=admin, json={**novo, "pin": "2468"})
    assert r.status_code == 422 and "PIN já é usado" in r.json()["detail"]
    r = client.post("/api/v1/usuarios", headers=admin, json=novo)
    assert r.status_code == 201
    u = r.json()
    assert login(client, ("11", "Bandeja2026"))
    client.patch(f"/api/v1/usuarios/{u['id']}", headers=admin, json={"ativo": False})
    r = client.post("/api/v1/auth/login", json={"identificador": "11", "senha": "Bandeja2026"})
    assert r.status_code == 401

    eu = client.get("/api/v1/auth/me", headers=admin).json()
    r = client.patch(f"/api/v1/usuarios/{eu['id']}", headers=admin, json={"perfil": "GARCOM"})
    assert r.status_code == 409 and r.json()["codigo"] == "ULTIMO_ADMIN"


def test_redefinir_senha_encerra_sessoes(client, admin):
    h = login(client, ("10", "Atende#2026"))
    alvo = client.get("/api/v1/usuarios", headers=admin, params={"perfil": "GARCOM"}).json()["itens"][0]
    r = client.patch(f"/api/v1/usuarios/{alvo['id']}", headers=admin, json={"nova_senha": "NovaSenha2027"})
    assert r.status_code == 200
    assert client.post("/api/v1/auth/refresh").status_code == 401
    assert h  # o access token atual expira sozinho em até 15 min


def test_auditoria_registra_e_e_imutavel(client, admin, abrir_conta):
    c = abrir_conta()
    r = client.get("/api/v1/auditoria", headers=admin, params={"entidade": "conta", "entidade_id": str(c["id"])})
    acoes = [a["acao"] for a in r.json()["itens"]]
    assert "abrir_conta" in acoes and r.json()["itens"][0]["request_id"]
    with database.engine().connect() as con:
        with pytest.raises(DBAPIError):
            con.execute(text("UPDATE auditoria SET acao = 'adulterado'"))
        con.rollback()
        with pytest.raises(DBAPIError):
            con.execute(text("DELETE FROM auditoria"))


def test_health(client):
    r = client.get("/api/v1/health")
    assert r.status_code == 200 and r.json()["status"] == "ok"
