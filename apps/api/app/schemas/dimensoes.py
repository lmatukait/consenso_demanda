from uuid import UUID

from pydantic import BaseModel, ConfigDict


class DimensaoRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    nome: str


class ProdutoRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    codigo_sku: str
    material: str | None = None
    marca: str | None = None
    submarca: str | None = None
    lancamento: str | None = None
    classificacao: str | None = None
