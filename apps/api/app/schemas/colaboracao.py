from datetime import datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class ColaboracaoCicloBase(BaseModel):
    nome: str = Field(min_length=1, max_length=255)
    ano: int
    mes_corte: int = Field(ge=1, le=12)
    mes_inicio_editavel: int = Field(ge=1, le=12)
    status: str = "rascunho"
    bloqueado: bool = False
    skus_liberados_configurados: bool = False


class ColaboracaoCicloCreate(ColaboracaoCicloBase):
    pass


class ColaboracaoCicloUpdate(BaseModel):
    nome: str | None = Field(default=None, min_length=1, max_length=255)
    ano: int | None = None
    mes_corte: int | None = Field(default=None, ge=1, le=12)
    mes_inicio_editavel: int | None = Field(default=None, ge=1, le=12)
    status: str | None = None
    bloqueado: bool | None = None
    skus_liberados_configurados: bool | None = None


class ColaboracaoCicloRead(ColaboracaoCicloBase):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    criado_em: datetime
    atualizado_em: datetime | None = None


class ColaboracaoSkuLiberadoRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    ciclo_id: UUID
    codigo_sku: str
    material: str | None = None
    marca: str | None = None
    ativo: bool
    criado_em: datetime
    atualizado_em: datetime | None = None


class ColaboracaoSkuLiberadoUpdate(BaseModel):
    codigos_sku: list[str] = Field(default_factory=list)
    todos_liberados: bool = False


class CollaborationCellValue(BaseModel):
    raw_value: Decimal | None = None
    formatted_value: str
    editable: bool = False
    dirty: bool = False
    unit_price: Decimal | None = None


class CollaborationColumn(BaseModel):
    key: str
    label: str
    month: int | None = None


class CollaborationRow(BaseModel):
    row_id: str
    tipo: str
    medida: str
    ano: int
    descricao: str
    canal: str
    divisional: str
    material: str | None = None
    codigo_sku: str
    editable: bool
    source: str
    values: dict[str, CollaborationCellValue]
    ano_total: Decimal | None = None
    media: Decimal | None = None
    observacao: str | None = None
    considerar_novo_valor: bool = False
    derived_from_row_id: str | None = None


class CollaborationGroup(BaseModel):
    group_key: str
    canal: str
    divisional: str
    codigo_sku: str
    material: str | None = None
    marca: str | None = None
    rows: list[CollaborationRow]


class CollaborationGridMetadata(BaseModel):
    cenario_id: UUID
    ciclo_id: UUID
    ano: int
    mes_corte: int
    mes_inicio_editavel: int
    filtros: dict[str, object | None]
    page: int
    page_size: int
    total_groups: int


class CollaborationGridResponse(BaseModel):
    metadata: CollaborationGridMetadata
    columns: list[CollaborationColumn]
    groups: list[CollaborationGroup]


class CollaborationCellChange(BaseModel):
    canal: str
    divisional: str
    codigo_sku: str
    material: str | None = None
    medida: str = "SellOut"
    unidade: str = "Qtde"
    ano: int
    mes: int = Field(ge=1, le=12)
    valor_contribuicao_comercial: Decimal | None = None


class CollaborationCellsPatch(BaseModel):
    ciclo_id: UUID
    changes: list[CollaborationCellChange]
    usuario: str | None = None


class CollaborationLinePatch(BaseModel):
    ciclo_id: UUID
    canal: str
    divisional: str
    codigo_sku: str
    material: str | None = None
    medida: str = "SellOut"
    unidade: str = "Qtde"
    ano: int
    observacao: str | None = None
    considerar_novo_valor: bool = False
    usuario: str | None = None


class CollaborationSaveResponse(BaseModel):
    saved: int
    recalculated_scopes: int


class CollaborationSimulateRequest(BaseModel):
    ciclo_id: UUID
    changes: list[CollaborationCellChange] = Field(default_factory=list)
    return_panel_impact: bool = False


class CollaborationSimulateResponse(BaseModel):
    changed_cells: int
    impacto_total: Decimal
    panel_impact: dict[str, object] | None = None


class CollaborationCellHistoryEntry(BaseModel):
    ciclo_id: UUID
    ciclo_nome: str
    ciclo_status: str
    mes_inicio_editavel: int
    valor_contribuicao_comercial: Decimal | None = None
    valor_orcamento: Decimal | None = None
    valor_base: Decimal | None = None
    valor_final_aplicado: Decimal | None = None
    valor_exibido: Decimal | None = None
    observacao: str | None = None
    considerar_novo_valor: bool = False
    origem: str | None = None
    usuario_alteracao: str | None = None
    data_alteracao: datetime | None = None


class CollaborationCellHistoryResponse(BaseModel):
    cenario_id: UUID
    canal: str
    divisional: str
    codigo_sku: str
    ano: int
    mes: int
    entries: list[CollaborationCellHistoryEntry]
