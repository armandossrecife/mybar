"""Hash de senha/PIN (Argon2id) e emissão/validação de JWT (ADR-06, ADR-07)."""

import hashlib
import secrets
import uuid
from datetime import timedelta

import jwt
from pwdlib import PasswordHash
from pwdlib.hashers.argon2 import Argon2Hasher

from app.core.clock import agora
from app.core.config import get_settings
from app.domain.exceptions import ErroAutenticacao

_hasher = PasswordHash((Argon2Hasher(),))

TYP_ACCESS, TYP_OPERACAO, TYP_ELEVACAO = "access", "op", "elev"


def gerar_hash(segredo: str) -> str:
    return _hasher.hash(segredo)


def verificar_hash(segredo: str, hash_: str) -> tuple[bool, str | None]:
    """Devolve (confere, novo_hash). novo_hash vem preenchido quando os parâmetros do Argon2 mudaram."""
    try:
        return _hasher.verify_and_update(segredo, hash_)
    except Exception:  # hash corrompido ou de outro algoritmo
        return False, None


def criar_jwt(sub: int, typ: str, ttl_s: int, **claims) -> tuple[str, str]:
    s = get_settings()
    jti = str(uuid.uuid4())
    t = agora()
    payload = {"sub": str(sub), "typ": typ, "iat": t, "exp": t + timedelta(seconds=ttl_s), "jti": jti, **claims}
    return jwt.encode(payload, s.jwt_secret, algorithm=s.jwt_algorithm), jti


def decodificar_jwt(token: str, typ: str) -> dict:
    s = get_settings()
    try:
        dados = jwt.decode(token, s.jwt_secret, algorithms=[s.jwt_algorithm], options={"require": ["exp", "iat", "sub", "typ", "jti"]})
    except jwt.ExpiredSignatureError:
        raise ErroAutenticacao("TOKEN_EXPIRADO", "Token expirado.") from None
    except jwt.PyJWTError:
        raise ErroAutenticacao("TOKEN_INVALIDO", "Token inválido.") from None
    if dados.get("typ") != typ:
        raise ErroAutenticacao("TOKEN_TIPO_INVALIDO", "Tipo de token inválido para esta operação.")
    return dados


def novo_token_opaco() -> tuple[str, str]:
    bruto = secrets.token_urlsafe(32)
    return bruto, hash_token(bruto)


def hash_token(bruto: str) -> str:
    return hashlib.sha256(bruto.encode()).hexdigest()
