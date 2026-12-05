from pydantic import BaseModel, Field

from app.domain.enums import Perfil
from app.schemas.comum import Saida


class LoginEntrada(BaseModel):
    identificador: str = Field(min_length=1, max_length=254, description="E-mail ou código do usuário")
    senha: str = Field(min_length=1, max_length=128)


class UsuarioLogado(Saida):
    id: int
    codigo: int
    nome: str
    email: str
    perfil: Perfil


class TokenSaida(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expira_em_s: int
    usuario: UsuarioLogado


class PinEntrada(BaseModel):
    codigo: int = Field(ge=1, le=9999)
    pin: str = Field(min_length=4, max_length=6)
    acao: str


class ElevarEntrada(BaseModel):
    identificador: str = Field(min_length=1, max_length=254)
    senha: str = Field(min_length=1, max_length=128)
    motivo: str = Field(min_length=10, max_length=500)
    acao: str


class TokenOperacaoSaida(BaseModel):
    token: str
    expira_em_s: int
    operador: UsuarioLogado
