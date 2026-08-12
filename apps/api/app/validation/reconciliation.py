import argparse
from dataclasses import asdict, dataclass
from decimal import Decimal
from pathlib import Path
from uuid import UUID

from app.config import get_settings
from app.database import SessionLocal, get_engine
from app.services.painel import montar_painel_matriz
from app.validation.expected_values import read_panel_expected, read_panel_selection
from app.validation.reports import write_reconciliation_reports
from app.validation.workbook_reader import WorkbookReader


@dataclass(frozen=True)
class Tolerances:
    absolute: Decimal
    relative: Decimal
    percent: Decimal

    @classmethod
    def from_settings(cls):
        settings = get_settings()
        return cls(
            absolute=Decimal(str(settings.reconciliation_abs_tolerance)),
            relative=Decimal(str(settings.reconciliation_relative_tolerance)),
            percent=Decimal(str(settings.reconciliation_percent_tolerance)),
        )


@dataclass(frozen=True)
class Difference:
    cenario: str
    aba_referencia: str
    bloco: str
    linha: str
    coluna_mes: str
    filtros: str
    valor_esperado: Decimal | None
    valor_calculado: Decimal | None
    diferenca_absoluta: Decimal | None
    diferenca_percentual: Decimal | None
    severidade: str
    provavel_causa: str

    def to_dict(self) -> dict:
        return asdict(self)


def compare_value(
    *,
    scenario: str,
    sheet: str,
    block: str,
    row: str,
    column: str,
    expected,
    calculated,
    filters: str = "",
    tolerances: Tolerances | None = None,
    is_percent: bool = False,
    probable_cause: str | None = None,
) -> Difference:
    tolerances = tolerances or Tolerances.from_settings()
    expected_dec = _decimal(expected)
    calculated_dec = _decimal(calculated)
    if expected_dec is None or calculated_dec is None:
        return Difference(
            scenario,
            sheet,
            block,
            row,
            column,
            filters,
            expected_dec,
            calculated_dec,
            None,
            None,
            "alta",
            probable_cause or "Valor ausente no workbook ou no sistema.",
        )
    absolute = abs(calculated_dec - expected_dec)
    relative = None if expected_dec == 0 else absolute / abs(expected_dec)
    limit = tolerances.percent if is_percent else tolerances.absolute
    ok = absolute <= limit or (relative is not None and relative <= tolerances.relative)
    severity = "ok" if ok else ("alta" if relative is None or relative > Decimal("0.05") else "media")
    cause = (
        ""
        if ok
        else probable_cause
        or "Mapeamento de bloco, filtro, periodo ou regra de calculo divergente."
    )
    return Difference(
        scenario,
        sheet,
        block,
        row,
        column,
        filters,
        expected_dec,
        calculated_dec,
        absolute,
        relative,
        severity,
        cause,
    )


def reconcile_panel(workbook_path: Path, matrix: dict, scenario: str) -> list[Difference]:
    expected = read_panel_expected(workbook_path)
    calculated_rows = {row["label"]: row["cells"] for row in matrix["value_rows"]}
    differences = []
    for label, expected_cells in expected.items():
        cells = calculated_rows.get(label, {})
        for column, expected_value in expected_cells.items():
            calculated = cells.get(column, {}).get("raw_value")
            differences.append(
                compare_value(
                    scenario=scenario,
                    sheet="Painel",
                    block="matriz_principal",
                    row=label,
                    column=column,
                    expected=expected_value,
                    calculated=calculated,
                    filters=str(matrix.get("metadata", {}).get("filtros", {})),
                    probable_cause=_panel_probable_cause(label),
                )
            )
    return differences


def main() -> int:
    parser = argparse.ArgumentParser(description="Reconcilia o portal com o workbook original.")
    parser.add_argument("--workbook", type=Path, required=True)
    parser.add_argument("--scenario-id", type=UUID)
    parser.add_argument("--output", type=Path, default=get_settings().reconciliation_dir)
    parser.add_argument("--ano", type=int, default=2026)
    parser.add_argument("--mes-corte", type=int, default=get_settings().calculation_cutoff_month)
    args = parser.parse_args()

    health = WorkbookReader(args.workbook).workbook_health()
    selection = read_panel_selection(args.workbook)
    differences = []
    if args.scenario_id:
        get_engine()
        with SessionLocal() as db:
            matrix = montar_painel_matriz(
                db,
                args.scenario_id,
                ano=args.ano,
                mes_corte=args.mes_corte,
                canal=selection["canal"],
                divisional=selection["divisional"],
                marca=selection["marca"],
                sku=selection["material"],
                medida=selection["medida"],
                unidade=selection["unidade"],
            )
        differences = reconcile_panel(args.workbook, matrix, str(args.scenario_id))
    write_reconciliation_reports(args.output, differences, health, selection)
    return 1 if any(item.severidade in {"alta", "media"} for item in differences) else 0


def _decimal(value) -> Decimal | None:
    if value is None:
        return None
    return value if isinstance(value, Decimal) else Decimal(str(value))


def _panel_probable_cause(label: str) -> str:
    if label in {"2023", "2024", "2025"}:
        return (
            "As bases operacionais separadas divergem das abas historicas do workbook "
            "ou nao contem todo o periodo comparado."
        )
    if label in {"Real.+FCT", "Real.+I.M."}:
        return (
            "O resultado operacional ainda nao materializa integralmente Phase, estoque "
            "projetado, Base IM e pesos no grao da planilha."
        )
    if label == "2027":
        return "Phase 2027 e seus parametros ainda dependem de blocos internos do workbook."
    if label == "Colaborativa":
        return (
            "A colaborativa do portal usa ajustes persistidos; o workbook aplica filtros, "
            "pesos e regras granulares adicionais."
        )
    if label == "Orç. 2026":
        return (
            "Os blocos completos de orcamento e preco do workbook ainda nao possuem fonte "
            "operacional independente."
        )
    return "Mapeamento de bloco, filtro, periodo ou regra de calculo divergente."


if __name__ == "__main__":
    raise SystemExit(main())
