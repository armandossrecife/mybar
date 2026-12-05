"""Testes das regras de negócio puras (app/domain/regras.py)."""

from dataclasses import dataclass

import pytest

from app.domain import regras
from app.domain.enums import FormaPagamento, StatusPedido
from app.domain.exceptions import ErroDominio, ErroValidacao

S = StatusPedido


@dataclass
class L:
    quantidade: int
    preco_unit_centavos: int
    percentual_servico_bp: int
    status: StatusPedido = S.ENTREGUE


def test_rn08_exemplo_da_ers():
    """ERS 2.0, RN08: subtotal R$ 104,00, taxa R$ 6,40, total R$ 110,40."""
    itens = [L(1, 5000, 0), L(2, 600, 1000), L(1, 1600, 1000), L(1, 600, 1000), L(1, 2000, 1500)]
    assert regras.subtotal_centavos(itens) == 10400
    assert regras.calcular_taxa_centavos(itens) == 640


def test_rn08_ignora_estornados_e_arredonda_meio_para_cima():
    assert regras.calcular_taxa_centavos([L(1, 5, 1000)]) == 1  # 0,5 centavo → 1
    assert regras.calcular_taxa_centavos([L(1, 4, 1000)]) == 0  # 0,4 centavo → 0
    assert regras.calcular_taxa_centavos([L(10, 1000, 1000, S.ESTORNADO)]) == 0
    assert regras.subtotal_centavos([L(10, 1000, 1000, S.ESTORNADO), L(1, 700, 0)]) == 700


def test_pagamento_em_dinheiro_calcula_troco():
    assert regras.calcular_pagamento(4040, FormaPagamento.DINHEIRO, 4040, 5000) == 960
    assert regras.calcular_pagamento(4040, FormaPagamento.PIX, 2000, None) == 0


@pytest.mark.parametrize(
    "saldo,forma,valor,recebido,codigo",
    [
        (1000, FormaPagamento.CREDITO, 1500, None, "RN10_VALOR_MAIOR_QUE_SALDO"),
        (1000, FormaPagamento.DINHEIRO, 1000, 900, "PAGAMENTO_RECEBIDO_MENOR"),
        (1000, FormaPagamento.PIX, 0, None, "PAGAMENTO_VALOR_INVALIDO"),
        (1000, FormaPagamento.DEBITO, 500, 800, "PAGAMENTO_RECEBIDO_SO_DINHEIRO"),
    ],
)
def test_pagamento_invalido(saldo, forma, valor, recebido, codigo):
    with pytest.raises(ErroDominio) as e:
        regras.calcular_pagamento(saldo, forma, valor, recebido)
    assert e.value.codigo == codigo


@pytest.mark.parametrize(
    "status,acao,cozinha,esperado",
    [
        (S.SOLICITADO, "iniciar", True, S.EM_PREPARO),
        (S.EM_PREPARO, "pronto", True, S.PRONTO),
        (S.PRONTO, "entregar", True, S.ENTREGUE),
        (S.SOLICITADO, "iniciar", False, S.EM_PREPARO),
        (S.EM_PREPARO, "entregar", False, S.ENTREGUE),  # itens do bar pulam "Pronto"
        (S.ENTREGUE, "estornar", True, S.ESTORNADO),
    ],
)
def test_rn11_transicoes_validas(status, acao, cozinha, esperado):
    assert regras.transicao(status, acao, cozinha) == esperado


@pytest.mark.parametrize(
    "status,acao,cozinha",
    [
        (S.SOLICITADO, "pronto", True),
        (S.EM_PREPARO, "pronto", False),
        (S.EM_PREPARO, "entregar", True),
        (S.SOLICITADO, "entregar", False),
        (S.ESTORNADO, "estornar", True),
        (S.ENTREGUE, "iniciar", True),
    ],
)
def test_rn11_transicoes_invalidas(status, acao, cozinha):
    with pytest.raises(ErroDominio):
        regras.transicao(status, acao, cozinha)


def test_cpf():
    assert regras.cpf_valido("529.982.247-25")
    assert not regras.cpf_valido("529.982.247-26")
    assert not regras.cpf_valido("111.111.111-11")
    assert regras.mascarar_cpf("52998224725") == "***.982.247-**"


@pytest.mark.parametrize(
    "pin,ok",
    [
        ("2468", True),
        ("907153", True),
        ("1234", False),
        ("4321", False),
        ("1111", False),
        ("12a4", False),
        ("123", False),
        ("1234567", False),
    ],
)
def test_rn15_pin(pin, ok):
    assert (regras.problemas_pin(pin) == []) is ok


def test_rn15_senha():
    assert regras.problemas_senha("Atende#2026", "Garçom Demo", "garcom@mybar.local") == []
    assert "mínimo de 8 caracteres" in regras.problemas_senha("a1b2", "", "")
    assert "deve conter letras e números" in regras.problemas_senha("somenteletras", "", "")
    assert "senha muito comum" in regras.problemas_senha("senha123", "", "")
    assert "não pode conter seu nome ou e-mail" in regras.problemas_senha("joaquim2026", "Joaquim Silva", "")
    assert "não pode conter seu nome ou e-mail" in regras.problemas_senha("Balcao2026", "Balcão Demo", "")


def test_erro_validacao_e_subclasse_de_dominio():
    assert issubclass(ErroValidacao, ErroDominio) and ErroValidacao.status == 422
