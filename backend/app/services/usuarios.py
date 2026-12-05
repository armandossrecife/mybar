"""UC08 — Manter Usuários (RF-19; RN12, RN15, RN16).

Simplificação do protótipo: o Administrador define senha e PIN iniciais (o envio de convite por
e-mail previsto na arquitetura fica para a versão de produção)."""

from sqlalchemy.orm import Session

from app.core.security import gerar_hash, verificar_hash
from app.domain import regras
from app.domain.enums import Perfil
from app.domain.exceptions import ErroDominio, ErroValidacao
from app.models import Usuario
from app.repositories.usuarios import RefreshRepositorio, UsuarioRepositorio
from app.services.auditoria import AuditoriaService

CAMPOS = ("codigo", "nome", "email", "perfil", "ativo")


class UsuarioService:
    def __init__(self, db: Session):
        self.db = db
        self.repo = UsuarioRepositorio(db)
        self.auditoria = AuditoriaService(db)

    def pesquisar(self, nome, perfil, ativo, pagina, tamanho):
        return self.repo.paginar(self.repo.pesquisar(nome, perfil, ativo), pagina, tamanho)

    def criar(self, codigo: int, nome: str, email: str, perfil: Perfil, senha: str, pin: str, admin: Usuario | None) -> Usuario:
        email = email.strip().lower()
        if self.repo.por_codigo(codigo):
            raise ErroDominio("CODIGO_EM_USO", "Já existe um usuário com este código.")
        if self.repo.por_identificador(email):
            raise ErroDominio("EMAIL_EM_USO", "Já existe um usuário com este e-mail.")
        self._validar_credenciais(senha, pin, nome, email, ignorar_id=None)
        u = self.repo.adicionar(
            Usuario(codigo=codigo, nome=nome.strip(), email=email, perfil=perfil, senha_hash=gerar_hash(senha), pin_hash=gerar_hash(pin))
        )
        self.auditoria.registrar(
            "criar_usuario", "usuario", u.id, admin.id if admin else None, depois={c: str(getattr(u, c)) for c in CAMPOS}
        )
        self.db.commit()
        return u

    def alterar(self, usuario_id: int, dados: dict, admin: Usuario) -> Usuario:
        u = self.repo.obter_ou_404(usuario_id)
        antes = {c: str(getattr(u, c)) for c in CAMPOS}
        deixa_de_ser_admin = (
            u.perfil == Perfil.ADMIN and u.ativo and (dados.get("ativo") is False or dados.get("perfil", Perfil.ADMIN) != Perfil.ADMIN)
        )
        if deixa_de_ser_admin and self.repo.contar_admins_ativos() <= 1:
            raise ErroDominio("ULTIMO_ADMIN", "Deve existir sempre pelo menos um Administrador ativo.")
        if "email" in dados:
            dados["email"] = dados["email"].strip().lower()
            outro = self.repo.por_identificador(dados["email"])
            if outro and outro.id != u.id:
                raise ErroDominio("EMAIL_EM_USO", "Já existe um usuário com este e-mail.")
        nova_senha, novo_pin = dados.pop("nova_senha", None), dados.pop("novo_pin", None)
        for k, v in dados.items():
            setattr(u, k, v)
        if nova_senha or novo_pin:
            self._validar_credenciais(nova_senha, novo_pin, u.nome, u.email, ignorar_id=u.id)
            if nova_senha:
                u.senha_hash, u.falhas_senha, u.senha_bloqueada_ate = gerar_hash(nova_senha), 0, None
            if novo_pin:
                u.pin_hash, u.falhas_pin, u.pin_bloqueado_ate = gerar_hash(novo_pin), 0, None
        if u.ativo is False or nova_senha:
            RefreshRepositorio(self.db).revogar_do_usuario(u.id)  # encerra sessões abertas
        self.auditoria.registrar(
            "alterar_usuario",
            "usuario",
            u.id,
            admin.id,
            antes=antes,
            depois={**{c: str(getattr(u, c)) for c in CAMPOS}, "credenciais_redefinidas": bool(nova_senha or novo_pin)},
        )
        self.db.commit()
        return u

    def _validar_credenciais(self, senha: str | None, pin: str | None, nome: str, email: str, ignorar_id: int | None) -> None:
        erros = []
        if senha is not None:
            erros += regras.problemas_senha(senha, nome, email)
        if pin is not None:
            erros += regras.problemas_pin(pin)
            if not erros:
                # PIN único (RN15): o hash tem sal, então a comparação é feita contra cada usuário ativo.
                for outro in self.repo.ativos():
                    if outro.id != ignorar_id and verificar_hash(pin, outro.pin_hash)[0]:
                        erros.append("este PIN já é usado por outro usuário")
                        break
        if erros:
            raise ErroValidacao("RN15_CREDENCIAIS_FRACAS", "Credenciais não atendem às regras: " + "; ".join(erros) + ".", problemas=erros)
