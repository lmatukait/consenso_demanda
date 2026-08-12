from decimal import Decimal

import pytest
from openpyxl import Workbook

from app.importers.bases.base_importer import iter_normalized_rows
from app.importers.bases.mapping import BASE_DEFINITIONS
from app.importers.bases.normalization import (
    canonical_header,
    normalize_business_value,
    parse_decimal,
    parse_month_year,
    should_mirror_sellin_to_sellout,
)
from app.importers.bases.supplemental_importer import (
    budget_items_from_values,
    iter_base_im_rows,
    iter_meses_estoque_rows,
    iter_phase_rows,
    iter_price_rows,
)
from app.importers.bases.validation import MissingBaseFilesError, validate_bases_folder


def test_expected_files_are_required(tmp_path) -> None:
    with pytest.raises(MissingBaseFilesError) as error:
        validate_bases_folder(tmp_path)
    assert "sellin_25_26.xlsx" in str(error.value)
    assert "positivacao_redes.xlsx" in str(error.value)
    assert "base_im.xlsx" in str(error.value)
    assert "phase.xlsx" in str(error.value)
    assert "meses_estoque.xlsx" in str(error.value)
    assert "orcamento.xlsb" in str(error.value)
    assert "Preço - Consenso Demanda.xlsx" in str(error.value)


def test_column_aliases_are_accent_and_case_insensitive() -> None:
    assert canonical_header("CÓDIGO DO MATERIAL") == "codigo_sku"
    assert canonical_header("Canal Resumo") == "canal"
    assert canonical_header("Positivação") == "positivacao"


def test_sellin_channels_are_normalized_to_panel_business_keys() -> None:
    assert normalize_business_value("canal", "Independente ED") == "ED"
    assert normalize_business_value("canal", "Independente OL") == "OPL"
    assert normalize_business_value("canal", "REDE") == "Redes"


def test_brazilian_decimal_formats_are_parsed() -> None:
    assert parse_decimal("1.234,56") == Decimal("1234.5600")
    assert parse_decimal("-547,58") == Decimal("-547.5800")
    assert parse_decimal(12.5) == Decimal("12.5000")


def test_month_year_headers_are_parsed() -> None:
    assert parse_month_year("Jan/26") == (2026, 1)
    assert parse_month_year("Dez/2025") == (2025, 12)


def test_wide_months_are_normalized_to_rows(tmp_path) -> None:
    path = tmp_path / "sellout_redes.xlsx"
    workbook = Workbook()
    worksheet = workbook.active
    worksheet.append(["Rede", "Cód Produto", "Produto", "Jan/26", "Fev/26"])
    worksheet.append(["ARAUJO", 50270, "ABC CREME", 10, 20])
    workbook.save(path)

    definition = next(
        item for item in BASE_DEFINITIONS if item.filename == "sellout_redes.xlsx"
    )
    rows = list(iter_normalized_rows(path, definition))

    assert len(rows) == 2
    assert rows[0][2]["ano"] == 2026
    assert rows[0][2]["mes"] == 1
    assert rows[0][2]["valor_rs"] == Decimal("10.0000")
    assert rows[1][2]["mes"] == 2


def test_network_files_prefer_mapa_over_mdtr_by_rede(tmp_path) -> None:
    path = tmp_path / "sellout_qtd_redes.xlsx"
    workbook = Workbook()
    worksheet = workbook.active
    worksheet.append(["Tipo", "Rede", "Cod Produto", "Produto", "Jan/26"])
    worksheet.append(["Mapa", "ARAUJO", 50270, "ABC CREME", 10])
    worksheet.append(["MDTR", "ARAUJO", 50270, "ABC CREME", 999])
    worksheet.append(["MDTR", "PAGUE MENOS", 50270, "ABC CREME", 20])
    workbook.save(path)

    definition = next(
        item for item in BASE_DEFINITIONS if item.filename == "sellout_qtd_redes.xlsx"
    )
    rows = list(iter_normalized_rows(path, definition))

    assert len(rows) == 2
    assert [(row[2]["rede"], row[2]["quantidade"]) for row in rows] == [
        ("ARAUJO", Decimal("10.0000")),
        ("PAGUE MENOS", Decimal("20.0000")),
    ]


def test_extra_columns_and_empty_rows_are_ignored(tmp_path) -> None:
    path = tmp_path / "sellin_25_26.xlsx"
    workbook = Workbook()
    worksheet = workbook.active
    worksheet.append(
        ["Ano", "Mês", "CodMaterial", "Faturamento", "Quantidade", "Extra"]
    )
    worksheet.append([2026, "mai", 50270, "1.234,56", 50, "ignorar"])
    worksheet.append([None, None, None, None, None, None])
    workbook.save(path)

    definition = next(
        item for item in BASE_DEFINITIONS if item.filename == "sellin_25_26.xlsx"
    )
    rows = list(iter_normalized_rows(path, definition))

    assert len(rows) == 1
    assert rows[0][2]["codigo_sku"] == "50270"
    assert rows[0][2]["valor_rs"] == Decimal("1234.5600")


