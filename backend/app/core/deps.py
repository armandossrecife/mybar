"""Dependências de autenticação e autorização usadas pelas rotas (RBAC no servidor, RNF-09)."""

from dataclasses import dataclass
from datetime import UTC, datetime

from fastapi import Depends, Header
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import TYP_ACCESS, TYP_ELEVACAO, TYP_OPERACAO, decodificar_jwt
from app.domain.enums import ACOES_OPERACAO, Perfil
from app.domain.exceptions import ErroAcesso, ErroAutenticacao
from app.models import TokenOperacaoUsado, Usuario

_bearer = HTTPBearer(auto_error=False)


def usuario_atual(cred: HTTPAuthorizationCredentials | None = Depends(_bearer), db: Session = Depends(get_db)) -> Usuario:
    if cred is None:
        raise ErroAutenticacao("NAO_AUTENTICADO", "Faça login para continuar.")
    dados = decodificar_jwt(cred.credentials, TYP_ACCESS)
    usuario = db.get(Usuario, int(dados["sub"]))
    if usuario is None or not usuario.ativo:
        raise ErroAutenticacao("USUARIO_INATIVO", "Usuário inexistente ou inativo.")
    return usuario


def exigir_perfil(*perfis: Perfil):
    permitidos = set(perfis)

    def dep(usuario: Usuario = Depends(usuario_atual)) -> Usuario:
        if usuario.perfil not in permitidos:
            raise ErroAcesso("PERFIL_NAO_AUTORIZADO", "Seu perfil não pode executar esta operação.")
        return usuario

    dep.perfis = permitidos  # usado pelo teste de arquitetura
    return dep


def _consumir_jti(db: Session, dados: dict) -> None:
    """Uso único: grava o jti. Se a operação falhar, o rollback libera o token para nova tentativa."""
    if db.get(TokenOperacaoUsado, dados["jti"]) is not None:
        raise ErroAutenticacao("TOKEN_JA_USADO", "Este código de autorização já foi usado.")
    db.add(TokenOperacaoUsado(jti=dados["jti"], expira_em=datetime.fromtimestamp(dados["exp"], UTC)))
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise ErroAutenticacao("TOKEN_JA_USADO", "Este código de autorização já foi usado.") from None


def exigir_operacao(acao: str):
    """SF01: o cabeçalho X-Operation-Token identifica quem executa a operação (obtido com PIN)."""
    assert acao in ACOES_OPERACAO, acao

    def dep(x_operation_token: str | None = Header(default=None), db: Session = Depends(get_db)) -> Usuario:
        if not x_operation_token:
            raise ErroAutenticacao("PIN_NECESSARIO", "Confirme a operação com seu PIN.")
        dados = decodificar_jwt(x_operation_token, TYP_OPERACAO)
        if dados.get("acao") != acao:
            raise ErroAutenticacao("TOKEN_ACAO_DIFERENTE", "O PIN foi confirmado para outra operação.")
        operador = db.get(Usuario, int(dados["sub"]))
        if operador is None or not operador.ativo or operador.perfil not in ACOES_OPERACAO[acao]:
            raise ErroAcesso("OPERADOR_NAO_AUTORIZADO", "Este usuário não pode executar a operação.")
        _consumir_jti(db, dados)
        return operador

    return dep


@dataclass
class Elevacao:
    administrador: Usuario
    motivo: str


def _validar_elevacao(token: str, acao: str, db: Session) -> Elevacao:
    dados = decodificar_jwt(token, TYP_ELEVACAO)
    if dados.get("acao") != acao:
        raise ErroAutenticacao("TOKEN_ACAO_DIFERENTE", "A autorização foi concedida para outra operação.")
    admin = db.get(Usuario, int(dados["sub"]))
    if admin is None or not admin.ativo or admin.perfil != Perfil.ADMIN:
        raise ErroAcesso("AUTORIZADOR_INVALIDO", "Autorizador inválido.")
    _consumir_jti(db, dados)
    return Elevacao(admin, dados["motivo"])


def exigir_elevacao(acao: str):
    """SF02: X-Elevation-Token emitido por /auth/elevar com usuário e senha de Administrador (RN06)."""

    def dep(x_elevation_token: str | None = Header(default=None), db: Session = Depends(get_db)) -> Elevacao:
        if not x_elevation_token:
            raise ErroAcesso("AUTORIZACAO_ADMIN_NECESSARIA", "Esta operação precisa da autorização de um Administrador.")
        return _validar_elevacao(x_elevation_token, acao, db)

    return dep


def elevacao_opcional(acao: str):
    def dep(x_elevation_token: str | None = Header(default=None), db: Session = Depends(get_db)) -> Elevacao | None:
        return _validar_elevacao(x_elevation_token, acao, db) if x_elevation_token else None

    return dep


QUALQUER = tuple(Perfil)
GARCOM_ADMIN = (Perfil.GARCOM, Perfil.ADMIN)
