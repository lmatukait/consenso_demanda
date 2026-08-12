from decimal import Decimal
from uuid import uuid4

import pytest

from app.calculation.rules import calcular_valor_aplicado
from app.models.entities import ColaboracaoAjusteDivisional, ColaboracaoCiclo
from app.services.collaboration.divisional_grid_service import (
    COLLABORATION_INDICATOR,
    COLLABORATION_MEASURE,
    GridBatchData,
    GroupKey,
    _build_group_rows_batched,
    _consensus_value_row,
    _empty_reference_row,
    _is_valid_group_code,
    _parse_metric,
    _is_all_indicators_filter,
    _mes_corte_para_inicio,
    _make_row,
    _validar_ciclo_editavel,
    build_grid_columns,
    month_is_editable,
)


def test_grid_columns_include_months_total_average_and_observation():
    columns = build_grid_columns()
    labels = [column.label for column in columns]

    assert labels[8:20] == ["Jan", "Fev", "Mar", "Abr", "Mai", "Jun", "Jul", "Ago", "Set", "Out", "Nov", "Dez"]
    assert "Ano" in labels
    assert "Média" in labels
    assert "Observação" in labels
    assert "Considerar Novo Valor" not in labels


def test_future_months_are_editable_for_open_cycle():
    ciclo = ColaboracaoCiclo(
        nome="Ciclo Maio 2026",
        ano=2026,
        mes_corte=4,
        mes_inicio_editavel=5,
        status="aberto",
        bloqueado=False,
    )

    assert month_is_editable(ciclo, 4) is False
    assert month_is_editable(ciclo, 5) is True
    assert month_is_editable(ciclo, 12) is True


def test_mes_corte_e_derivado_do_inicio_editavel():
    assert _mes_corte_para_inicio(7) == 6
    assert _mes_corte_para_inicio(5) == 4


def test_locked_scenario_and_frozen_cycle_block_editing():
    ciclo = ColaboracaoCiclo(
        nome="Ciclo Maio 2026",
        ano=2026,
        mes_corte=4,
        mes_inicio_editavel=5,
        status="congelado",
        bloqueado=True,
    )

    assert month_is_editable(ciclo, 5) is False
    assert month_is_editable(ciclo, 5, scenario_locked=True) is False
    with pytest.raises(ValueError):
        _validar_ciclo_editavel(ciclo)


def test_metric_parser_accepts_display_labels():
    assert _parse_metric("SellOut", "Qtde") == ("sellout", "qtde")
    assert _parse_metric("SellIn", "R$") == ("sellin", "rs")
    assert _parse_metric("Positivação", "Qtde") == ("positivacao", "qtde")
    assert _parse_metric("Estoque", "Dias") == ("estoque", "dias")


def test_empty_or_all_metric_filter_shows_all_indicators():
    assert _is_all_indicators_filter(None) is True
    assert _is_all_indicators_filter("") is True
    assert _is_all_indicators_filter("Todos") is True
    assert _is_all_indicators_filter("SellOut") is False


def test_divisional_collaboration_is_always_sellout_units():
    assert COLLABORATION_INDICATOR == "sellout"
    assert COLLABORATION_MEASURE == "qtde"


def test_invalid_sku_placeholder_is_not_a_group_key():
    assert _is_valid_group_code("-") is False
    assert _is_valid_group_code("   ") is False
    assert _is_valid_group_code("50008") is True


def test_consensus_value_row_converts_quantity_and_keeps_price_for_live_updates():
    group = GroupKey(
        canal="Independente Farma",
        divisional="Regional Nordeste",
        codigo_sku="50270",
        material="ABC CREME 1X20",
        marca="ABC",
    )
    quantity_row = _make_row(
        group,
        "sellout",
        "qtde",
        2026,
        "Colaboracao Comercial Julho 2026",
        source="colaboracao_divisional",
        editable=True,
        values={month: Decimal("10") if month == 7 else None for month in range(1, 13)},
        editable_months={7},
    )
    prices = {
        ("50270", 7, "independente farma", None): Decimal("12.50"),
    }

    value_row = _consensus_value_row(group, quantity_row, prices)

    assert value_row.medida == "R$"
    assert value_row.editable is False
    assert value_row.derived_from_row_id == quantity_row.row_id
    assert value_row.values["7"].raw_value == Decimal("125.00")
    assert value_row.values["7"].unit_price == Decimal("12.50")


