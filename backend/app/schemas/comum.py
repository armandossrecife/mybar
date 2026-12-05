from typing import Generic, TypeVar

from pydantic import BaseModel, ConfigDict

T = TypeVar("T")


class Saida(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class Paginado(BaseModel, Generic[T]):
    itens: list[T]
    total: int
    pagina: int
    tamanho: int


class Mensagem(BaseModel):
    resultado: str
