"""Usuários (UC08), expediente (UC09), relatórios (UC10), auditoria (RF-24), arquivos e saúde."""

from datetime import date

from fastapi import APIRouter, Depends, Query
from fastapi.responses import FileResponse, Response
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.clock import periodo_utc
from app.core.database import get_db
from app.core.deps import QUALQUER, exigir_perfil
from app.domain.enums import Perfil
from app.schemas.comum import Paginado
from app.schemas.outros import (
    AuditoriaSaida,
    ExpedienteSaida,
    RelatorioSaida,
    SituacaoExpediente,
    UsuarioAlteracao,
    UsuarioEntrada,
    UsuarioSaida,
)
from app.services.auditoria_consulta import AuditoriaConsulta
from app.services.expediente import ExpedienteService
from app.services.relatorios import RelatorioService
from app.services.storage import LocalStorage
from app.services.usuarios import UsuarioService

router = APIRouter()
admin = exigir_perfil(Perfil.ADMIN)


# ------------------------------------------------------------- usuários
@router.get("/usuarios", response_model=Paginado[UsuarioSaida], tags=["Usuários"], summary="Pesquisa usuários")
def listar_usuarios(
    nome: str | None = None,
    perfil: Perfil | None = None,
    ativo: bool | None = None,
    pagina: int = Query(1, ge=1),
    tamanho: int = Query(100, ge=1, le=200),
    _=Depends(admin),
    db: Session = Depends(get_db),
):
    itens, total = UsuarioService(db).pesquisar(nome, perfil, ativo, pagina, tamanho)
    return Paginado(itens=[UsuarioSaida.model_validate(u) for u in itens], total=total, pagina=pagina, tamanho=tamanho)


@router.post("/usuarios", response_model=UsuarioSaida, status_code=201, tags=["Usuários"], summary="Inclui usuário (RF-19)")
def criar_usuario(entrada: UsuarioEntrada, u=Depends(admin), db: Session = Depends(get_db)):
    return UsuarioService(db).criar(**entrada.model_dump(), admin=u)


@router.patch("/usuarios/{usuario_id}", response_model=UsuarioSaida, tags=["Usuários"], summary="Altera, inativa ou redefine credenciais")
def alterar_usuario(usuario_id: int, entrada: UsuarioAlteracao, u=Depends(admin), db: Session = Depends(get_db)):
    return UsuarioService(db).alterar(usuario_id, entrada.model_dump(exclude_unset=True), u)


# ------------------------------------------------------------- expediente
@router.get("/expediente/atual", response_model=SituacaoExpediente, tags=["Expediente"], summary="Modo de operação")
def expediente_atual(_=Depends(exigir_perfil(*QUALQUER)), db: Session = Depends(get_db)):
    svc = ExpedienteService(db)
    atual, ultimo = svc.atual(), svc.ultimo()
    return SituacaoExpediente(
        modo="ATENDIMENTO" if atual else "GESTAO",
        atual=ExpedienteSaida.model_validate(atual) if atual else None,
        ultimo=ExpedienteSaida.model_validate(ultimo) if ultimo else None,
    )


@router.post("/expediente/abrir", response_model=ExpedienteSaida, tags=["Expediente"], summary="Abre o expediente (RF-21)")
def abrir_expediente(u=Depends(admin), db: Session = Depends(get_db)):
    return ExpedienteService(db).abrir(u)


@router.post("/expediente/encerrar", response_model=ExpedienteSaida, tags=["Expediente"], summary="Encerra o expediente (RN14)")
def encerrar_expediente(u=Depends(admin), db: Session = Depends(get_db)):
    return ExpedienteService(db).encerrar(u)


# ------------------------------------------------------------- relatórios e arquivos
@router.get("/relatorios/contas", response_model=RelatorioSaida, tags=["Relatórios"], summary="Relatório (RF-25)")
def relatorio(inicio: date, fim: date, _=Depends(admin), db: Session = Depends(get_db)):
    return RelatorioSaida(**RelatorioService(db).gerar(inicio, fim).__dict__)


@router.get("/relatorios/contas.csv", tags=["Relatórios"], summary="Relatório em CSV")
def relatorio_csv(inicio: date, fim: date, _=Depends(admin), db: Session = Depends(get_db)):
    svc = RelatorioService(db)
    nome = f"mybar-relatorio-{inicio:%Y%m%d}-{fim:%Y%m%d}.csv"
    return Response(
        svc.csv(svc.gerar(inicio, fim)),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{nome}"'},
    )


@router.get("/relatorios/contas.pdf", tags=["Relatórios"], summary="Relatório em PDF (gravado no armazenamento local por 24 h)")
def relatorio_pdf(inicio: date, fim: date, u=Depends(admin), db: Session = Depends(get_db)):
    svc = RelatorioService(db)
    nome = f"mybar-relatorio-{inicio:%Y%m%d}-{fim:%Y%m%d}.pdf"
    conteudo = svc.pdf(svc.gerar(inicio, fim), f"{u.nome} (código {u.codigo})")
    arq = LocalStorage(db).salvar(conteudo, nome, "application/pdf", "relatorio", u)
    return Response(
        conteudo,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{nome}"', "X-Arquivo-Id": str(arq.id)},
    )


@router.get("/arquivos/{arquivo_id}", tags=["Relatórios"], summary="Baixa arquivo do armazenamento local")
def baixar_arquivo(arquivo_id: int, _=Depends(admin), db: Session = Depends(get_db)):
    arq, caminho = LocalStorage(db).abrir(arquivo_id)
    return FileResponse(caminho, media_type=arq.mime, filename=arq.nome_original)


# ------------------------------------------------------------- auditoria
@router.get("/auditoria", response_model=Paginado[AuditoriaSaida], tags=["Auditoria"], summary="Trilha de auditoria (RF-24)")
def auditoria(
    inicio: date | None = None,
    fim: date | None = None,
    usuario_id: int | None = None,
    entidade: str | None = None,
    entidade_id: str | None = None,
    acao: str | None = None,
    pagina: int = Query(1, ge=1),
    tamanho: int = Query(50, ge=1, le=200),
    _=Depends(admin),
    db: Session = Depends(get_db),
):
    ini_utc = fim_utc = None
    if inicio or fim:
        ini_utc, fim_utc = periodo_utc(inicio or date(2000, 1, 1), fim or date(2100, 1, 1))
    itens, total = AuditoriaConsulta(db).pesquisar(ini_utc, fim_utc, usuario_id, entidade, entidade_id, acao, pagina, tamanho)
    return Paginado(itens=[AuditoriaSaida.model_validate(a) for a in itens], total=total, pagina=pagina, tamanho=tamanho)


# ------------------------------------------------------------- saúde
@router.get("/health", tags=["Operação"], summary="Saúde da API e do banco")
def health(db: Session = Depends(get_db)):
    db.execute(text("SELECT 1"))
    return {"status": "ok", "banco": db.get_bind().dialect.name}
