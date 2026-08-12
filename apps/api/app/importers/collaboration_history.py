import argparse
import re
from dataclasses import dataclass
from pathlib import Path
from uuid import UUID

from pyxlsb import open_workbook
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.calculation.rules import calcular_valor_aplicado
from app.database import SessionLocal, get_engine
from app.importers.bases.normalization import clean_string, normalize_header, parse_decimal, parse_int
from app.models.entities import ColaboracaoAjusteDivisional, ColaboracaoCiclo
from app.services.cenarios import obter_cenario, registrar_log, utcnow

MONTH_COLUMNS = {
    9: 1,
    10: 2,
    11: 3,
    12: 4,
    13: 5,
    14: 6,
    15: 7,
    16: 8,
    17: 9,
    18: 10,
    19: 11,
    20: 12,
}
MONTH_NAME_TO_NUMBER = {
    "janeiro": 1,
    "jan": 1,
    "fevereiro": 2,
    "fev": 2,
    "marco": 3,
    "mar": 3,
    "abril": 4,
    "abr": 4,
    "maio": 5,
    "mai": 5,
    "junho": 6,
    "jun": 6,
    "julho": 7,
    "jul": 7,
    "agosto": 8,
    "ago": 8,
    "setembro": 9,
    "set": 9,
    "outubro": 10,
    "out": 10,
    "novembro": 11,
    "nov": 11,
    "dezembro": 12,
    "dez": 12,
}
MONTH_NUMBER_TO_LABEL = {
    1: "Janeiro",
    2: "Fevereiro",
    3: "Março",
    4: "Abril",
    5: "Maio",
    6: "Junho",
    7: "Julho",
    8: "Agosto",
    9: "Setembro",
    10: "Outubro",
    11: "Novembro",
    12: "Dezembro",
}


@dataclass
class ImportSummary:
    sheets: int = 0
    rows_read: int = 0
    collaboration_rows: int = 0
    cells_upserted: int = 0
    cycles_created: int = 0


def import_consolidated_collaboration_history(
    db: Session,
    workbook_path: Path,
    cenario_id: UUID,
    *,
    usuario: str | None = None,
) -> ImportSummary:
    obter_cenario(db, cenario_id)
    summary = ImportSummary()
    cycle_cache: dict[tuple[int, int], ColaboracaoCiclo] = {}

    with open_workbook(workbook_path) as workbook:
        summary.sheets = len(workbook.sheets)
        for sheet_name in workbook.sheets:
            with workbook.get_sheet(sheet_name) as sheet:
                for row_index, row in enumerate(sheet.rows(), start=1):
                    if row_index <= 2:
                        continue
                    summary.rows_read += 1
                    values = [cell.v for cell in row]
                    item = _parse_collaboration_row(values)
                    if item is None:
                        continue
                    summary.collaboration_rows += 1
                    year, cycle_month, canal, divisional, material, codigo_sku, observacao = item
                    cycle_key = (year, cycle_month)
                    ciclo = cycle_cache.get(cycle_key)
                    if ciclo is None:
                        ciclo, created = _get_or_create_imported_cycle(db, year, cycle_month)
                        cycle_cache[cycle_key] = ciclo
                        if created:
                            summary.cycles_created += 1

                    for column_index, month in MONTH_COLUMNS.items():
                        raw_value = values[column_index] if len(values) > column_index else None
                        value = parse_decimal(raw_value)
                        if value is None:
                            continue
                        _upsert_history_cell(
                            db,
                            cenario_id,
                            ciclo,
                            canal,
                            divisional,
                            material,
                            codigo_sku,
                            year,
                            month,
                            value,
                            observacao,
                            usuario,
                        )
                        summary.cells_upserted += 1
                    if summary.cells_upserted and summary.cells_upserted % 1000 == 0:
                        db.commit()

    db.commit()
    return summary


def _parse_collaboration_row(values: list[object]):
    description = clean_string(values[4] if len(values) > 4 else None)
    if not description or "colaboracao comercial" not in normalize_header(description):
        return None
    cycle_month = _parse_cycle_month(description)
    year = parse_int(values[3] if len(values) > 3 else None)
    canal = clean_string(values[5] if len(values) > 5 else None)
    divisional = clean_string(values[6] if len(values) > 6 else None)
    material = clean_string(values[7] if len(values) > 7 else None)
    codigo_sku = clean_string(values[8] if len(values) > 8 else None)
    observacao = clean_string(values[23] if len(values) > 23 else None)
    if not cycle_month or not year or not canal or not divisional or not codigo_sku:
        return None
    return year, cycle_month, canal, divisional, material, codigo_sku, observacao


