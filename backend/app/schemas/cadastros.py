from pydantic import BaseModel, Field

from app.schemas.comum import Saida


class TipoEntrada(BaseModel):
    codigo: int = Field(ge=1, le=9999)
    descricao: str = Field(min_length=2, max_length=60)
    percentual_servico_bp: int = Field(ge=0, le=3000, description="Pontos-base: 1000 = 10,00%")
    preparo_cozinha: bool = False
    ativo: bool = True


class TipoAlteracao(BaseModel):
    descricao: str | None = Field(default=None, min_length=2, max_length=60)
    percentual_servico_bp: int | None = Field(default=None, ge=0, le=3000)
    preparo_cozinha: bool | None = None
    ativo: bool | None = None


class TipoSaida(Saida):
    id: int
    codigo: int
    descricao: str
    percentual_servico_bp: int
    preparo_cozinha: bool
    sistema: bool
    ativo: bool


class ItemEntrada(BaseModel):
    codigo: int = Field(ge=1, le=9999)
    descricao: str = Field(min_length=2, max_length=120)
    tipo_id: int
    preco_centavos: int = Field(ge=0, le=10_000_000)
    ativo: bool = True


class ItemAlteracao(BaseModel):
    descricao: str | None = Field(default=None, min_length=2, max_length=120)
    tipo_id: int | None = None
    preco_centavos: int | None = Field(default=None, ge=0, le=10_000_000)
    ativo: bool | None = None


class ItemSaida(Saida):
    id: int
    codigo: int
    descricao: str
    tipo_id: int
    tipo_descricao: str
    preco_centavos: int
    percentual_servico_bp: int
    preparo_cozinha: bool
    ativo: bool

    @classmethod
    def de(cls, i) -> "ItemSaida":
        return cls(
            id=i.id,
            codigo=i.codigo,
            descricao=i.descricao,
            tipo_id=i.tipo_id,
            tipo_descricao=i.tipo.descricao,
            preco_centavos=i.preco_centavos,
            percentual_servico_bp=i.tipo.percentual_servico_bp,
            preparo_cozinha=i.tipo.preparo_cozinha,
            ativo=i.ativo,
        )


class CategoriaEntrada(BaseModel):
    nome: str = Field(min_length=2, max_length=60)
    valor_centavos: int = Field(ge=0, le=10_000_000)
    padrao: bool = False
    ativa: bool = True


class CategoriaAlteracao(BaseModel):
    nome: str | None = Field(default=None, min_length=2, max_length=60)
    valor_centavos: int | None = Field(default=None, ge=0, le=10_000_000)
    padrao: bool | None = None
    ativa: bool | None = None


class CategoriaSaida(Saida):
    id: int
    nome: str
    valor_centavos: int
    padrao: bool
    ativa: bool
