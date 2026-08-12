from decimal import Decimal

from app.calculation.rules import (
    calcular_valor_aplicado,
    deve_aplicar_ajuste_rede,
    observacao_usa_orcamento,
)


def test_observacao_orcamento_usa_valor_orcamento() -> None:
    result = calcular_valor_aplicado(
        observacao="Orçamento",
        considerar_novo_valor=True,
        valor_contribuicao=100,
        valor_orcamento=250,
        valor_base=50,
    )

    assert result == Decimal("250")


def test_observacao_vazia_usa_contribuicao_comercial() -> None:
    result = calcular_valor_aplicado(
        observacao="",
        considerar_novo_valor=True,
        valor_contribuicao="123.45",
        valor_orcamento="250.00",
        valor_base="50.00",
    )

    assert result == Decimal("123.45")


def test_observacao_diferente_de_orcamento_usa_contribuicao_comercial() -> None:
    result = calcular_valor_aplicado(
        observacao="Contribuição Comercial",
        considerar_novo_valor=True,
        valor_contribuicao=88,
        valor_orcamento=250,
        valor_base=50,
    )

    assert result == Decimal("88")


def test_considerar_novo_valor_false_usa_valor_base() -> None:
    result = calcular_valor_aplicado(
        observacao="Orçamento",
        considerar_novo_valor=False,
        valor_contribuicao=100,
        valor_orcamento=250,
        valor_base=50,
    )

    assert result == Decimal("50")


def test_observacao_usa_orcamento_normaliza_espacos_e_caixa() -> None:
    assert observacao_usa_orcamento(" orçamento ") is True


def test_canal_redes_usa_ajuste_rede_quando_regra_especial_aplica() -> None:
    assert deve_aplicar_ajuste_rede("Redes", "", True) is True


def test_canal_redes_nao_usa_ajuste_rede_quando_orcamento() -> None:
    assert deve_aplicar_ajuste_rede("Redes", "Orçamento", True) is False
