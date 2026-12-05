"""Exceções de domínio. Cada uma carrega um código estável (ex.: RN01_CPF_COM_CONTA_ABERTA)
que vira resposta application/problem+json no handler da API (ADR-09)."""


class ErroDominio(Exception):
    status = 409

    def __init__(self, codigo: str, mensagem: str, **extras):
        super().__init__(mensagem)
        self.codigo = codigo
        self.mensagem = mensagem
        self.extras = extras


class ErroNaoEncontrado(ErroDominio):
    status = 404


class ErroAcesso(ErroDominio):
    status = 403


class ErroAutenticacao(ErroDominio):
    status = 401


class ErroValidacao(ErroDominio):
    status = 422


class ErroBloqueio(ErroDominio):
    status = 429
