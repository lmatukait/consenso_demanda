from decimal import Decimal

from app.importers.excel_importer import (
    is_yes,
    month_columns_from_headers,
    normalize_indicator,
    normalize_measure,
    parse_month,
    parse_month_year,
    to_decimal,
)


def test_parse_month_portuguese_variants() -> None:
    assert parse_month("Mai.2026") == 5
    assert parse_month("mar") == 3
    assert parse_month("Março") == 3


def test_parse_month_year_short_year() -> None:
    assert parse_month_year("Jan/26") == (2026, 1)


def test_month_columns_from_headers() -> None:
    columns = month_columns_from_headers(["SKU", "Jan/26", "Fev/26"])

    assert columns == [(2, 2026, 1), (3, 2026, 2)]


def test_normalize_indicator_and_measure() -> None:
    assert normalize_indicator("Sell-In") == "sellin"
    assert normalize_indicator("SellOut") == "sellout"
    assert normalize_measure("R$") == "rs"
    assert normalize_measure("Qtde") == "qtde"


def test_yes_and_decimal_parsing() -> None:
    assert is_yes("SIM") is True
    assert is_yes("Não") is False
    assert to_decimal("123,45") == Decimal("123.45")