def test_base_im_wide_file_is_normalized(tmp_path) -> None:
    path = tmp_path / "base_im.xlsx"
    workbook = Workbook()
    worksheet = workbook.active
    worksheet.append(
        ["Material", "Código", "Canal", "Marca", "Submarca", "CategoriaMkt", "Abr.2026"]
    )
    worksheet.append(["ABC", 50270, "REDES", "ABC", "ABC", "Dermato", 123.45])
    workbook.save(path)

    rows = list(iter_base_im_rows(path))

    assert rows[0][2]["codigo_sku"] == "50270"
    assert rows[0][2]["canal"] == "Redes"
    assert rows[0][2]["ano"] == 2026
    assert rows[0][2]["mes"] == 4
    assert rows[0][2]["valor"] == Decimal("123.4500")


def test_phase_two_line_header_is_normalized(tmp_path) -> None:
    path = tmp_path / "phase.xlsx"
    workbook = Workbook()
    worksheet = workbook.active
    worksheet.append([None, 2027, 2027])
    worksheet.append(["Marca", "jan", "fev"])
    worksheet.append(["ABC", 0.4, 0.6])
    workbook.save(path)

    rows = list(iter_phase_rows(path))

    assert [item[2]["mes"] for item in rows] == [1, 2]
    assert rows[0][2]["percentual"] == Decimal("0.40000000")


def test_meses_estoque_wide_file_is_normalized(tmp_path) -> None:
    path = tmp_path / "meses_estoque.xlsx"
    workbook = Workbook()
    worksheet = workbook.active
    worksheet.append(["Divisional", "Canal", "Marca", "Curva", "Jan", "Fev"])
    worksheet.append(["Regional Sul", "OPL", "ABC", "A", 2, 1.5])
    workbook.save(path)

    rows = list(iter_meses_estoque_rows(path))

    assert [item[2]["mes"] for item in rows] == [1, 2]
    assert rows[0][2]["divisional"] == "Regional Sul"
    assert rows[0][2]["canal"] == "OPL"
    assert rows[1][2]["meses_estoque"] == Decimal("1.5000")


def test_budget_row_generates_four_measures_for_each_month() -> None:
    values = [None] * 96
    values[1] = "ABC"
    values[2] = 50270
    values[3] = "ABC"
    values[9] = 10
    values[23] = 100
    values[51] = 20
    values[65] = 200

    rows = list(budget_items_from_values(values, detailed=False))

    assert len(rows) == 12
    assert rows[0]["codigo_sku"] == "50270"
    assert rows[0]["sellin_quantidade"] == Decimal("10.0000")
    assert rows[0]["sellin_valor_rs"] == Decimal("100.0000")
    assert rows[0]["sellout_quantidade"] == Decimal("20.0000")
    assert rows[0]["sellout_valor_rs"] == Decimal("200.0000")


def test_price_file_uses_normalized_channel_and_month(tmp_path) -> None:
    path = tmp_path / "preco.xlsx"
    workbook = Workbook()
    worksheet = workbook.active
    worksheet.append(
        [
            "Canal",
            "UF",
            "Rede",
            "Código",
            "Material",
            "Marca",
            "Mês",
            "Tipo",
            "Canal",
            "Mês",
            "Sell In",
            "Sell Out",
        ]
    )
    worksheet.append(
        ["REDE", "SP", "-", 50270, "ABC", "ABC", "Janeiro", "SKU Ativo", "REDES", "Jan.2026", 5, 6]
    )
    workbook.save(path)

    rows = list(iter_price_rows(path))

    assert rows[0][2]["canal"] == "Redes"
    assert rows[0][2]["rede"] is None
    assert rows[0][2]["mes"] == 1
    assert rows[0][2]["preco_sellout"] == Decimal("6.000000")


def test_sellin_mirror_uses_channel_summary() -> None:
    assert should_mirror_sellin_to_sellout(
        normalize_business_value("canal", "Independente ED"), "Regional Nordeste"
    ) is True
    assert should_mirror_sellin_to_sellout(
        normalize_business_value("canal", "Redes"), "Redes"
    ) is False
    assert should_mirror_sellin_to_sellout(
        normalize_business_value("canal", "Independente ED"), "Redes"
    ) is False
    assert should_mirror_sellin_to_sellout(
        normalize_business_value("canal", "Independente OL"), "Regional Nordeste"
    ) is False
    assert should_mirror_sellin_to_sellout(None) is False
