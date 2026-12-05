"""Fluxo completo: lançamento → cozinha/balcão → entrega → fechamento → relatório (UC02–UC05, UC10)."""

from datetime import date, timedelta

from tests.conftest import BALCAO, GARCOM, com_elevacao, com_pin

HOJE = date.today()


def _ids(conta, descricao):
    return [x["id"] for x in conta["lancamentos"] if x["descricao"].startswith(descricao)]


def test_rn05_preco_congelado(client, admin, abrir_conta, lancar):
    c = abrir_conta()
    item = client.get("/api/v1/itens", headers=admin, params={"codigo": 1001}).json()["itens"][0]
    lancar(c["id"], [(1001, 1)])
    client.patch(f"/api/v1/itens/{item['id']}", headers=admin, json={"preco_centavos": 999})
    conta = client.get(f"/api/v1/contas/{c['id']}", headers=admin).json()
    assert conta["lancamentos"][-1]["preco_unit_centavos"] == 600


def test_item_inativo_nao_pode_ser_lancado(client, garcom, admin, abrir_conta):
    c = abrir_conta()
    item = client.get("/api/v1/itens", headers=admin, params={"codigo": 1002}).json()["itens"][0]
    client.patch(f"/api/v1/itens/{item['id']}", headers=admin, json={"ativo": False})
    r = client.post(
        f"/api/v1/contas/{c['id']}/lancamentos",
        headers=com_pin(client, garcom, GARCOM, "lancar"),
        json={"itens": [{"codigo": 1001, "quantidade": 1}, {"codigo": 1002, "quantidade": 1}]},
    )
    assert r.status_code == 422 and r.json()["codigo"] == "ITEM_INDISPONIVEL"
    conta = client.get(f"/api/v1/contas/{c['id']}", headers=garcom).json()
    assert len(conta["lancamentos"]) == 1  # pedido atômico: nada foi gravado


def test_rn11_fluxo_cozinha_e_balcao(client, garcom, cozinha, balcao, abrir_conta, lancar):
    c = abrir_conta(numero=34)
    conta = lancar(c["id"], [(2001, 1), (1005, 1)])  # batata (cozinha) e caipirinha (bar)
    batata, caipi = _ids(conta, "Batata")[0], _ids(conta, "Caipirinha")[0]

    fila = client.get("/api/v1/producao/cozinha", headers=cozinha).json()
    assert [x["id"] for x in fila["itens"]] == [batata] and fila["itens"][0]["numero_comanda"] == 34
    bal = client.get("/api/v1/producao/balcao", headers=balcao).json()
    assert [x["id"] for x in bal["preparar_no_bar"]] == [caipi] and bal["prontos_cozinha"] == []

    assert client.post(f"/api/v1/lancamentos/{caipi}/iniciar", headers=cozinha).status_code == 403  # item do bar
    assert client.post(f"/api/v1/lancamentos/{batata}/iniciar", headers=cozinha).json()["status"] == "EM_PREPARO"
    assert client.post(f"/api/v1/lancamentos/{batata}/pronto", headers=cozinha).json()["status"] == "PRONTO"
    assert client.post(f"/api/v1/lancamentos/{caipi}/iniciar", headers=balcao).json()["status"] == "EM_PREPARO"
    assert client.get("/api/v1/producao/cozinha", headers=cozinha).json()["itens"] == []

    bal = client.get("/api/v1/producao/balcao", headers=balcao).json()
    assert [x["id"] for x in bal["prontos_cozinha"]] == [batata]
    r = client.post(
        "/api/v1/producao/entregas",
        headers=com_pin(client, balcao, BALCAO, "entregar"),
        json={"lancamentos": [batata, caipi], "garcom_codigo": 10},
    )
    assert r.status_code == 200 and {x["status"] for x in r.json()} == {"ENTREGUE"}
    bal = client.get("/api/v1/producao/balcao", headers=balcao).json()
    assert bal["preparar_no_bar"] == [] and bal["prontos_cozinha"] == []


