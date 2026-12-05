"""Regras de negócio puras (sem banco nem HTTP). Testadas isoladamente em tests/unit."""

import unicodedata
from collections.abc import Iterable
from typing import Protocol

from app.domain.enums import FormaPagamento, StatusPedido
from app.domain.exceptions import ErroDominio, ErroValidacao


class ItemValorado(Protocol):
    quantidade: int
    preco_unit_centavos: int
    percentual_servico_bp: int
    status: StatusPedido


def ativo(item: ItemValorado) -> bool:
    return item.status != StatusPedido.ESTORNADO


# ------------------------------------------------------------------ valores (RN08)
def subtotal_centavos(itens: Iterable[ItemValorado]) -> int:
    return sum(i.quantidade * i.preco_unit_centavos for i in itens if ativo(i))


def calcular_taxa_centavos(itens: Iterable[ItemValorado]) -> int:
    """RN08: Σ (qtd × preço × percentual) dos itens ativos, arredondado ao centavo (meio para cima) no total.
    Percentual em pontos-base (1000 = 10,00%), preço em centavos: tudo inteiro, sem float."""
    numerador = sum(i.quantidade * i.preco_unit_centavos * i.percentual_servico_bp for i in itens if ativo(i))
    return (numerador + 5_000) // 10_000


def calcular_pagamento(saldo: int, forma: FormaPagamento, valor: int, recebido: int | None) -> int:
    """RN10/RF-12: valida um pagamento e devolve o troco (só em dinheiro)."""
    if valor <= 0:
        raise ErroValidacao("PAGAMENTO_VALOR_INVALIDO", "O valor do pagamento deve ser maior que zero.")
    if valor > saldo:
        raise ErroDominio("RN10_VALOR_MAIOR_QUE_SALDO", f"O valor excede o saldo da conta ({saldo} centavos).", saldo_centavos=saldo)
    if forma != FormaPagamento.DINHEIRO:
        if recebido not in (None, valor):
            raise ErroValidacao("PAGAMENTO_RECEBIDO_SO_DINHEIRO", "Valor recebido só se aplica a pagamento em dinheiro.")
        return 0
    recebido = valor if recebido is None else recebido
    if recebido < valor:
        raise ErroValidacao("PAGAMENTO_RECEBIDO_MENOR", "O valor recebido é menor que o valor do pagamento.")
    return recebido - valor


# ------------------------------------------------------------------ ciclo de vida (RN11)
def transicao(status: StatusPedido, acao: str, preparo_cozinha: bool) -> StatusPedido:
    S = StatusPedido
    if acao == "estornar":
        if status == S.ESTORNADO:
            raise ErroDominio("LANCAMENTO_JA_ESTORNADO", "Este item já foi estornado.")
        return S.ESTORNADO
    if acao == "iniciar" and status == S.SOLICITADO:
        return S.EM_PREPARO
    if acao == "pronto" and preparo_cozinha and status == S.EM_PREPARO:
        return S.PRONTO
    if acao == "entregar":
        if preparo_cozinha and status == S.PRONTO:
            return S.ENTREGUE
        if not preparo_cozinha and status == S.EM_PREPARO:
            return S.ENTREGUE
    raise ErroDominio("RN11_TRANSICAO_INVALIDA", f"Não é possível '{acao}' um item com status {status.value}.", status_atual=status.value)


# ------------------------------------------------------------------ identificação
def somente_digitos(valor: str) -> str:
    return "".join(c for c in valor if c.isdigit())


def cpf_valido(cpf: str) -> bool:
    d = somente_digitos(cpf)
    if len(d) != 11 or d == d[0] * 11:
        return False
    for n in (9, 10):
        soma = sum(int(d[i]) * (n + 1 - i) for i in range(n))
        dv = (soma * 10) % 11 % 10
        if dv != int(d[n]):
            return False
    return True


def mascarar_cpf(cpf: str) -> str:
    return f"***.{cpf[3:6]}.{cpf[6:9]}-**" if len(cpf) == 11 else "***"


# ------------------------------------------------------------------ credenciais (RN15)
SENHAS_COMUNS = {
    "12345678",
    "123456789",
    "1234567890",
    "password",
    "password1",
    "senha123",
    "senha1234",
    "qwerty123",
    "abc12345",
    "abcd1234",
    "11111111",
    "iloveyou1",
    "admin123",
    "admin1234",
    "mudar123",
    "brasil123",
    "a1b2c3d4",
    "123mudar",
    "teste123",
    "q1w2e3r4",
}


def _normalizar(t: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", t.lower()) if unicodedata.category(c) != "Mn")


def problemas_senha(senha: str, nome: str = "", email: str = "") -> list[str]:
    erros = []
    if len(senha) < 8:
        erros.append("mínimo de 8 caracteres")
    if not any(c.isalpha() for c in senha) or not any(c.isdigit() for c in senha):
        erros.append("deve conter letras e números")
    s = _normalizar(senha)
    if s in SENHAS_COMUNS:
        erros.append("senha muito comum")
    partes = [p for p in _normalizar(nome).split() if len(p) >= 4]
    local = _normalizar(email.split("@")[0]) if email else ""
    if local and len(local) >= 4:
        partes.append(local)
    if any(p in s for p in partes):
        erros.append("não pode conter seu nome ou e-mail")
    return erros


def problemas_pin(pin: str) -> list[str]:
    if not pin.isdigit() or not 4 <= len(pin) <= 6:
        return ["o PIN deve ter de 4 a 6 dígitos"]
    seq = "0123456789"
    if len(set(pin)) == 1:
        return ["o PIN não pode ter todos os dígitos iguais"]
    if pin in seq or pin in seq[::-1]:
        return ["o PIN não pode ser uma sequência"]
    return []
