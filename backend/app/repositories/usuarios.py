from sqlalchemy import func, select, update

from app.core.clock import agora
from app.domain.enums import Perfil
from app.models import RefreshToken, Usuario
from app.repositories.base import Repositorio


class UsuarioRepositorio(Repositorio[Usuario]):
    modelo, nome = Usuario, "Usuário"

    def por_identificador(self, ident: str) -> Usuario | None:
        ident = ident.strip()
        if ident.isdigit():
            return self.db.scalar(select(Usuario).where(Usuario.codigo == int(ident)))
        return self.db.scalar(select(Usuario).where(func.lower(Usuario.email) == ident.lower()))

    def por_codigo(self, codigo: int) -> Usuario | None:
        return self.db.scalar(select(Usuario).where(Usuario.codigo == codigo))

    def ativos(self) -> list[Usuario]:
        return list(self.db.scalars(select(Usuario).where(Usuario.ativo.is_(True))))

    def contar_admins_ativos(self) -> int:
        return self.db.scalar(select(func.count()).where(Usuario.perfil == Perfil.ADMIN, Usuario.ativo.is_(True))) or 0

    def pesquisar(self, nome: str | None, perfil: Perfil | None, ativo: bool | None):
        q = select(Usuario).order_by(Usuario.nome)
        if nome:
            q = q.where(func.lower(Usuario.nome).contains(nome.lower()))
        if perfil:
            q = q.where(Usuario.perfil == perfil)
        if ativo is not None:
            q = q.where(Usuario.ativo.is_(ativo))
        return q


class RefreshRepositorio(Repositorio[RefreshToken]):
    modelo, nome = RefreshToken, "Sessão"

    def por_hash(self, h: str) -> RefreshToken | None:
        return self.db.scalar(select(RefreshToken).where(RefreshToken.token_hash == h))

    def revogar_familia(self, familia: str) -> None:
        self.db.execute(
            update(RefreshToken).where(RefreshToken.familia == familia, RefreshToken.revogado_em.is_(None)).values(revogado_em=agora())
        )

    def revogar_do_usuario(self, usuario_id: int) -> None:
        self.db.execute(
            update(RefreshToken)
            .where(RefreshToken.usuario_id == usuario_id, RefreshToken.revogado_em.is_(None))
            .values(revogado_em=agora())
        )
