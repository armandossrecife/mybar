"""Autenticação: login, refresh rotativo, logout, PIN (SF01) e elevação de Administrador (SF02)."""

import uuid
from dataclasses import dataclass
from datetime import timedelta

from sqlalchemy.orm import Session

from app.core.clock import agora
from app.core.config import get_settings
from app.core.security import TYP_ACCESS, TYP_ELEVACAO, TYP_OPERACAO, criar_jwt, hash_token, novo_token_opaco, verificar_hash
from app.domain.enums import ACOES_ELEVACAO, ACOES_OPERACAO, Perfil
from app.domain.exceptions import ErroAcesso, ErroAutenticacao, ErroBloqueio, ErroValidacao
from app.models import RefreshToken, Usuario
from app.repositories.usuarios import RefreshRepositorio, UsuarioRepositorio
from app.services.auditoria import AuditoriaService

MAX_FALHAS = 5
BLOQUEIO = timedelta(minutes=15)
CREDENCIAIS_INVALIDAS = ("CREDENCIAIS_INVALIDAS", "Usuário ou senha inválidos.")


@dataclass
class Sessao:
    usuario: Usuario
    access_token: str
    refresh_token: str
    expira_em_s: int


class AuthService:
    def __init__(self, db: Session):
        self.db = db
        self.usuarios = UsuarioRepositorio(db)
        self.refreshs = RefreshRepositorio(db)
        self.auditoria = AuditoriaService(db)
        self.cfg = get_settings()

    # ------------------------------------------------------------- login
    def login(self, identificador: str, senha: str, user_agent: str | None) -> Sessao:
        u = self.usuarios.por_identificador(identificador)
        if u is None or not u.ativo:
            self.auditoria.registrar("login_falhou", "usuario", None, None)
            self.db.commit()
            raise ErroAutenticacao(*CREDENCIAIS_INVALIDAS)
        self._verificar_segredo(u, senha, campo="senha")
        sessao = self._nova_sessao(u, familia=str(uuid.uuid4()), user_agent=user_agent)
        self.auditoria.registrar("login", "usuario", u.id, u.id)
        self.db.commit()
        return sessao

    def _verificar_segredo(self, u: Usuario, segredo: str, campo: str) -> None:
        """Verifica senha ou PIN com bloqueio de 15 min após 5 falhas seguidas (RN15)."""
        bloq_attr, falhas_attr, hash_attr = (
            ("senha_bloqueada_ate", "falhas_senha", "senha_hash") if campo == "senha" else ("pin_bloqueado_ate", "falhas_pin", "pin_hash")
        )
        bloqueado_ate = getattr(u, bloq_attr)
        if bloqueado_ate and bloqueado_ate > agora():
            raise ErroBloqueio(
                "CREDENCIAL_BLOQUEADA",
                "Acesso bloqueado por tentativas erradas. Tente mais tarde.",
                bloqueado_ate=bloqueado_ate.isoformat(),
            )
        ok, novo_hash = verificar_hash(segredo, getattr(u, hash_attr))
        if not ok:
            falhas = getattr(u, falhas_attr) + 1
            if falhas >= MAX_FALHAS:
                setattr(u, bloq_attr, agora() + BLOQUEIO)
                falhas = 0
                self.auditoria.registrar(f"{campo}_bloqueado", "usuario", u.id, u.id)
            setattr(u, falhas_attr, falhas)
            self.auditoria.registrar(f"{campo}_incorreto", "usuario", u.id, u.id)
            self.db.commit()
            if campo == "senha":
                raise ErroAutenticacao(*CREDENCIAIS_INVALIDAS)
            raise ErroAutenticacao("PIN_INVALIDO", "Código ou PIN inválido.")
        setattr(u, falhas_attr, 0)
        setattr(u, bloq_attr, None)
        if novo_hash:
            setattr(u, hash_attr, novo_hash)

    def _nova_sessao(self, u: Usuario, familia: str, user_agent: str | None) -> Sessao:
        ttl = self.cfg.access_ttl_min * 60
        access, _ = criar_jwt(u.id, TYP_ACCESS, ttl, perfil=u.perfil.value)
        bruto, h = novo_token_opaco()
        self.refreshs.adicionar(
            RefreshToken(
                usuario_id=u.id,
                familia=familia,
                token_hash=h,
                user_agent=user_agent,
                expira_em=agora() + timedelta(hours=self.cfg.refresh_ttl_h),
            )
        )
        return Sessao(u, access, bruto, ttl)

    # ------------------------------------------------------------- refresh (rotativo, ADR-06)
    def renovar(self, refresh_bruto: str | None, user_agent: str | None) -> Sessao:
        if not refresh_bruto:
            raise ErroAutenticacao("SESSAO_AUSENTE", "Sessão não encontrada. Faça login.")
        rt = self.refreshs.por_hash(hash_token(refresh_bruto))
        if rt is None or rt.revogado_em is not None or rt.expira_em <= agora():
            raise ErroAutenticacao("SESSAO_EXPIRADA", "Sessão expirada. Faça login novamente.")
        if rt.substituido_em is not None:
            # Reutilização: tolerada por alguns segundos (abas renovando juntas); depois, revoga a família.
            if agora() - rt.substituido_em > timedelta(seconds=self.cfg.refresh_grace_s):
                self.refreshs.revogar_familia(rt.familia)
                self.auditoria.registrar("refresh_reutilizado", "usuario", rt.usuario_id, rt.usuario_id)
                self.db.commit()
                raise ErroAutenticacao("SESSAO_REVOGADA", "Sessão encerrada por segurança. Faça login novamente.")
        u = self.usuarios.obter(rt.usuario_id)
        if u is None or not u.ativo:
            raise ErroAutenticacao("USUARIO_INATIVO", "Usuário inativo.")
        if rt.substituido_em is None:
            rt.substituido_em = agora()
        sessao = self._nova_sessao(u, rt.familia, user_agent)
        self.db.commit()
        return sessao

    def logout(self, refresh_bruto: str | None, usuario: Usuario) -> None:
        if refresh_bruto:
            rt = self.refreshs.por_hash(hash_token(refresh_bruto))
            if rt is not None and rt.usuario_id == usuario.id:
                self.refreshs.revogar_familia(rt.familia)
        self.auditoria.registrar("logout", "usuario", usuario.id, usuario.id)
        self.db.commit()

    # ------------------------------------------------------------- SF01 e SF02
    def token_operacao(self, codigo: int, pin: str, acao: str) -> tuple[str, Usuario]:
        if acao not in ACOES_OPERACAO:
            raise ErroValidacao("ACAO_DESCONHECIDA", f"Ação '{acao}' não exige PIN.")
        u = self.usuarios.por_codigo(codigo)
        if u is None or not u.ativo:
            raise ErroAutenticacao("PIN_INVALIDO", "Código ou PIN inválido.")
        self._verificar_segredo(u, pin, campo="pin")
        if u.perfil not in ACOES_OPERACAO[acao]:
            self.db.commit()
            raise ErroAcesso("OPERADOR_NAO_AUTORIZADO", "Seu perfil não pode executar esta operação.")
        token, _ = criar_jwt(u.id, TYP_OPERACAO, self.cfg.op_token_ttl_s, acao=acao)
        self.db.commit()
        return token, u

    def token_elevacao(self, identificador: str, senha: str, motivo: str, acao: str) -> tuple[str, Usuario]:
        if acao not in ACOES_ELEVACAO:
            raise ErroValidacao("ACAO_DESCONHECIDA", f"Ação '{acao}' não exige autorização de Administrador.")
        motivo = motivo.strip()
        if len(motivo) < 10:
            raise ErroValidacao("RN06_MOTIVO_CURTO", "Informe um motivo com pelo menos 10 caracteres.")
        u = self.usuarios.por_identificador(identificador)
        if u is None or not u.ativo or u.perfil != Perfil.ADMIN:
            raise ErroAutenticacao("ADMIN_INVALIDO", "Credenciais de Administrador inválidas.")
        self._verificar_segredo(u, senha, campo="senha")
        token, _ = criar_jwt(u.id, TYP_ELEVACAO, self.cfg.op_token_ttl_s, acao=acao, motivo=motivo)
        self.db.commit()
        return token, u
