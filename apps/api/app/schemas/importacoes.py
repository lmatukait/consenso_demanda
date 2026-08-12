from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict


class ImportacaoArquivoRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    nome_arquivo: str
    caminho_arquivo: str | None = None
    status: str
    iniciado_em: datetime
    finalizado_em: datetime | None = None
    usuario: str | None = None
    total_linhas: int | None = None
    total_erros: int | None = None
    mensagem: str | None = None


class ImportacaoErroRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    importacao_id: UUID
    aba: str | None = None
    linha: int | None = None
    coluna: str | None = None
    mensagem: str
    criado_em: datetime
