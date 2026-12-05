from datetime import datetime

from sqlalchemy.orm import Session

from app.repositories.contas import AuditoriaRepositorio


class AuditoriaConsulta:
    def __init__(self, db: Session):
        self.repo = AuditoriaRepositorio(db)

    def pesquisar(
        self,
        ini: datetime | None,
        fim: datetime | None,
        usuario_id: int | None,
        entidade: str | None,
        entidade_id: str | None,
        acao: str | None,
        pagina: int,
        tamanho: int,
    ):
        return self.repo.paginar(self.repo.pesquisar(ini, fim, usuario_id, entidade, entidade_id, acao), pagina, tamanho)
