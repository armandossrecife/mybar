"""Armazenamento de arquivos em diretório local do servidor (ADR-11).
Arquivos ficam fora da raiz web, com nome gerado, e só são entregues pela API com autorização."""

import hashlib
import uuid
from datetime import timedelta
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.clock import agora
from app.core.config import get_settings
from app.domain.exceptions import ErroNaoEncontrado
from app.models import Arquivo, Usuario

PASTAS = ("exports", "uploads", "tmp")


class LocalStorage:
    def __init__(self, db: Session):
        self.db = db
        self.raiz = Path(get_settings().storage_dir).resolve()
        for p in PASTAS:
            (self.raiz / p).mkdir(parents=True, exist_ok=True)

    def salvar(
        self,
        conteudo: bytes,
        nome_original: str,
        mime: str,
        finalidade: str,
        usuario: Usuario,
        pasta: str = "exports",
        validade_h: int | None = 24,
    ) -> Arquivo:
        t = agora()
        rel = Path(pasta) / f"{t:%Y/%m}" / f"{uuid.uuid4()}{Path(nome_original).suffix.lower()}"
        destino = self.raiz / rel
        destino.parent.mkdir(parents=True, exist_ok=True)
        destino.write_bytes(conteudo)
        arq = Arquivo(
            finalidade=finalidade,
            nome_original=nome_original,
            caminho_relativo=rel.as_posix(),
            mime=mime,
            tamanho=len(conteudo),
            sha256=hashlib.sha256(conteudo).hexdigest(),
            criado_por=usuario.id,
            expira_em=t + timedelta(hours=validade_h) if validade_h else None,
        )
        self.db.add(arq)
        self.db.commit()
        return arq

    def abrir(self, arquivo_id: int) -> tuple[Arquivo, Path]:
        arq = self.db.get(Arquivo, arquivo_id)
        if arq is None or (arq.expira_em and arq.expira_em < agora()):
            raise ErroNaoEncontrado("ARQUIVO_INDISPONIVEL", "Arquivo inexistente ou expirado.")
        caminho = (self.raiz / arq.caminho_relativo).resolve()
        if self.raiz not in caminho.parents or not caminho.is_file():
            raise ErroNaoEncontrado("ARQUIVO_INDISPONIVEL", "Arquivo inexistente ou expirado.")
        return arq, caminho

    def apagar_expirados(self) -> int:
        n = 0
        for arq in self.db.scalars(select(Arquivo).where(Arquivo.expira_em < agora())):
            (self.raiz / arq.caminho_relativo).unlink(missing_ok=True)
            self.db.delete(arq)
            n += 1
        self.db.commit()
        return n