def test_fila_incremental_desde(client, cozinha, abrir_conta, lancar):
    c = abrir_conta()
    carimbo = client.get("/api/v1/producao/cozinha", headers=cozinha).json()["carimbo"]
    conta = lancar(c["id"], [(2002, 1)])
    novos = client.get("/api/v1/producao/cozinha", headers=cozinha, params={"desde": carimbo}).json()["itens"]
    assert [x["id"] for x in novos] == _ids(conta, "Filé")


def test_entrega_exige_item_pronto_e_garcom_valido(client, balcao, abrir_conta, lancar):
    c = abrir_conta()
    batata = _ids(lancar(c["id"], [(2001, 1)]), "Batata")[0]
    r = client.post(
        "/api/v1/producao/entregas",
        headers=com_pin(client, balcao, BALCAO, "entregar"),
        json={"lancamentos": [batata], "garcom_codigo": 10},
    )
    assert r.status_code == 409 and r.json()["codigo"] == "RN11_TRANSICAO_INVALIDA"
    r = client.post(
        "/api/v1/producao/entregas",
        headers=com_pin(client, balcao, BALCAO, "entregar"),
        json={"lancamentos": [batata], "garcom_codigo": 20},
    )
    assert r.status_code == 422 and r.json()["codigo"] == "GARCOM_INVALIDO"


def test_estorno_exige_administrador(client, garcom, cozinha, abrir_conta, lancar):
    c = abrir_conta()
    batata = _ids(lancar(c["id"], [(2001, 1)]), "Batata")[0]
    r = client.post(f"/api/v1/lancamentos/{batata}/estornar", headers=garcom)
    assert r.status_code == 403 and r.json()["codigo"] == "AUTORIZACAO_ADMIN_NECESSARIA"
    r = client.post(f"/api/v1/lancamentos/{batata}/estornar", headers=com_elevacao(client, garcom, "estornar"))
    assert r.status_code == 200 and r.json()["status"] == "ESTORNADO"
    assert r.json()["motivo_estorno"] == "Item lançado na conta errada"
    assert client.get("/api/v1/producao/cozinha", headers=cozinha).json()["itens"] == []
    conta = client.get(f"/api/v1/contas/{c['id']}", headers=garcom).json()
    assert conta["total_centavos"] == 5000


def test_fechamento_exemplo_da_ers(client, garcom, abrir_conta, lancar):
    """RN08/RN10 com o exemplo da ERS: total R$ 110,40 pago em três formas."""
    c = abrir_conta()
    conta = lancar(c["id"], [(1001, 2), (1003, 1), (1002, 1), (2001, 1)])
    assert (conta["subtotal_centavos"], conta["taxa_servico_centavos"], conta["total_centavos"]) == (10400, 640, 11040)

    def pagar(forma, valor, recebido=None):
        corpo = {"forma": forma, "valor_centavos": valor} | ({"recebido_centavos": recebido} if recebido else {})
        return client.post(f"/api/v1/contas/{c['id']}/pagamentos", headers=com_pin(client, garcom, GARCOM, "pagar"), json=corpo)

    r = pagar("DINHEIRO", 5000, 6000)
    assert r.status_code == 201 and r.json()["troco_centavos"] == 1000
    assert pagar("PIX", 2040).status_code == 201
    r = pagar("CREDITO", 5000)
    assert r.status_code == 409 and r.json()["codigo"] == "RN10_VALOR_MAIOR_QUE_SALDO"
    r = client.post(f"/api/v1/contas/{c['id']}/fechar", headers=com_pin(client, garcom, GARCOM, "fechar"))
    assert r.status_code == 409 and r.json()["codigo"] == "RN10_SALDO_DIFERENTE_DE_ZERO"
    assert pagar("CREDITO", 4000).json()["conta"]["saldo_centavos"] == 0

    r = client.post(f"/api/v1/contas/{c['id']}/fechar", headers=com_pin(client, garcom, GARCOM, "fechar"))
    assert r.status_code == 409 and r.json()["codigo"] == "ITENS_NAO_ENTREGUES"
    r = client.post(
        f"/api/v1/contas/{c['id']}/fechar", headers=com_pin(client, garcom, GARCOM, "fechar"), json={"confirmar_pendentes": True}
    )
    assert r.status_code == 200 and r.json()["status"] == "FECHADA"
    r = client.post(
        f"/api/v1/contas/{c['id']}/lancamentos",
        headers=com_pin(client, garcom, GARCOM, "lancar"),
        json={"itens": [{"codigo": 1001, "quantidade": 1}]},
    )
    assert r.status_code == 409 and r.json()["codigo"] == "CONTA_NAO_ABERTA"


