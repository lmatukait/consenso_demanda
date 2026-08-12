from dataclasses import dataclass, field

from app.models.entities import (
    StgEstoqueOpl,
    StgEstoqueRedes,
    StgPositivacaoRedes,
    StgPositivacaoSellin,
    StgPositivacaoSellout,
    StgSellin2324,
    StgSellin2526,
    StgSelloutOpl,
    StgSelloutRedesQtd,
    StgSelloutRedesValor,
)


COLUMN_ALIASES = {
    "ano": {"ano", "year"},
    "tipo": {"tipo"},
    "mes": {"mes", "mês", "month"},
    "uf": {"uf", "estado"},
    "regional": {"regional", "regiao", "região"},
    "divisional": {"divisional"},
    "canal": {"canal", "canal resumo", "canalresumo"},
    "grupo_cliente": {"grupo cliente", "grupocliente"},
    "rede": {"rede"},
    "codigo_sku": {
        "codigo",
        "código",
        "cod material",
        "codmaterial",
        "codigo material",
        "código do material",
        "cod produto",
        "cód produto",
        "sap",
    },
    "material": {"material", "produto"},
    "marca": {"marca"},
    "submarca": {"submarca"},
    "categoria": {"categoria", "categoriamkt", "categoria mkt"},
    "valor_rs": {"faturamento", "valor", "valor rs", "valor r$"},
    "quantidade": {"quantidade", "qtde", "unidades"},
    "estoque": {"estoque"},
    "positivacao": {"positivacao", "positivação"},
}


@dataclass(frozen=True)
class BaseDefinition:
    filename: str
    staging_model: type
    fact_kind: str
    value_field: str
    required_fields: tuple[str, ...]
    original_sheet: str
    constants: dict[str, str] = field(default_factory=dict)
    expected_years: tuple[int, ...] = ()


BASE_DEFINITIONS = (
    BaseDefinition(
        "sellin_25_26.xlsx",
        StgSellin2526,
        "sellin",
        "quantidade",
        ("ano", "mes", "codigo_sku"),
        "SellIn R$|Qtde",
        expected_years=(2025, 2026),
    ),
    BaseDefinition(
        "sellin_23_24.xlsx",
        StgSellin2324,
        "sellin",
        "quantidade",
        ("ano", "mes", "codigo_sku"),
        "SellIn R$|Qtde 23|24",
        expected_years=(2023, 2024),
    ),
    BaseDefinition(
        "sellout_opl.xlsx",
        StgSelloutOpl,
        "sellout",
        "quantidade",
        ("ano", "mes", "codigo_sku"),
        "SellOut R$|Qtde - OPL",
        constants={"canal": "OPL"},
    ),
    BaseDefinition(
        "sellout_redes.xlsx",
        StgSelloutRedesValor,
        "sellout",
        "valor_rs",
        ("codigo_sku",),
        "SellOut R$ - Redes",
        constants={"canal": "Redes", "divisional": "Redes"},
    ),
    BaseDefinition(
        "sellout_qtd_redes.xlsx",
        StgSelloutRedesQtd,
        "sellout",
        "quantidade",
        ("codigo_sku",),
        "SellOut Qtde - Redes",
        constants={"canal": "Redes", "divisional": "Redes"},
    ),
    BaseDefinition(
        "estoque_redes.xlsx",
        StgEstoqueRedes,
        "estoque",
        "estoque",
        ("codigo_sku",),
        "Estoque Qtde - Redes",
        constants={"canal": "Redes", "divisional": "Redes"},
    ),
    BaseDefinition(
        "estoque_opl.xlsx",
        StgEstoqueOpl,
        "estoque",
        "estoque",
        ("ano", "mes", "codigo_sku"),
        "Estoque Qtde - OPL",
        constants={"canal": "OPL"},
    ),
    BaseDefinition(
        "positivacao_sellin.xlsx",
        StgPositivacaoSellin,
        "positivacao",
        "positivacao",
        ("ano", "mes", "codigo_sku"),
        "Positivação",
        constants={"origem": "SellIn"},
    ),
    BaseDefinition(
        "positivacao_sellout.xlsx",
        StgPositivacaoSellout,
        "positivacao",
        "positivacao",
        ("ano", "mes", "codigo_sku"),
        "Positivação",
        constants={"origem": "SellOut", "canal": "OPL"},
    ),
    BaseDefinition(
        "positivacao_redes.xlsx",
        StgPositivacaoRedes,
        "positivacao",
        "positivacao",
        ("codigo_sku",),
        "Positivação - Redes",
        constants={"origem": "SellOut", "canal": "Redes", "divisional": "Redes"},
    ),
)

SUPPLEMENTAL_FILENAMES = (
    "orcamento.xlsb",
    "base_im.xlsx",
    "phase.xlsx",
    "meses_estoque.xlsx",
    "Preço - Consenso Demanda.xlsx",
)

EXPECTED_FILENAMES = tuple(item.filename for item in BASE_DEFINITIONS) + SUPPLEMENTAL_FILENAMES
