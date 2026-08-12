from decimal import Decimal

from openpyxl import Workbook

from app.validation.expected_values import read_panel_selection
from app.validation.reconciliation import Tolerances, compare_value


TOLERANCES = Tolerances(
    absolute=Decimal("0.01"),
    relative=Decimal("0.0001"),
    percent=Decimal("0.0001"),
)


def test_reconciliation_accepts_absolute_tolerance() -> None:
    difference = compare_value(
        scenario="teste",
        sheet="Painel",
        block="matriz",
        row="2025",
        column="jan",
        expected="100.00",
        calculated="100.009",
        tolerances=TOLERANCES,
    )
    assert difference.severidade == "ok"


def test_reconciliation_classifies_large_difference() -> None:
    difference = compare_value(
        scenario="teste",
        sheet="Painel",
        block="matriz",
        row="2025",
        column="jan",
        expected="100",
        calculated="80",
        tolerances=TOLERANCES,
    )
    assert difference.severidade == "alta"


def test_reconciliation_marks_missing_value_as_high_severity() -> None:
    difference = compare_value(
        scenario="teste",
        sheet="Painel",
        block="matriz",
        row="2025",
        column="jan",
        expected="100",
        calculated=None,
        tolerances=TOLERANCES,
    )
    assert difference.severidade == "alta"


def test_read_panel_selection_uses_workbook_cells(tmp_path) -> None:
    workbook = Workbook()
    worksheet = workbook.active
    worksheet.title = "Painel"
    worksheet["B3"] = "Redes"
    worksheet["B7"] = "Unid."
    worksheet["B9"] = "SellOut"
    worksheet["B15"] = "53662"
    path = tmp_path / "painel.xlsx"
    workbook.save(path)

    selection = read_panel_selection(path)

    assert selection["canal"] == "Redes"
    assert selection["unidade"] == "Unid."
    assert selection["medida"] == "SellOut"
    assert selection["material"] == "53662"
    assert selection["marca"] is None


def test_reconciliation_uses_specific_probable_cause() -> None:
    difference = compare_value(
        scenario="teste",
        sheet="Painel",
        block="matriz",
        row="2025",
        column="jan",
        expected="100",
        calculated="80",
        tolerances=TOLERANCES,
        probable_cause="Base historica incompleta.",
    )

    assert difference.provavel_causa == "Base historica incompleta."
