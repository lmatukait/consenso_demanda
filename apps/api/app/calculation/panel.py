from datetime import datetime
from decimal import Decimal, ROUND_HALF_UP
from uuid import UUID

MONTH_COLUMNS = [
    ("jan", "Jan", 1),
    ("fev", "Fev", 2),
    ("mar", "Mar", 3),
    ("abr", "Abr", 4),
    ("mai", "Mai", 5),
    ("jun", "Jun", 6),
    ("jul", "Jul", 7),
    ("ago", "Ago", 8),
    ("set", "Set", 9),
    ("out", "Out", 10),
    ("nov", "Nov", 11),
    ("dez", "Dez", 12),
]

SUMMARY_COLUMNS = [
    ("total", "Total"),
    ("media", "M\u00e9dia"),
    ("ytd", "YTD"),
    ("ytg", "YTG"),
    ("tri_1", "1\u00ba TRI"),
    ("tri_2", "2\u00ba TRI"),
    ("tri_3", "3\u00ba TRI"),
    ("tri_4", "4\u00ba TRI"),
]

VALUE_ROW_DEFS = [
    ("2023", "year", 2023, "muted"),
    ("2024", "year", 2024, "default"),
    ("2025", "year", 2025, "default"),
    ("Real.+FCT", "scenario_year", 2026, "default"),
    ("Real.+I.M.", "scenario_year", 2026, "default"),
    ("2027", "year", 2027, "muted"),
    ("Colaborativa", "collaborative", 2026, "collaborative"),
    ("Or\u00e7. 2026", "budget", 2026, "budget"),
]


def montar_matriz_painel(
    monthly_values: dict[int, dict[int, Decimal]],
    collaborative_values: dict[int, Decimal] | None = None,
    fct_values: dict[int, Decimal] | None = None,
    ma_values: dict[int, Decimal] | None = None,
    budget_values: dict[int, Decimal] | None = None,
    *,
    cenario_id: UUID | str,
    mes_corte: int = 4,
    filtros: dict[str, object] | None = None,
    kind: str = "quantity",
    scenario_year: int = 2026,
    ultima_atualizacao: datetime | None = None,
) -> dict[str, object]:
    mes_corte = min(max(int(mes_corte), 1), 12)
    collaborative_values = collaborative_values or {}
    fct_values = fct_values or monthly_values.get(scenario_year, {})
    ma_values = ma_values or fct_values
    budget_values = budget_values or {}
    columns = [{"key": "label", "label": "Ano/M\u00eas"}]
    columns.extend({"key": key, "label": label} for key, label, _ in MONTH_COLUMNS)
    columns.extend({"key": key, "label": label} for key, label in SUMMARY_COLUMNS)

    row_sources: dict[str, dict[int, Decimal]] = {}
    value_rows = []
    for label, source, source_year, css_class in VALUE_ROW_DEFS:
        year = scenario_year if source_year == 2026 else source_year
        if source == "collaborative":
            months = collaborative_values
        elif label == "Real.+FCT":
            months = fct_values
        elif label == "Real.+I.M.":
            months = ma_values
        elif source == "budget":
            months = budget_values
        else:
            months = monthly_values.get(year, {})
        row_sources[label] = months
        value_rows.append(_build_value_row(label, months, mes_corte, kind, css_class))

    variation_rows = [
        _build_variation_row("24 vs 23", row_sources["2024"], row_sources["2023"], mes_corte),
        _build_variation_row("25 vs 24", row_sources["2025"], row_sources["2024"], mes_corte),
        _build_variation_row("Real.+FCT", row_sources["Real.+FCT"], row_sources["2025"], mes_corte),
        _build_variation_row("Or\u00e7amento", row_sources["Or\u00e7. 2026"], row_sources["2025"], mes_corte),
    ]

    return {
        "columns": columns,
        "value_rows": value_rows,
        "variation_rows": variation_rows,
        "metadata": {
            "scenario_id": str(cenario_id),
            "mes_corte": mes_corte,
            "filtros": filtros or {},
            "ultima_atualizacao": ultima_atualizacao.isoformat() if ultima_atualizacao else None,
        },
    }