def _parse_cycle_month(description: str) -> int | None:
    match = re.search(r"ciclo\s+([^)]+)", normalize_header(description))
    if not match:
        return None
    token = match.group(1).split()[0]
    return MONTH_NAME_TO_NUMBER.get(token)


def _get_or_create_imported_cycle(
    db: Session,
    year: int,
    cycle_month: int,
) -> tuple[ColaboracaoCiclo, bool]:
    label = MONTH_NUMBER_TO_LABEL[cycle_month]
    base_name = f"Ciclo {label} {year}"
    name = base_name
    existing_open = db.scalar(
        select(ColaboracaoCiclo).where(
            ColaboracaoCiclo.ano == year,
            ColaboracaoCiclo.nome == base_name,
            ColaboracaoCiclo.status.in_(("rascunho", "aberto")),
        )
    )
    if existing_open is not None:
        name = f"{base_name} - Consolidado"
    existing = db.scalar(
        select(ColaboracaoCiclo).where(
            ColaboracaoCiclo.ano == year,
            ColaboracaoCiclo.nome == name,
        )
    )
    if existing is not None:
        return existing, False
    ciclo = ColaboracaoCiclo(
        nome=name,
        ano=year,
        mes_corte=max(cycle_month - 1, 1),
        mes_inicio_editavel=cycle_month,
        status="fechado",
        bloqueado=True,
    )
    db.add(ciclo)
    db.flush()
    return ciclo, True


def _upsert_history_cell(
    db: Session,
    cenario_id: UUID,
    ciclo: ColaboracaoCiclo,
    canal: str,
    divisional: str,
    material: str | None,
    codigo_sku: str,
    year: int,
    month: int,
    value,
    observacao: str | None,
    usuario: str | None,
) -> None:
    existing = db.scalar(
        select(ColaboracaoAjusteDivisional).where(
            ColaboracaoAjusteDivisional.cenario_id == cenario_id,
            ColaboracaoAjusteDivisional.ciclo_id == ciclo.id,
            ColaboracaoAjusteDivisional.tipo_indicador == "sellout",
            ColaboracaoAjusteDivisional.tipo_medida == "qtde",
            ColaboracaoAjusteDivisional.canal == canal,
            ColaboracaoAjusteDivisional.divisional == divisional,
            ColaboracaoAjusteDivisional.codigo_sku == codigo_sku,
            ColaboracaoAjusteDivisional.ano == year,
            ColaboracaoAjusteDivisional.mes == month,
        )
    )
    if existing is None:
        existing = ColaboracaoAjusteDivisional(
            cenario_id=cenario_id,
            ciclo_id=ciclo.id,
            tipo_indicador="sellout",
            tipo_medida="qtde",
            canal=canal,
            divisional=divisional,
            codigo_sku=codigo_sku,
            material=material,
            ano=year,
            mes=month,
            origem="consolidado_colaborativas_divisionais",
        )
        db.add(existing)

    old_value = existing.valor_contribuicao_comercial
    existing.valor_contribuicao_comercial = value
    existing.valor_final_aplicado = calcular_valor_aplicado(
        observacao,
        True,
        value,
        existing.valor_orcamento,
        existing.valor_base,
    )
    existing.observacao = observacao or "Contribuição Comercial"
    existing.considerar_novo_valor = True
    existing.usuario_alteracao = usuario
    existing.data_alteracao = utcnow()
    if old_value != value:
        registrar_log(
            db,
            cenario_id,
            "colaboracao_ajuste_divisional",
            existing.id,
            "valor_contribuicao_comercial",
            old_value,
            value,
            usuario,
        )


def main() -> int:
    parser = argparse.ArgumentParser(description="Importa histórico consolidado das colaborativas.")
    parser.add_argument("--workbook", type=Path, required=True)
    parser.add_argument("--cenario-id", type=UUID, required=True)
    parser.add_argument("--usuario", default="codex-import")
    args = parser.parse_args()

    get_engine()
    with SessionLocal() as db:
        summary = import_consolidated_collaboration_history(
            db,
            args.workbook,
            args.cenario_id,
            usuario=args.usuario,
        )
    print(
        "sheets={sheets} rows_read={rows_read} collaboration_rows={collaboration_rows} "
        "cells_upserted={cells_upserted} cycles_created={cycles_created}".format(
            **summary.__dict__
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
