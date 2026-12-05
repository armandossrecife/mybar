from fastapi import APIRouter, Cookie, Depends, Request, Response
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import get_db
from app.core.deps import QUALQUER, exigir_perfil
from app.core.limiter import limite_auth, limiter
from app.schemas.auth import ElevarEntrada, LoginEntrada, PinEntrada, TokenOperacaoSaida, TokenSaida, UsuarioLogado
from app.services.auth import AuthService, Sessao

router = APIRouter(prefix="/auth", tags=["Autenticação"])
COOKIE = "mybar_refresh"
COOKIE_PATH = "/api/v1/auth"


def _responder(resp: Response, s: Sessao) -> TokenSaida:
    cfg = get_settings()
    resp.set_cookie(
        COOKIE,
        s.refresh_token,
        max_age=cfg.refresh_ttl_h * 3600,
        httponly=True,
        secure=cfg.cookie_secure,
        samesite="strict",
        path=COOKIE_PATH,
    )
    resp.headers["Cache-Control"] = "no-store"
    return TokenSaida(access_token=s.access_token, expira_em_s=s.expira_em_s, usuario=UsuarioLogado.model_validate(s.usuario))


@router.post("/login", response_model=TokenSaida, summary="Login com e-mail/código e senha (RF-22)")
@limiter.limit(limite_auth)
def login(request: Request, response: Response, entrada: LoginEntrada, db: Session = Depends(get_db)):
    s = AuthService(db).login(entrada.identificador, entrada.senha, request.headers.get("user-agent"))
    return _responder(response, s)


@router.post("/refresh", response_model=TokenSaida, summary="Renova o access token com o cookie de refresh")
def refresh(request: Request, response: Response, mybar_refresh: str | None = Cookie(default=None), db: Session = Depends(get_db)):
    s = AuthService(db).renovar(mybar_refresh, request.headers.get("user-agent"))
    return _responder(response, s)


@router.post("/logout", status_code=204, summary="Encerra a sessão")
def logout(
    response: Response,
    mybar_refresh: str | None = Cookie(default=None),
    usuario=Depends(exigir_perfil(*QUALQUER)),
    db: Session = Depends(get_db),
):
    AuthService(db).logout(mybar_refresh, usuario)
    response.delete_cookie(COOKIE, path=COOKIE_PATH)
    response.status_code = 204
    return response


@router.get("/me", response_model=UsuarioLogado, summary="Usuário logado")
def me(usuario=Depends(exigir_perfil(*QUALQUER))):
    return usuario


@router.post("/pin", response_model=TokenOperacaoSaida, summary="Confirma uma operação com código e PIN (SF01)")
@limiter.limit(limite_auth)
def pin(request: Request, entrada: PinEntrada, _=Depends(exigir_perfil(*QUALQUER)), db: Session = Depends(get_db)):
    token, operador = AuthService(db).token_operacao(entrada.codigo, entrada.pin, entrada.acao)
    return TokenOperacaoSaida(token=token, expira_em_s=get_settings().op_token_ttl_s, operador=UsuarioLogado.model_validate(operador))


@router.post("/elevar", response_model=TokenOperacaoSaida, summary="Autorização de Administrador (SF02)")
@limiter.limit(limite_auth)
def elevar(request: Request, entrada: ElevarEntrada, _=Depends(exigir_perfil(*QUALQUER)), db: Session = Depends(get_db)):
    token, admin = AuthService(db).token_elevacao(entrada.identificador, entrada.senha, entrada.motivo, entrada.acao)
    return TokenOperacaoSaida(token=token, expira_em_s=get_settings().op_token_ttl_s, operador=UsuarioLogado.model_validate(admin))