def calcular_metricas_periodo(months: dict[int, Decimal], mes_corte: int) -> dict[str, Decimal]:
    normalized = {month: _decimal(months.get(month)) for month in range(1, 13)}
    return {
        **{key: normalized[month] for key, _, month in MONTH_COLUMNS},
        "total": sum(normalized.values(), Decimal("0")),
        "media": sum(normalized.values(), Decimal("0")) / Decimal("12"),
        "ytd": sum((value for month, value in normalized.items() if month <= mes_corte), Decimal("0")),
        "ytg": sum((value for month, value in normalized.items() if month > mes_corte), Decimal("0")),
        "tri_1": sum((normalized[month] for month in (1, 2, 3)), Decimal("0")),
        "tri_2": sum((normalized[month] for month in (4, 5, 6)), Decimal("0")),
        "tri_3": sum((normalized[month] for month in (7, 8, 9)), Decimal("0")),
        "tri_4": sum((normalized[month] for month in (10, 11, 12)), Decimal("0")),
    }


def calcular_variacao_percentual(valor_atual: Decimal | int | float | str | None, valor_base: Decimal | int | float | str | None) -> Decimal | None:
    atual = _decimal_or_none(valor_atual)
    base = _decimal_or_none(valor_base)
    if atual is None or base is None or base == 0:
        return None
    return (atual / base) - Decimal("1")


def formatar_valor(value: Decimal | None, kind: str = "quantity") -> str:
    if value is None:
        return "-"
    number = _decimal(value)
    abs_value = abs(number)
    if kind == "percent":
        rounded = (number * Decimal("100")).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
        return f"{_format_decimal(rounded, 0)}%"
    if abs_value >= Decimal("1000000"):
        return f"{_format_decimal(number / Decimal('1000000'), 2)}M"
    if abs_value >= Decimal("1000"):
        return f"{_format_decimal(number / Decimal('1000'), 1)}k"
    return _format_decimal(number, 0 if kind == "quantity" else 2)


def trend_for(value: Decimal | None) -> str | None:
    if value is None:
        return None
    if value > 0:
        return "up"
    if value < 0:
        return "down"
    return "neutral"


def _build_value_row(label: str, months: dict[int, Decimal], mes_corte: int, kind: str, css_class: str) -> dict[str, object]:
    metrics = calcular_metricas_periodo(months, mes_corte)
    cells = {key: _cell(value, kind=kind, css_class=_cell_class(key)) for key, value in metrics.items()}
    return {"label": label, "css_class": css_class, "cells": cells}


def _build_variation_row(label: str, current_months: dict[int, Decimal], base_months: dict[int, Decimal], mes_corte: int) -> dict[str, object]:
    current = calcular_metricas_periodo(current_months, mes_corte)
    base = calcular_metricas_periodo(base_months, mes_corte)
    cells = {}
    for key in current:
        variation = calcular_variacao_percentual(current[key], base[key])
        cells[key] = _cell(
            variation,
            kind="percent",
            trend=trend_for(variation),
            css_class=_variation_class(variation, key),
        )
    return {"label": label, "css_class": "variation", "cells": cells}


def _cell(value: Decimal | None, *, kind: str, trend: str | None = None, css_class: str = "") -> dict[str, object]:
    return {
        "raw_value": float(value) if value is not None else None,
        "formatted_value": formatar_valor(value, kind),
        "kind": kind,
        "trend": trend,
        "css_class": css_class,
    }


def _cell_class(key: str) -> str:
    if key in {"total", "media"}:
        return "strong"
    if key in {"ytd", "ytg"}:
        return "split"
    if key.startswith("tri_"):
        return "quarter"
    return ""


def _variation_class(value: Decimal | None, key: str) -> str:
    classes = [_cell_class(key), "trend-neutral" if value in (None, Decimal("0")) else ""]
    if value is not None and value > 0:
        classes.append("trend-up")
    elif value is not None and value < 0:
        classes.append("trend-down")
    return " ".join(part for part in classes if part)


def _decimal(value: Decimal | int | float | str | None) -> Decimal:
    parsed = _decimal_or_none(value)
    return parsed if parsed is not None else Decimal("0")


def _decimal_or_none(value: Decimal | int | float | str | None) -> Decimal | None:
    if value is None:
        return None
    if isinstance(value, Decimal):
        return value
    return Decimal(str(value))


def _format_decimal(value: Decimal, places: int) -> str:
    quantizer = Decimal("1") if places == 0 else Decimal("1").scaleb(-places)
    rounded = value.quantize(quantizer, rounding=ROUND_HALF_UP)
    text = f"{rounded:,.{places}f}"
    return text.replace(",", "X").replace(".", ",").replace("X", ".")
