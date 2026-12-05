from datetime import datetime

from sqlalchemy import func, or_, select
from sqlalchemy.orm import selectinload
from sqlalchemy.orm.attributes import flag_modified

from app.domain.enums import StatusConta, StatusExpediente, StatusPedido
from app.models import Auditoria, Cliente, Conta, Expediente, Lancamento, Pagamento
from app.repositories.base import Repositorio

FILA = (StatusPedido.SOLICITADO, StatusPedido.EM_PREPARO, StatusPedido.PRONTO)


class ClienteRepositorio(Repositorio[Cliente]):
    modelo, nome = Cliente, "Cliente"

    def por_cpf(self, cpf: str) -> Cliente | None:
        return self.db.scalar(select(Cliente).where(Cliente.cpf == cpf))


class ExpedienteRepositorio(Repositorio[Expediente]):
    modelo, nome = Expediente, "Expediente"

    def aberto(self) -> Expediente | None:
        return self.db.scalar(select(Expediente).where(Expediente.status == StatusExpediente.ABERTO))

    def ultimo(self) -> Expediente | None:
        return self.db.scalar(select(Expediente).order_by(Expediente.id.desc()).limit(1))


class ContaRepositorio(Repositorio[Conta]):
    modelo, nome = Conta, "Conta"

    def tocar(self, conta: Conta) -> None:
        """Marca a conta como alterada: o UPDATE incrementa a versão e detecta edição concorrente (RNF-06)."""
        flag_modified(conta, "status")

    def completa(self, conta_id: int) -> Conta | None:
        return self.db.scalar(
            select(Conta)
            .where(Conta.id == conta_id)
            .options(selectinload(Conta.lancamentos), selectinload(Conta.pagamentos))
            .execution_options(populate_existing=True)
        )

    def aberta_do_cliente(self, cliente_id: int) -> Conta | None:
        return self.db.scalar(select(Conta).where(Conta.cliente_id == cliente_id, Conta.status == StatusConta.ABERTA))

    def aberta_com_numero(self, numero: int) -> Conta | None:
        return self.db.scalar(select(Conta).where(Conta.numero == numero, Conta.status == StatusConta.ABERTA))

    def contar_abertas(self) -> int:
        return self.db.scalar(select(func.count()).where(Conta.status == StatusConta.ABERTA)) or 0

    def numeros_abertas(self) -> list[int]:
        return list(self.db.scalars(select(Conta.numero).where(Conta.status == StatusConta.ABERTA).order_by(Conta.numero)))

    def pesquisar(self, numero: int | None, cpf: str | None, nome: str | None, status: StatusConta | None):
        q = select(Conta).join(Cliente).order_by(Cliente.nome, Conta.id)
        if numero:
            q = q.where(Conta.numero == numero)
        if cpf:
            q = q.where(Cliente.cpf == cpf)
        if nome:
            q = q.where(func.lower(Cliente.nome).contains(nome.lower()))
        if status:
            q = q.where(Conta.status == status)
        return q.options(selectinload(Conta.lancamentos), selectinload(Conta.pagamentos))

    def fechadas_no_periodo(self, ini: datetime, fim: datetime) -> list[Conta]:
        q = (
            select(Conta)
            .where(Conta.status == StatusConta.FECHADA, Conta.fechada_em >= ini, Conta.fechada_em < fim)
            .options(selectinload(Conta.lancamentos), selectinload(Conta.pagamentos))
        )
        return list(self.db.scalars(q))

    def contar_canceladas(self, ini: datetime, fim: datetime) -> int:
        return (
            self.db.scalar(
                select(func.count()).where(Conta.status == StatusConta.CANCELADA, Conta.cancelada_em >= ini, Conta.cancelada_em < fim)
            )
            or 0
        )


class LancamentoRepositorio(Repositorio[Lancamento]):
    modelo, nome = Lancamento, "Lançamento"

    def fila(self, preparo_cozinha: bool | None, status: tuple, desde: datetime | None) -> list[Lancamento]:
        q = select(Lancamento).join(Conta).options(selectinload(Lancamento.conta).joinedload(Conta.cliente))
        if desde is not None:
            # consulta incremental (ADR-08): tudo o que mudou, inclusive o que saiu da fila
            q = q.where(Lancamento.atualizado_em > desde, Lancamento.item_id.is_not(None))
        else:
            q = q.where(Lancamento.status.in_(status))
        if preparo_cozinha is not None:
            q = q.where(Lancamento.preparo_cozinha.is_(preparo_cozinha))
        return list(self.db.scalars(q.order_by(Lancamento.solicitado_em, Lancamento.id)))

    def estornos_no_periodo(self, ini: datetime, fim: datetime) -> tuple[int, int]:
        linha = self.db.execute(
            select(func.count(), func.coalesce(func.sum(Lancamento.quantidade * Lancamento.preco_unit_centavos), 0)).where(
                Lancamento.estornado_em >= ini, Lancamento.estornado_em < fim, Lancamento.item_id.is_not(None)
            )
        ).one()
        return int(linha[0]), int(linha[1])


class PagamentoRepositorio(Repositorio[Pagamento]):
    modelo, nome = Pagamento, "Pagamento"

    def excluidos_no_periodo(self, ini: datetime, fim: datetime) -> int:
        return self.db.scalar(select(func.count()).where(Pagamento.excluido_em >= ini, Pagamento.excluido_em < fim)) or 0


class AuditoriaRepositorio(Repositorio[Auditoria]):
    modelo, nome = Auditoria, "Registro de auditoria"

    def pesquisar(
        self,
        ini: datetime | None,
        fim: datetime | None,
        usuario_id: int | None,
        entidade: str | None,
        entidade_id: str | None,
        acao: str | None,
    ):
        q = select(Auditoria).order_by(Auditoria.id.desc())
        if ini:
            q = q.where(Auditoria.ocorrido_em >= ini)
        if fim:
            q = q.where(Auditoria.ocorrido_em < fim)
        if usuario_id:
            q = q.where(or_(Auditoria.usuario_id == usuario_id, Auditoria.autorizador_id == usuario_id))
        if entidade:
            q = q.where(Auditoria.entidade == entidade)
        if entidade_id:
            q = q.where(Auditoria.entidade_id == entidade_id)
        if acao:
            q = q.where(Auditoria.acao == acao)
        return q
