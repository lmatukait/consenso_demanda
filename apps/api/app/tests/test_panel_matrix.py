from decimal import Decimal
from uuid import uuid4

from app.calculation.panel import (
    calcular_metricas_periodo,
    calcular_variacao_percentual,
    montar_matriz_painel,
)
from app.calculation.rules import calcular_valor_aplicado
from app.services.painel import _base_im_channel_names, _merge_at_cutoff, _preco_consenso


def test_total_soma_jan_dez() -> None:
    months = {month: Decimal(str(month)) for month in range(1, 13)}

    result = calcular_metricas_periodo(months, mes_corte=4)

    assert result["total"] == Decimal("78")


def test_media_considera_doze_meses() -> None:
    months = {month: Decimal("12") for month in range(1, 13)}

    result = calcular_metricas_periodo(months, mes_corte=4)

    assert result["media"] == Decimal("12")


def test_ytd_respeita_mes_de_corte() -> None:
    months = {month: Decimal("10") for month in range(1, 13)}

    result = calcular_metricas_periodo(months, mes_corte=4)

    assert result["ytd"] == Decimal("40")


def test_ytg_respeita_mes_de_corte() -> None:
    months = {month: Decimal("10") for month in range(1, 13)}

    result = calcular_metricas_periodo(months, mes_corte=4)

    assert result["ytg"] == Decimal("80")


def test_trimestres_sao_calculados_corretamente() -> None:
    months = {month: Decimal(str(month)) for month in range(1, 13)}

    result = calcular_metricas_periodo(months, mes_corte=4)

    assert result["tri_1"] == Decimal("6")
    assert result["tri_2"] == Decimal("15")
    assert result["tri_3"] == Decimal("24")
    assert result["tri_4"] == Decimal("33")


def test_variacao_percentual_positiva() -> None:
    assert calcular_variacao_percentual(Decimal("107"), Decimal("100")) == Decimal("0.07")


def test_variacao_percentual_negativa() -> None:
    assert calcular_variacao_percentual(Decimal("90"), Decimal("100")) == Decimal("-0.1")


def test_variacao_percentual_base_zero_retorna_nulo() -> None:
    assert calcular_variacao_percentual(Decimal("90"), Decimal("0")) is None


def test_alteracao_colaborativa_divisional_reflete_na_matriz() -> None:
    final = calcular_valor_aplicado(
        observacao="Contribuicao Comercial",
        considerar_novo_valor=True,
        valor_contribuicao=Decimal("150"),
        valor_orcamento=Decimal("200"),
        valor_base=Decimal("100"),
    )

    matrix = montar_matriz_painel(
        {2026: {1: Decimal("100")}},
        {1: final},
        cenario_id=uuid4(),
        mes_corte=4,
    )

    colaborativa = next(row for row in matrix["value_rows"] if row["label"] == "Colaborativa")
    assert colaborativa["cells"]["jan"]["raw_value"] == 150.0


def test_alteracao_colaborativa_rede_reflete_na_matriz() -> None:
    matrix = montar_matriz_painel(
        {2026: {1: Decimal("100")}},
        {1: Decimal("35")},
        cenario_id=uuid4(),
        mes_corte=4,
    )

    colaborativa = next(row for row in matrix["value_rows"] if row["label"] == "Colaborativa")
    assert colaborativa["cells"]["jan"]["raw_value"] == 35.0


def test_considerar_novo_valor_false_mantem_valor_base() -> None:
    assert calcular_valor_aplicado("Orcamento", False, 150, 200, 100) == Decimal("100")


def test_observacao_orcamento_usa_valor_orcamento_no_painel() -> None:
    assert calcular_valor_aplicado("Orcamento", True, 150, 200, 100) == Decimal("200")


def test_observacao_vazia_usa_contribuicao_comercial_no_painel() -> None:
    assert calcular_valor_aplicado("", True, 150, 200, 100) == Decimal("150")


def test_painel_usa_nome_real_mais_im_da_planilha() -> None:
    matrix = montar_matriz_painel(
        {2026: {1: Decimal("100")}},
        cenario_id=uuid4(),
        mes_corte=4,
        ma_values={1: Decimal("90")},
    )
    labels = [row["label"] for row in matrix["value_rows"]]
    assert "Real.+I.M." in labels
    assert "Real.+M.A" not in labels


def test_base_im_sem_filtro_ignora_canais_de_apoio() -> None:
    assert _base_im_channel_names(None) == ("INDEPENDENTE", "REDES")


def test_base_im_mapeia_canais_operacionais() -> None:
    assert _base_im_channel_names("Redes") == ("REDES",)
    assert _base_im_channel_names("OPL") == ("INDEPENDENTE",)


def test_real_im_usa_realizado_ate_corte_e_base_im_depois() -> None:
    realized = {month: Decimal(str(month * 10)) for month in range(1, 13)}
    base_im = {month: Decimal(str(month * 100)) for month in range(4, 13)}

    result = _merge_at_cutoff(realized, base_im, 4)

    assert result[1] == Decimal("10")
    assert result[4] == Decimal("40")
    assert result[5] == Decimal("500")
    assert result[12] == Decimal("1200")


def test_real_fct_ignora_ajuste_e_residual_antes_do_corte() -> None:
    realizado = {1: Decimal("396026")}
    projecao_com_ajuste_e_residual = {
        1: Decimal("384926"),
        5: Decimal("410000"),
    }

    result = _merge_at_cutoff(realizado, projecao_com_ajuste_e_residual, 4)

    assert result[1] == Decimal("396026")
    assert result[5] == Decimal("410000")


def test_preco_consenso_usa_canal_e_fallback_independente() -> None:
    prices = {
        ("50270", 7, "ed", None): Decimal("12.50"),
        ("50270", 7, "independente", None): Decimal("11.00"),
    }

    assert _preco_consenso(
        prices, codigo_sku="50270", month=7, canal="ED"
    ) == Decimal("12.50")
    assert _preco_consenso(
        prices, codigo_sku="50270", month=7, canal="Multimarcas"
    ) == Decimal("11.00")