def test_batched_grid_uses_preloaded_history_budget_and_consensus_price():
    previous_cycle = ColaboracaoCiclo(
        id=uuid4(),
        nome="Ciclo Junho 2026",
        ano=2026,
        mes_corte=5,
        mes_inicio_editavel=6,
        status="fechado",
        bloqueado=False,
    )
    current_cycle = ColaboracaoCiclo(
        id=uuid4(),
        nome="Ciclo Julho 2026",
        ano=2026,
        mes_corte=6,
        mes_inicio_editavel=7,
        status="aberto",
        bloqueado=False,
    )
    group = GroupKey(
        canal="OPL",
        divisional="Regional RJ-ES-MG",
        codigo_sku="50270",
        material="ABC CREME 1X20",
        marca="ABC",
    )
    current_history = ColaboracaoAjusteDivisional(
        id=uuid4(),
        cenario_id=uuid4(),
        ciclo_id=current_cycle.id,
        tipo_indicador="sellout",
        tipo_medida="qtde",
        canal=group.canal,
        divisional=group.divisional,
        codigo_sku=group.codigo_sku,
        ano=2026,
        mes=7,
        valor_contribuicao_comercial=Decimal("120"),
        valor_orcamento=Decimal("100"),
        valor_base=Decimal("90"),
        observacao="Contribuição Comercial",
        considerar_novo_valor=True,
    )
    batch = GridBatchData(
        cycles=[previous_cycle, current_cycle],
        facts={},
        budgets={(group.canal, group.divisional, group.codigo_sku, 2026): {7: Decimal("100")}},
        adjustments={},
        histories={
            (current_cycle.id, group.canal, group.divisional, group.codigo_sku): {
                7: current_history
            }
        },
    )
    prices = {
        (group.codigo_sku.casefold(), 7, group.canal.casefold(), None): Decimal("8"),
    }

    result = _build_group_rows_batched(
        current_cycle,
        group,
        scenario_locked=False,
        consensus_prices=prices,
        batch=batch,
    )

    quantity_row = result.rows[-2]
    value_row = result.rows[-1]
    assert quantity_row.source == "colaboracao_divisional"
    assert quantity_row.values["7"].raw_value == Decimal("120.0000")
    assert quantity_row.values["7"].editable is True
    assert value_row.source == "preco_consenso_demanda"
    assert value_row.values["7"].raw_value == Decimal("960.0000")


def test_placeholder_rows_have_unique_ids_by_description():
    group = GroupKey(
        canal="OPL",
        divisional="Regional RJ-ES-MG",
        codigo_sku="50270",
        material="ABC CREME 1X20",
        marca="ABC",
    )

    marcas_foco = _empty_reference_row(group, "atributo", "texto", 2026, "Marcas Foco")
    lancamento = _empty_reference_row(group, "atributo", "texto", 2026, "Lançamento Estratégico")

    assert marcas_foco.row_id != lancamento.row_id


def test_observacao_and_considerar_rules_are_preserved():
    assert (
        calcular_valor_aplicado("Orçamento", True, Decimal("10"), Decimal("20"), Decimal("5"))
        == Decimal("20.0000")
    )
    assert (
        calcular_valor_aplicado("Contribuição Comercial", True, Decimal("10"), Decimal("20"), Decimal("5"))
        == Decimal("10.0000")
    )
    assert (
        calcular_valor_aplicado("Orçamento", False, Decimal("10"), Decimal("20"), Decimal("5"))
        == Decimal("5.0000")
    )
