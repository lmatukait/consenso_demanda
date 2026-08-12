from decimal import Decimal
from pathlib import Path

from app.validation.workbook_reader import WorkbookReader

PANEL_COLUMNS = {
    "jan": "E",
    "fev": "F",
    "mar": "G",
    "abr": "H",
    "mai": "I",
    "jun": "J",
    "jul": "K",
    "ago": "L",
    "set": "M",
    "out": "N",
    "nov": "O",
    "dez": "P",
    "total": "Q",
    "media": "R",
    "ytd": "T",
    "ytg": "U",
    "tri_1": "W",
    "tri_2": "X",
    "tri_3": "Y",
    "tri_4": "Z",
}


def read_panel_selection(path: Path) -> dict[str, str | None]:
    workbook = WorkbookReader(path).values()
    try:
        worksheet = workbook["Painel"]
        return {
            "canal": _text_or_none(worksheet["B3"].value),
            "divisional": _text_or_none(worksheet["B5"].value),
            "unidade": _text_or_none(worksheet["B7"].value),
            "medida": _text_or_none(worksheet["B9"].value),
            "marca": _text_or_none(worksheet["B11"].value),
            "submarca": _text_or_none(worksheet["B13"].value),
            "material": _text_or_none(worksheet["B15"].value),
        }
    finally:
        workbook.close()


def read_panel_expected(path: Path) -> dict[str, dict[str, Decimal | None]]:
    workbook = WorkbookReader(path).values()
    try:
        worksheet = workbook["Painel"]
        result = {}
        for row in range(19, 27):
            label = str(worksheet[f"D{row}"].value)
            result[label] = {
                key: _decimal_or_none(worksheet[f"{column}{row}"].value)
                for key, column in PANEL_COLUMNS.items()
            }
        return result
    finally:
        workbook.close()


def _decimal_or_none(value) -> Decimal | None:
    if value is None:
        return None
    try:
        return Decimal(str(value))
    except Exception:
        return None


def _text_or_none(value) -> str | None:
    text = str(value or "").strip()
    return text or None
