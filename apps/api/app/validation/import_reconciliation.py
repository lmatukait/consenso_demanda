import argparse
import csv
from collections import defaultdict
from decimal import Decimal
from pathlib import Path

from openpyxl import load_workbook

from app.config import get_settings
from app.importers.bases.base_importer import (
    iter_normalized_rows,
    iter_worksheet_rows,
)
from app.importers.bases.mapping import BASE_DEFINITIONS
from app.importers.bases.normalization import parse_decimal, parse_month
from app.validation.reconciliation import Tolerances

ORIGINAL_SHEETS = {
    "sellin_25_26.xlsx": "SellIn R$|Qtde",
    "sellin_23_24.xlsx": "SellIn R$|Qtde 23|24",
    "sellout_opl.xlsx": "SellOut R$|Qtde - OPL",
    "sellout_redes.xlsx": "SellOut R$ - Redes",
    "sellout_qtd_redes.xlsx": "SellOut Qtde - Redes",
    "estoque_redes.xlsx": "Estoque Qtde - Redes",
    "estoque_opl.xlsx": "Estoque Qtde - OPL",
    "positivacao_sellin.xlsx": "Positivação",
    "positivacao_sellout.xlsx": "Positivação",
    "positivacao_redes.xlsx": "Positivação - Redes",
}


def aggregate_rows(rows, value_fields: tuple[str, ...]) -> dict[tuple, Decimal]:
    totals = defaultdict(lambda: Decimal("0"))
    for _, _, item in rows:
        for field in value_fields:
            value = item.get(field)
            if value is not None:
                totals[(item.get("ano"), item.get("mes"), field)] += Decimal(str(value))
    return dict(totals)


def reconcile_imports(workbook_path: Path, bases_dir: Path, output_dir: Path) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)
    workbook = load_workbook(workbook_path, read_only=True, data_only=True)
    summaries = []
    grouped_reports = defaultdict(list)
    tolerances = Tolerances.from_settings()
    try:
        for definition in BASE_DEFINITIONS:
            sheet_name = ORIGINAL_SHEETS.get(definition.filename)
            value_fields = (
                ("valor_rs", "quantidade")
                if definition.fact_kind in {"sellin", "sellout"}
                and definition.filename not in {"sellout_redes.xlsx", "sellout_qtd_redes.xlsx"}
                else (definition.value_field,)
            )
            imported = aggregate_rows(
                iter_normalized_rows(bases_dir / definition.filename, definition),
                value_fields,
            )
            if definition.filename in {
                "positivacao_sellin.xlsx",
                "positivacao_sellout.xlsx",
            }:
                original = _aggregate_positivacao_block(
                    workbook[sheet_name],
                    expected_type=(
                        "sellout"
                        if definition.filename == "positivacao_sellout.xlsx"
                        else "sellin"
                    ),
                )
            else:
                original = aggregate_rows(
                    iter_worksheet_rows(
                        workbook[sheet_name],
                        definition,
                        f"{workbook_path.name}:{sheet_name}",
                    ),
                    value_fields,
                )
            report_kind = definition.fact_kind
            keys = sorted(set(original) | set(imported), key=lambda item: str(item))
            divergent = 0
            for key in keys:
                expected = original.get(key)
                actual = imported.get(key)
                difference = None if expected is None or actual is None else actual - expected
                relative = (
                    None
                    if expected in (None, Decimal("0")) or difference is None
                    else difference / abs(expected)
                )
                ok = (
                    expected is not None
                    and actual is not None
                    and (
                        abs(difference) <= tolerances.absolute
                        or (
                            relative is not None
                            and abs(relative) <= tolerances.relative
                        )
                    )
                )
                status = "OK" if ok else ("Ausente" if expected is None or actual is None else "Divergente")
                divergent += status != "OK"
                grouped_reports[report_kind].append(
                    {
                        "fonte_original": sheet_name,
                        "novo_arquivo": definition.filename,
                        "chave_comparacao": f"ano={key[0]};mes={key[1]};campo={key[2]}",
                        "valor_original": expected,
                        "valor_importado": actual,
                        "diferenca": difference,
                        "diferenca_percentual": relative,
                        "status": status,
                    }
                )
            summaries.append(
                f"- {definition.filename}: {len(keys)} comparacoes, {divergent} divergencias."
            )
    finally:
        workbook.close()

    for kind in ("sellin", "sellout", "estoque", "positivacao"):
        path = output_dir / f"import_{kind}.csv"
        rows = grouped_reports[kind]
        with path.open("w", newline="", encoding="utf-8-sig") as handle:
            writer = csv.DictWriter(
                handle,
                fieldnames=[
                    "fonte_original",
                    "novo_arquivo",
                    "chave_comparacao",
                    "valor_original",
                    "valor_importado",
                    "diferenca",
                    "diferenca_percentual",
                    "status",
                ],
            )
            writer.writeheader()
            writer.writerows(rows)
    (output_dir / "import_summary.md").write_text(
        "# Reconciliacao das bases\n\n" + "\n".join(summaries) + "\n",
        encoding="utf-8",
    )


def _aggregate_positivacao_block(
    worksheet, *, expected_type: str
) -> dict[tuple, Decimal]:
    totals = defaultdict(lambda: Decimal("0"))
    for values in worksheet.iter_rows(min_row=2, values_only=True):
        if len(values) <= 6:
            continue
        if str(values[0] or "").strip().casefold() != expected_type:
            continue
        year = values[1]
        month = parse_month(values[2])
        value = parse_decimal(values[6])
        if year and month and value is not None:
            totals[(int(year), month, "positivacao")] += value
    return dict(totals)


def main() -> int:
    parser = argparse.ArgumentParser(description="Compara bases separadas com as abas originais.")
    parser.add_argument("--workbook", type=Path, required=True)
    parser.add_argument("--bases", type=Path, default=get_settings().bases_dir)
    parser.add_argument("--output", type=Path, default=get_settings().reconciliation_dir)
    args = parser.parse_args()
    reconcile_imports(args.workbook, args.bases, args.output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
