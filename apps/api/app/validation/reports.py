import csv
from pathlib import Path


def write_reconciliation_reports(
    output_dir: Path,
    differences,
    workbook_health: dict[str, object],
    panel_selection: dict[str, str | None] | None = None,
) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)
    csv_path = output_dir / "painel_reconciliation.csv"
    fieldnames = [
        "cenario",
        "aba_referencia",
        "bloco",
        "linha",
        "coluna_mes",
        "filtros",
        "valor_esperado",
        "valor_calculado",
        "diferenca_absoluta",
        "diferenca_percentual",
        "severidade",
        "provavel_causa",
    ]
    with csv_path.open("w", newline="", encoding="utf-8-sig") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(item.to_dict() for item in differences)

    divergent = [item for item in differences if item.severidade != "ok"]
    summary = [
        "# Resumo da reconciliacao",
        "",
        f"- Comparacoes: {len(differences)}",
        f"- Divergencias: {len(divergent)}",
        f"- Calc chain presente: {workbook_health.get('has_calc_chain')}",
        f"- Links externos: {workbook_health.get('external_links')}",
        f"- Referencias #REF! em formulas: {workbook_health.get('invalid_formula_references')}",
        f"- Selecao do Painel: {panel_selection or {}}",
        "",
        "Valores cacheados sao usados como oraculo somente quando presentes. Formulas com "
        "`#REF!` ou dependencias externas devem ser validadas manualmente.",
    ]
    (output_dir / "reconciliation_summary.md").write_text(
        "\n".join(summary) + "\n", encoding="utf-8"
    )
