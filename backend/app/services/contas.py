"""UC01 — Manter Contas (RF-01 a RF-05, RF-09; RN01–RN04, RN07, RN13)."""

from dataclasses import dataclass

from sqlalchemy.orm import Session

from app.core.clock import agora
from app.domain import regras
from app.domain.enums import StatusConta, StatusPedido
from app.domain.exceptions import ErroDominio, ErroValidacao
from app.models import Cliente, Conta, Lancamento, Usuario
from app.repositories.cadastros import CategoriaRepositorio, TipoRepositorio
from app.repositories.contas import ClienteRepositorio, ContaRepositorio
from app.services.auditoria import AuditoriaService
from app.services.expediente import ExpedienteService


@dataclass
class DadosConta:
    cpf: str
    nome: str
    celular: str
    numero: int
    categoria_ingresso_id: int | None = None


class ContaService:
    def __init__(self, db: Session):
        self.db = db
        self.contas = ContaRepositorio(db)
        self.clientes = ClienteRepositorio(db)
        self.categorias = CategoriaRepositorio(db)
        self.tipos = TipoRepositorio(db)
        self.expediente = ExpedienteService(db)
        self.auditoria = AuditoriaService(db)

    # ------------------------------------------------------------- consultas
    def obter(self, conta_id: int) -> Conta:
        conta = self.contas.completa(conta_id)
        if conta is None:
            self.contas.obter_ou_404(conta_id)
        return conta

    def pesquisar(self, numero, cpf, nome, status, pagina, tamanho):
        cpf = regras.somente_digitos(cpf) if cpf else None
        return self.contas.paginar(self.contas.pesquisar(numero, cpf, nome, status), pagina, tamanho)

    def cliente_por_cpf(self, cpf: str) -> Cliente | None:
        return self.clientes.por_cpf(regras.somente_digitos(cpf))

    # ------------------------------------------------------------- abrir (RF-01, RF-09)
    def abrir(self, dados: DadosConta, operador: Usuario, autorizador: Usuario | None) -> Conta:
        exp = self.expediente.exigir_aberto()
        cpf = self._validar_cpf(dados.cpf)
        cliente = self.clientes.por_cpf(cpf)
        if cliente is None:
            cliente = self.clientes.adicionar(Cliente(cpf=cpf, nome=dados.nome.strip(), celular=dados.celular))
        else:
            existente = self.contas.aberta_do_cliente(cliente.id)
            if existente:
                raise ErroDominio(
                    "RN01_CPF_COM_CONTA_ABERTA",
                    f"Este cliente já tem a conta {existente.numero} aberta.",
                    conta_id=existente.id,
                    numero=existente.numero,
                )
            cliente.nome, cliente.celular = dados.nome.strip(), dados.celular
        self._exigir_numero_livre(dados.numero)

        categoria = self.categorias.obter(dados.categoria_ingresso_id) if dados.categoria_ingresso_id else self.categorias.padrao()
        if categoria is None or not categoria.ativa:
            raise ErroValidacao("CATEGORIA_INGRESSO_INVALIDA", "Categoria de ingresso inexistente ou inativa.")
        if categoria.valor_centavos == 0 and autorizador is None:
            raise ErroDominio("RN06_CORTESIA_EXIGE_ADMIN", "Ingresso cortesia exige autorização de Administrador.")
        tipo_ingresso = self.tipos.do_sistema()

        conta = self.contas.adicionar(
            Conta(
                numero=dados.numero, cliente_id=cliente.id, expediente_id=exp.id, categoria_ingresso_id=categoria.id, aberta_por=operador.id
            )
        )
        t = agora()
        self.db.add(
            Lancamento(
                conta_id=conta.id,
                item_id=None,
                tipo_id=tipo_ingresso.id,
                descricao=f"Ingresso — {categoria.nome}",
                quantidade=1,
                preco_unit_centavos=categoria.valor_centavos,
                percentual_servico_bp=tipo_ingresso.percentual_servico_bp,
                preparo_cozinha=False,
                status=StatusPedido.ENTREGUE,
                solicitado_em=t,
                entregue_em=t,
                lancado_por=operador.id,
            )
        )
        self.auditoria.registrar(
            "abrir_conta",
            "conta",
            conta.id,
            operador.id,
            autorizador_id=autorizador.id if autorizador else None,
            depois={"numero": conta.numero, "cliente_id": cliente.id, "categoria": categoria.nome},
        )
        self.db.commit()
        return self.obter(conta.id)

    # ------------------------------------------------------------- alterar (RF-03)
    def alterar(
        self, conta_id: int, versao: int | None, nome: str | None, celular: str | None, numero: int | None, operador: Usuario
    ) -> Conta:
        conta = self._aberta(conta_id)
        if versao is not None and versao != conta.versao:
            raise ErroDominio("CONFLITO_VERSAO", "A conta foi alterada por outro usuário. Recarregue e tente de novo.")
        antes = {"numero": conta.numero, "nome": conta.cliente.nome, "celular": conta.cliente.celular}
        if numero is not None and numero != conta.numero:
            if self._tem_consumo(conta):
                raise ErroDominio("RN04_COMANDA_COM_LANCAMENTOS", "Não é possível trocar a comanda de uma conta com itens lançados.")
            self._exigir_numero_livre(numero)
            conta.numero = numero
        if nome is not None:
            conta.cliente.nome = nome.strip()
        if celular is not None:
            conta.cliente.celular = celular
        self.contas.tocar(conta)
        self.db.flush()
        self.auditoria.registrar(
            "alterar_conta",
            "conta",
            conta.id,
            operador.id,
            antes=antes,
            depois={"numero": conta.numero, "nome": conta.cliente.nome, "celular": conta.cliente.celular},
        )
        self.db.commit()
        return self.obter(conta.id)

    # ------------------------------------------------------------- cancelar (RF-04)
    def cancelar(self, conta_id: int, motivo: str, operador: Usuario) -> Conta:
        conta = self._aberta(conta_id)
        motivo = motivo.strip()
        if len(motivo) < 10:
            raise ErroValidacao("MOTIVO_CURTO", "Informe um motivo com pelo menos 10 caracteres.")
        if self._tem_consumo(conta) or any(p.ativo for p in conta.pagamentos):
            raise ErroDominio("RN03_CONTA_COM_LANCAMENTOS", "Só é possível cancelar uma conta sem itens consumidos e sem pagamentos.")
        t = agora()
        for item in conta.lancamentos:
            if item.ativo:  # o ingresso
                item.status, item.estornado_em, item.estornado_por = StatusPedido.ESTORNADO, t, operador.id
                item.motivo_estorno = "Cancelamento da conta"
        conta.status, conta.cancelada_em, conta.cancelada_por = StatusConta.CANCELADA, t, operador.id
        conta.motivo_cancelamento = motivo
        self.auditoria.registrar("cancelar_conta", "conta", conta.id, operador.id, motivo=motivo)
        self.db.commit()
        return self.obter(conta.id)

    # ------------------------------------------------------------- auxiliares
    def _aberta(self, conta_id: int) -> Conta:
        conta = self.obter(conta_id)
        if conta.status != StatusConta.ABERTA:
            raise ErroDominio("CONTA_NAO_ABERTA", f"A conta está {conta.status.value.lower()}.")
        return conta

    @staticmethod
    def _tem_consumo(conta: Conta) -> bool:
        return any(item.ativo and item.item_id is not None for item in conta.lancamentos)

    def _exigir_numero_livre(self, numero: int) -> None:
        if not 1 <= numero <= 9999:
            raise ErroValidacao("RN02_NUMERO_FORA_DA_FAIXA", "O número da comanda deve estar entre 1 e 9999.")
        ocupada = self.contas.aberta_com_numero(numero)
        if ocupada:
            raise ErroDominio("RN02_COMANDA_EM_USO", f"A comanda {numero} já está em uso por outra conta aberta.", conta_id=ocupada.id)

    @staticmethod
    def _validar_cpf(cpf: str) -> str:
        d = regras.somente_digitos(cpf)
        if not regras.cpf_valido(d):
            raise ErroValidacao("CPF_INVALIDO", "CPF inválido.")
        return d