def test_dispensar_taxa_e_excluir_pagamento(client, garcom, abrir_conta, lancar):
    c = abrir_conta()
    lancar(c["id"], [(2002, 1)])  # 60,00 + 15% = 9,00
    r = client.post(
        f"/api/v1/contas/{c['id']}/pagamentos",
        headers=com_pin(client, garcom, GARCOM, "pagar"),
        json={"forma": "PIX", "valor_centavos": 11900},
    )
    pagamento = r.json()["conta"]["pagamentos"][0]["id"]
    r = client.post(f"/api/v1/contas/{c['id']}/taxa-servico/dispensar", headers=com_pin(client, garcom, GARCOM, "dispensar_taxa"))
    assert r.status_code == 409 and r.json()["codigo"] == "PAGO_MAIOR_QUE_TOTAL"
    r = client.post(f"/api/v1/pagamentos/{pagamento}/excluir", headers=com_elevacao(client, garcom, "excluir_pagamento"))
    assert r.status_code == 200 and r.json()["pago_centavos"] == 0
    r = client.post(f"/api/v1/contas/{c['id']}/taxa-servico/dispensar", headers=com_pin(client, garcom, GARCOM, "dispensar_taxa"))
    assert r.status_code == 200 and r.json()["taxa_servico_centavos"] == 0 and r.json()["total_centavos"] == 11000


def test_relatorio_e_exportacoes(client, garcom, admin, abrir_conta, lancar):
    for forma in ("PIX", "DEBITO"):
        c = abrir_conta()
        lancar(c["id"], [(1004, 2), (3001, 1)])  # 24,00 (10%) + 24,00 (10%) → taxa 4,80
        client.post(
            f"/api/v1/contas/{c['id']}/pagamentos",
            headers=com_pin(client, garcom, GARCOM, "pagar"),
            json={"forma": forma, "valor_centavos": 10280},
        )
        assert (
            client.post(
                f"/api/v1/contas/{c['id']}/fechar", headers=com_pin(client, garcom, GARCOM, "fechar"), json={"confirmar_pendentes": True}
            ).status_code
            == 200
        )
    params = {"inicio": (HOJE - timedelta(days=1)).isoformat(), "fim": (HOJE + timedelta(days=1)).isoformat()}
    r = client.get("/api/v1/relatorios/contas", headers=admin, params=params).json()
    assert r["contas_fechadas"] == 2 and r["faturamento_centavos"] == 20560 and r["ticket_medio_centavos"] == 10280
    assert r["taxa_servico_centavos"] == 960
    assert sum(x["valor_centavos"] for x in r["por_tipo"]) + r["taxa_servico_centavos"] == r["faturamento_centavos"]
    assert sum(x["valor_centavos"] for x in r["por_forma"]) == r["faturamento_centavos"]

    csv = client.get("/api/v1/relatorios/contas.csv", headers=admin, params=params)
    assert csv.status_code == 200 and "attachment" in csv.headers["content-disposition"]
    assert "Faturamento total (R$);205,60" in csv.content.decode("utf-8-sig")
    pdf = client.get("/api/v1/relatorios/contas.pdf", headers=admin, params=params)
    assert pdf.status_code == 200 and pdf.content.startswith(b"%PDF")
    arq = client.get(f"/api/v1/arquivos/{pdf.headers['x-arquivo-id']}", headers=admin)
    assert arq.status_code == 200 and arq.content == pdf.content
    assert client.get("/api/v1/relatorios/contas", headers=garcom, params=params).status_code == 403


def test_rn14_encerrar_expediente_com_contas_abertas(client, admin, abrir_conta):
    abrir_conta(numero=42)
    r = client.post("/api/v1/expediente/encerrar", headers=admin)
    assert r.status_code == 409 and r.json()["comandas"] == [42]
