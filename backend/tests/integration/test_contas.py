"""UC01 — Manter Contas (RF-01 a RF-05, RF-09)."""

from tests.conftest import GARCOM, com_elevacao, com_pin


def test_abrir_conta_lanca_ingresso_padrao(abrir_conta):
    c = abrir_conta(numero=120)
    assert c["status"] == "ABERTA" and c["numero"] == 120
    assert c["cpf_mascarado"].startswith("***.") and c["cpf_mascarado"].endswith("-**")
    assert len(c["lancamentos"]) == 1
    ingresso = c["lancamentos"][0]
    assert ingresso["descricao"] == "Ingresso — Inteira" and ingresso["total_centavos"] == 5000
    assert ingresso["status"] == "ENTREGUE" and c["total_centavos"] == 5000  # tipo Ingresso tem taxa 0%


def test_rn13_sem_expediente_nao_abre_conta(client, garcom):
    r = client.post(
        "/api/v1/contas",
        headers=com_pin(client, garcom, GARCOM, "abrir_conta"),
        json={"cpf": "52998224725", "nome": "Ana", "celular": "86999990000", "numero": 7},
    )
    assert r.status_code == 409 and r.json()["codigo"] == "RN13_EXPEDIENTE_FECHADO"


def test_rn01_cliente_com_conta_aberta(client, garcom, abrir_conta):
    c = abrir_conta(cpf="52998224725")
    r = client.post(
        "/api/v1/contas",
        headers=com_pin(client, garcom, GARCOM, "abrir_conta"),
        json={"cpf": "529.982.247-25", "nome": "Outro", "celular": "86999990000", "numero": 999},
    )
    assert r.status_code == 409
    assert r.json()["codigo"] == "RN01_CPF_COM_CONTA_ABERTA" and r.json()["conta_id"] == c["id"]


def test_rn02_comanda_em_uso(client, garcom, abrir_conta):
    abrir_conta(numero=50)
    r = client.post(
        "/api/v1/contas",
        headers=com_pin(client, garcom, GARCOM, "abrir_conta"),
        json={"cpf": "11144477735", "nome": "Ana", "celular": "86999990000", "numero": 50},
    )
    assert r.status_code == 409 and r.json()["codigo"] == "RN02_COMANDA_EM_USO"


def test_validacoes_de_entrada(client, garcom, expediente):
    h = com_pin(client, garcom, GARCOM, "abrir_conta")
    r = client.post("/api/v1/contas", headers=h, json={"cpf": "12345678900", "nome": "Ana", "celular": "86999990000", "numero": 7})
    assert r.status_code == 422 and r.json()["codigo"] == "CPF_INVALIDO"
    r = client.post("/api/v1/contas", headers=h, json={"cpf": "52998224725", "nome": "Ana", "celular": "123", "numero": 7})
    assert r.status_code == 422 and r.json()["erros"][0]["campo"] == "celular"


def test_cliente_existente_e_reaproveitado(client, garcom, abrir_conta):
    abrir_conta(cpf="52998224725", nome="Kelson Aires")
    r = client.get("/api/v1/clientes/529.982.247-25", headers=garcom)
    assert r.status_code == 200 and r.json()["nome"] == "Kelson Aires"
    assert client.get("/api/v1/clientes/11144477735", headers=garcom).status_code == 404


def test_cortesia_exige_admin(client, garcom, admin, abrir_conta):
    cortesia = next(c for c in client.get("/api/v1/categorias-ingresso", headers=admin).json() if c["nome"] == "Cortesia")
    corpo = {"cpf": "52998224725", "nome": "Ana", "celular": "86999990000", "numero": 7, "categoria_ingresso_id": cortesia["id"]}
    r = client.post("/api/v1/contas", headers=com_pin(client, garcom, GARCOM, "abrir_conta"), json=corpo)
    assert r.status_code == 409 and r.json()["codigo"] == "RN06_CORTESIA_EXIGE_ADMIN"
    c = abrir_conta(categoria_id=cortesia["id"], headers_extra=com_elevacao(client, garcom, "cortesia", "Convidado da casa hoje"))
    assert c["total_centavos"] == 0


def test_pesquisa_por_nome_e_situacao(client, garcom, abrir_conta):
    abrir_conta(nome="Maria Alice")
    abrir_conta(nome="João Limão")
    r = client.get("/api/v1/contas", headers=garcom, params={"nome": "ali", "status": "ABERTA"})
    assert r.status_code == 200 and r.json()["total"] == 1 and r.json()["itens"][0]["cliente_nome"] == "Maria Alice"


def test_rn04_trocar_comanda_so_sem_consumo(client, garcom, abrir_conta, lancar):
    c = abrir_conta(numero=10)
    r = client.patch(
        f"/api/v1/contas/{c['id']}", headers=com_pin(client, garcom, GARCOM, "alterar_conta"), json={"numero": 11, "versao": c["versao"]}
    )
    assert r.status_code == 200 and r.json()["numero"] == 11
    lancar(c["id"], [(1001, 1)])
    r = client.patch(f"/api/v1/contas/{c['id']}", headers=com_pin(client, garcom, GARCOM, "alterar_conta"), json={"numero": 12})
    assert r.status_code == 409 and r.json()["codigo"] == "RN04_COMANDA_COM_LANCAMENTOS"


def test_conflito_de_versao(client, garcom, abrir_conta):
    c = abrir_conta()
    r = client.patch(
        f"/api/v1/contas/{c['id']}",
        headers=com_pin(client, garcom, GARCOM, "alterar_conta"),
        json={"nome": "Novo Nome", "versao": c["versao"] - 1},
    )
    assert r.status_code == 409 and r.json()["codigo"] == "CONFLITO_VERSAO"


def test_rn03_cancelar_conta(client, garcom, abrir_conta, lancar):
    c = abrir_conta()
    r = client.post(
        f"/api/v1/contas/{c['id']}/cancelar",
        headers=com_pin(client, garcom, GARCOM, "cancelar_conta"),
        json={"motivo": "Cliente desistiu na entrada"},
    )
    assert r.status_code == 200 and r.json()["status"] == "CANCELADA"
    assert r.json()["lancamentos"][0]["status"] == "ESTORNADO" and r.json()["total_centavos"] == 0

    c2 = abrir_conta()
    lancar(c2["id"], [(1001, 1)])
    r = client.post(
        f"/api/v1/contas/{c2['id']}/cancelar",
        headers=com_pin(client, garcom, GARCOM, "cancelar_conta"),
        json={"motivo": "Cliente desistiu na entrada"},
    )
    assert r.status_code == 409 and r.json()["codigo"] == "RN03_CONTA_COM_LANCAMENTOS"


def test_comanda_liberada_apos_cancelamento(client, garcom, abrir_conta):
    c = abrir_conta(numero=77)
    client.post(
        f"/api/v1/contas/{c['id']}/cancelar",
        headers=com_pin(client, garcom, GARCOM, "cancelar_conta"),
        json={"motivo": "Cliente desistiu na entrada"},
    )
    assert abrir_conta(numero=77)["numero"] == 77  # RN02: número reutilizável
