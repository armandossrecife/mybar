from enum import StrEnum


class Perfil(StrEnum):
    ADMIN = "ADMIN"
    GARCOM = "GARCOM"
    COZINHA = "COZINHA"
    BALCAO = "BALCAO"


class StatusConta(StrEnum):
    ABERTA = "ABERTA"
    FECHADA = "FECHADA"
    CANCELADA = "CANCELADA"


class StatusPedido(StrEnum):
    SOLICITADO = "SOLICITADO"
    EM_PREPARO = "EM_PREPARO"
    PRONTO = "PRONTO"
    ENTREGUE = "ENTREGUE"
    ESTORNADO = "ESTORNADO"


class FormaPagamento(StrEnum):
    PIX = "PIX"
    CREDITO = "CREDITO"
    DEBITO = "DEBITO"
    DINHEIRO = "DINHEIRO"


class StatusExpediente(StrEnum):
    ABERTO = "ABERTO"
    ENCERRADO = "ENCERRADO"


# Ações que exigem token de operação (SF01) e os perfis que podem executá-las.
ACOES_OPERACAO: dict[str, set[Perfil]] = {
    "abrir_conta": {Perfil.GARCOM, Perfil.ADMIN},
    "alterar_conta": {Perfil.GARCOM, Perfil.ADMIN},
    "cancelar_conta": {Perfil.GARCOM, Perfil.ADMIN},
    "lancar": {Perfil.GARCOM, Perfil.ADMIN},
    "pagar": {Perfil.GARCOM, Perfil.ADMIN},
    "dispensar_taxa": {Perfil.GARCOM, Perfil.ADMIN},
    "fechar": {Perfil.GARCOM, Perfil.ADMIN},
    "entregar": {Perfil.BALCAO, Perfil.ADMIN},
}

# Ações que exigem token de elevação de Administrador (SF02, RN06).
ACOES_ELEVACAO = {"estornar", "excluir_pagamento", "cortesia"}
