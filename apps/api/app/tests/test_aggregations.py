from decimal import Decimal

from app.calculation.aggregations import agregar_resultados, somar_valores


def test_somar_valores_ignora_none() -> None:
    assert somar_valores([Decimal("1.5"), None, 2]) == Decimal("3.5")


def test_agregar_resultados_por_chaves() -> None:
    rows = [
        {"ano": 2026, "mes": 1, "valor": Decimal("10")},
        {"ano": 2026, "mes": 1, "valor": Decimal("2.5")},
        {"ano": 2026, "mes": 2, "valor": Decimal("4")},
    ]

    result = agregar_resultados(rows, ("ano", "mes"))

    assert result == [
        {"ano": 2026, "mes": 1, "valor": Decimal("12.5")},
        {"ano": 2026, "mes": 2, "valor": Decimal("4")},
    ]
