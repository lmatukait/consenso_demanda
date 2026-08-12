from datetime import datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class CenarioBase(BaseModel):
    nome: str = Field(min_length=1, max_length=255)
    descricao: str | None = None


class CenarioCreate(CenarioBase):
    criado_por: str | None = None
    cenario_base_id: UUID | None = None


class CenarioUpdate(BaseModel):
    nome: str | None = Field(default=None, min_length=1, max_length=255)
    descricao: str | None = None
    status: str | None = None


class CenarioRead(CenarioBase):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    status: str
    criado_por: str | None = None
    criado_em: datetime
    atualizado_em: datetime | None = None
    cenario_base_id: UUID | None = None
    bloqueado: bool


class DuplicarCenarioRequest(BaseModel):
    nome: str | None = None
    descricao: str | None = None
    usuario: str | None = None


class AjusteDivisionalItem(BaseModel):
    tipo_indicador: str = "sellout"
    tipo_medida: str = "qtde"
    canal: str
    divisional: str
    material: str | None = None
    codigo_sku: str
    descricao: str | None = None
    ano: int
    mes: int = Field(ge=1, le=12)
    valor_contribuicao_comercial: Decimal | None = None
    valor_orcamento: Decimal | None = None
    observacao: str | None = None
    considerar_novo_valor: bool = False
    valor_base: Decimal | None = None
    usuario_alteracao: str | None = None


class AjusteDivisionalRead(AjusteDivisionalItem):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    cenario_id: UUID
    valor_im: Decimal | None = None
    valor_final_aplicado: Decimal | None = None
    data_alteracao: datetime | None = None


class AjustesDivisionaisPut(BaseModel):
    ajustes: list[AjusteDivisionalItem]
    usuario: str | None = None


class AjusteRedeItem(BaseModel):
    rede: str
    codigo_sku: str
    ano: int
    mes: int = Field(ge=1, le=12)
    tipo_medida: str
    valor: Decimal | None = None
    usuario_alteracao: str | None = None


class AjusteRedeRead(AjusteRedeItem):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    cenario_id: UUID
    data_alteracao: datetime | None = None


class AjustesRedesPut(BaseModel):
    ajustes: list[AjusteRedeItem]
    usuario: str | None = None


class RecalculoEscopoItem(BaseModel):
    ano: int
    mes: int = Field(ge=1, le=12)
    tipo_indicador: str
    tipo_medida: str
    canal: str | None = None
    divisional: str | None = None
    rede: str | None = None
    codigo_sku: str | None = None


class RecalculoEscopoRequest(BaseModel):
    escopos: list[RecalculoEscopoItem]


class DashboardKpi(BaseModel):
    nome: str
    valor: Decimal | None = None
    variacao_vs_base: Decimal | None = None


class DashboardResponse(BaseModel):
    cenario_id: UUID
    kpis: list[DashboardKpi]
    serie_mensal: list[dict]
    rankings: dict[str, list[dict]]


class ComparacaoResponse(BaseModel):
    cenario_a: UUID
    cenario_b: UUID
    indicadores: list[dict]


class PainelMatrizCell(BaseModel):
    raw_value: float | None = None
    formatted_value: str
    kind: str
    trend: str | None = None
    css_class: str | None = None


class PainelMatrizRow(BaseModel):
    label: str
    css_class: str | None = None
    cells: dict[str, PainelMatrizCell]


class PainelMatrizMetadata(BaseModel):
    scenario_id: str
    mes_corte: int
    filtros: dict[str, object | None]
    ultima_atualizacao: str | None = None


class PainelMatrizResponse(BaseModel):
    columns: list[dict[str, str]]
    value_rows: list[PainelMatrizRow]
    variation_rows: list[PainelMatrizRow]
    metadata: PainelMatrizMetadata
