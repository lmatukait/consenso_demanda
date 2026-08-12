from collections import defaultdict
from collections.abc import Iterator
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

from openpyxl import load_workbook
from pyxlsb import open_workbook
from sqlalchemy import delete, insert, select
from sqlalchemy.orm import Session

from app.importers.bases.normalization import (
    clean_string,
    parse_decimal,
    parse_month,
    parse_month_year,
)
from app.models.entities import (
    CenarioAjusteDivisional,
    DimCanal,
    DimCategoria,
    DimDivisional,
    DimMarca,
    DimProduto,
    DimRede,
    DimUf,
    ImportacaoArquivo,
    ImportacaoErro,
    ParametroBaseIm,
    ParametroMesesEstoque,
    ParametroOrcamento,
    ParametroPhase,
    ParametroPreco,
    StgBaseIm,
    StgMesesEstoque,
    StgOrcamento,
    StgPhase,
    StgPreco,
)

BATCH_SIZE = 2000


def utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def iter_base_im_rows(path: Path) -> Iterator[tuple[int, str, dict]]:
    workbook = load_workbook(path, read_only=True, data_only=True)
    try:
        worksheet = workbook[workbook.sheetnames[0]]
        rows = worksheet.iter_rows(values_only=True)
        headers = next(rows)
        month_columns = {
            index: parsed
            for index, value in enumerate(headers)
            if (parsed := parse_month_year(value)) is not None
        }
        for row_number, values in enumerate(rows, start=2):
            codigo = clean_string(_value(values, 1))
            if not codigo:
                continue
            base = {
                "codigo_sku": codigo,
                "material": clean_string(_value(values, 0)),
                "canal": _normalize_channel(_value(values, 2)),
                "marca": clean_string(_value(values, 3)),
                "submarca": clean_string(_value(values, 4)),
                "categoria": clean_string(_value(values, 5)),
            }
            for index, (year, month) in month_columns.items():
                value = parse_decimal(_value(values, index))
                if value is not None:
                    yield row_number, worksheet.title, {
                        **base,
                        "ano": year,
                        "mes": month,
                        "valor": value,
                    }
    finally:
        workbook.close()


def iter_phase_rows(path: Path) -> Iterator[tuple[int, str, dict]]:
    workbook = load_workbook(path, read_only=True, data_only=True)
    try:
        worksheet = workbook[workbook.sheetnames[0]]
        rows = worksheet.iter_rows(values_only=True)
        years = next(rows)
        months = next(rows)
        month_columns = {}
        for index, (year, month_name) in enumerate(zip(years, months, strict=False)):
            month = parse_month(month_name)
            if year and month:
                month_columns[index] = (int(year), month)
        for row_number, values in enumerate(rows, start=3):
            marca = clean_string(_value(values, 0))
            if not marca:
                continue
            for index, (year, month) in month_columns.items():
                percentage = parse_decimal(_value(values, index), precision=8)
                if percentage is not None:
                    yield row_number, worksheet.title, {
                        "marca": marca,
                        "ano": year,
                        "mes": month,
                        "percentual": percentage,
                    }
    finally:
        workbook.close()


def iter_meses_estoque_rows(path: Path) -> Iterator[tuple[int, str, dict]]:
    workbook = load_workbook(path, read_only=True, data_only=True)
    try:
        worksheet = workbook[workbook.sheetnames[0]]
        rows = worksheet.iter_rows(values_only=True)
        headers = next(rows)
        month_columns = {
            index: month
            for index, value in enumerate(headers)
            if (month := parse_month(value)) is not None
        }
        for row_number, values in enumerate(rows, start=2):
            divisional = clean_string(_value(values, 0))
            canal = _normalize_channel(_value(values, 1))
            marca = clean_string(_value(values, 2))
            if not divisional or not canal or not marca:
                continue
            base = {
                "divisional": divisional,
                "canal": canal,
                "marca": marca,
                "curva": clean_string(_value(values, 3)),
            }
            for index, month in month_columns.items():
                value = parse_decimal(_value(values, index))
                if value is not None:
                    yield row_number, worksheet.title, {
                        **base,
                        "mes": month,
                        "meses_estoque": value,
                    }
    finally:
        workbook.close()


def iter_budget_rows(path: Path) -> Iterator[tuple[int, str, dict]]:
    with open_workbook(path) as workbook:
        for sheet_name in workbook.sheets:
            detailed = "Rede|UF|SKU" in sheet_name
            with workbook.get_sheet(sheet_name) as worksheet:
                rows = worksheet.rows()
                for _ in range(4):
                    next(rows, None)
                for row_number, row in enumerate(rows, start=5):
                    values = [cell.v for cell in row]
                    for item in budget_items_from_values(values, detailed=detailed):
                        yield row_number, sheet_name, item


def budget_items_from_values(values, *, detailed: bool) -> Iterator[dict]:
    code_index = 6 if detailed else 2
    codigo = clean_string(_value(values, code_index))
    if not codigo:
        return
    if detailed:
        base = {
            "nivel": "detalhado",
            "nome_centro": clean_string(_value(values, 0)),
            "canal": _normalize_channel(_value(values, 1)),
            "uf": _normalize_uf(_value(values, 2)),
            "rede": _clean_dimension(_value(values, 3)),
            "divisional": clean_string(_value(values, 4)),
            "material": clean_string(_value(values, 5)),
            "codigo_sku": codigo,
            "marca": clean_string(_value(values, 7)),
            "submarca": clean_string(_value(values, 8)),
            "categoria": clean_string(_value(values, 9)),
            "lancamento": clean_string(_value(values, 10)),
            "classificacao": clean_string(_value(values, 11)),
        }
        starts = (13, 27, 55, 69)
    else:
        base = {
            "nivel": "sku",
            "nome_centro": None,
            "canal": None,
            "uf": None,
            "rede": None,
            "divisional": None,
            "material": clean_string(_value(values, 1)),
            "codigo_sku": codigo,
            "marca": clean_string(_value(values, 3)),
            "submarca": clean_string(_value(values, 4)),
            "categoria": clean_string(_value(values, 5)),
            "lancamento": clean_string(_value(values, 6)),
            "classificacao": clean_string(_value(values, 7)),
        }
        starts = (9, 23, 51, 65)
    for offset in range(12):
        yield {
            **base,
            "ano": 2026,
            "mes": offset + 1,
            "sellin_quantidade": parse_decimal(_value(values, starts[0] + offset)),
            "sellin_valor_rs": parse_decimal(_value(values, starts[1] + offset)),
            "sellout_quantidade": parse_decimal(_value(values, starts[2] + offset)),
            "sellout_valor_rs": parse_decimal(_value(values, starts[3] + offset)),
        }


def iter_price_rows(path: Path) -> Iterator[tuple[int, str, dict]]:
    workbook = load_workbook(path, read_only=True, data_only=True)
    try:
        worksheet = workbook[workbook.sheetnames[0]]
        for row_number, values in enumerate(
            worksheet.iter_rows(min_row=2, values_only=True), start=2
        ):
            codigo = clean_string(_value(values, 3))
            parsed = parse_month_year(_value(values, 9))
            canal = _normalize_channel(_value(values, 8) or _value(values, 0))
            if not codigo or parsed is None or not canal:
                continue
            year, month = parsed
            yield row_number, worksheet.title, {
                "canal": canal,
                "uf": _normalize_uf(_value(values, 1)),
                "rede": _clean_dimension(_value(values, 2)),
                "codigo_sku": codigo,
                "material": clean_string(_value(values, 4)),
                "marca": clean_string(_value(values, 5)),
                "tipo": clean_string(_value(values, 7)),
                "ano": year,
                "mes": month,
                "preco_sellin": parse_decimal(_value(values, 10), precision=6),
                "preco_sellout": parse_decimal(_value(values, 11), precision=6),
            }
    finally:
        workbook.close()


class SupplementalBasesImporter:
    def __init__(self, db: Session, dimensions, usuario: str | None = None):
        self.db = db
        self.dimensions = dimensions
        self.usuario = usuario

    def run(
        self, folder: Path, filenames: set[str] | None = None
    ) -> list[ImportacaoArquivo]:
        importers = (
            ("base_im.xlsx", self._import_base_im),
            ("phase.xlsx", self._import_phase),
            ("meses_estoque.xlsx", self._import_meses_estoque),
            ("orcamento.xlsb", self._import_budget),
            ("Preço - Consenso Demanda.xlsx", self._import_prices),
        )
        return [
            importer(folder / filename)
            for filename, importer in importers
            if filenames is None or filename in filenames
        ]

    def _record(self, path: Path) -> ImportacaoArquivo:
        record = ImportacaoArquivo(
            nome_arquivo=path.name,
            caminho_arquivo=str(path),
            status="processando",
            usuario=self.usuario,
        )
        self.db.add(record)
        self.db.flush()
        return record

    def _finish(self, record: ImportacaoArquivo, total: int, errors: int) -> ImportacaoArquivo:
        record.status = "concluida" if errors == 0 else "concluida_com_erros"
        record.total_linhas = total
        record.total_erros = errors
        record.finalizado_em = utcnow()
        self.db.commit()
        return record

    def _failure(self, record, total: int, errors: int, exc: Exception):
        self.db.rollback()
        record = self.db.merge(record)
        record.status = "erro"
        record.total_linhas = total
        record.total_erros = errors + 1
        record.mensagem = f"{exc.__class__.__name__}: {exc}"[:4000]
        record.finalizado_em = utcnow()
        self.db.commit()
        raise exc

    def _row_error(self, record, sheet: str, row: int, exc: Exception) -> None:
        self.db.add(
            ImportacaoErro(
                importacao_id=record.id,
                aba=sheet,
                linha=row,
                mensagem=f"{exc.__class__.__name__}: {exc}"[:4000],
            )
        )

    def _product(self, item: dict):
        product = self.dimensions._dimension(
            DimProduto, "codigo_sku", item.get("codigo_sku")
        )
        if product is None:
            raise ValueError("Codigo SKU ausente")
        product.material = product.material or item.get("material")
        brand = self.dimensions._dimension(DimMarca, "nome", item.get("marca"))
        category = self.dimensions._dimension(
            DimCategoria, "nome", item.get("categoria")
        )
        product.marca_id = product.marca_id or (brand.id if brand else None)
        product.categoria_id = product.categoria_id or (
            category.id if category else None
        )
        product.submarca = product.submarca or item.get("submarca")
        return product

    def _dimension_id(self, model, field: str, value):
        return self.dimensions._dimension_id(model, field, value)

    def _import_base_im(self, path: Path) -> ImportacaoArquivo:
        record = self._record(path)
        total = errors = 0
        staging = []
        target = []
        try:
            self.db.execute(delete(StgBaseIm).where(StgBaseIm.arquivo_origem == path.name))
            self.db.execute(delete(ParametroBaseIm))
            for row_number, sheet, item in iter_base_im_rows(path):
                try:
                    product = self._product(item)
                    canal_id = self._dimension_id(DimCanal, "nome", item["canal"])
                    staging.append(
                        {
                            "importacao_id": record.id,
                            "arquivo_origem": path.name,
                            "aba_origem": sheet,
                            "linha_origem": row_number,
                            **item,
                        }
                    )
                    target.append(
                        {
                            "produto_id": product.id,
                            "canal_id": canal_id,
                            "ano": item["ano"],
                            "mes": item["mes"],
                            "valor": item["valor"],
                            "importacao_id": record.id,
                        }
                    )
                    total += 1
                    self._flush(StgBaseIm, staging, ParametroBaseIm, target)
                except Exception as exc:
                    errors += 1
                    self._row_error(record, sheet, row_number, exc)
            self._flush(StgBaseIm, staging, ParametroBaseIm, target, force=True)
            return self._finish(record, total, errors)
        except Exception as exc:
            return self._failure(record, total, errors, exc)

    def _import_phase(self, path: Path) -> ImportacaoArquivo:
        record = self._record(path)
        total = errors = 0
        staging = []
        target = []
        try:
            self.db.execute(delete(StgPhase).where(StgPhase.arquivo_origem == path.name))
            self.db.execute(delete(ParametroPhase))
            for row_number, sheet, item in iter_phase_rows(path):
                try:
                    marca_id = self._dimension_id(DimMarca, "nome", item["marca"])
                    staging.append(
                        {
                            "importacao_id": record.id,
                            "arquivo_origem": path.name,
                            "aba_origem": sheet,
                            "linha_origem": row_number,
                            **item,
                        }
                    )
                    target.append(
                        {
                            "marca_id": marca_id,
                            "ano": item["ano"],
                            "mes": item["mes"],
                            "percentual": item["percentual"],
                            "importacao_id": record.id,
                        }
                    )
                    total += 1
                    self._flush(StgPhase, staging, ParametroPhase, target)
                except Exception as exc:
                    errors += 1
                    self._row_error(record, sheet, row_number, exc)
            self._flush(StgPhase, staging, ParametroPhase, target, force=True)
            return self._finish(record, total, errors)
        except Exception as exc:
            return self._failure(record, total, errors, exc)

    def _import_meses_estoque(self, path: Path) -> ImportacaoArquivo:
        record = self._record(path)
        total = errors = 0
        staging = []
        target = []
        try:
            self.db.execute(
                delete(StgMesesEstoque).where(
                    StgMesesEstoque.arquivo_origem == path.name
                )
            )
            self.db.execute(delete(ParametroMesesEstoque))
            for row_number, sheet, item in iter_meses_estoque_rows(path):
                try:
                    staging.append(
                        {
                            "importacao_id": record.id,
                            "arquivo_origem": path.name,
                            "aba_origem": sheet,
                            "linha_origem": row_number,
                            **item,
                        }
                    )
                    target.append(
                        {
                            "divisional_id": self._dimension_id(
                                DimDivisional, "nome", item["divisional"]
                            ),
                            "canal_id": self._dimension_id(
                                DimCanal, "nome", item["canal"]
                            ),
                            "marca_id": self._dimension_id(
                                DimMarca, "nome", item["marca"]
                            ),
                            "curva": item["curva"],
                            "mes": item["mes"],
                            "meses_estoque": item["meses_estoque"],
                            "importacao_id": record.id,
                        }
                    )
                    total += 1
                    self._flush(
                        StgMesesEstoque,
                        staging,
                        ParametroMesesEstoque,
                        target,
                    )
                except Exception as exc:
                    errors += 1
                    self._row_error(record, sheet, row_number, exc)
            self._flush(
                StgMesesEstoque,
                staging,
                ParametroMesesEstoque,
                target,
                force=True,
            )
            return self._finish(record, total, errors)
        except Exception as exc:
            return self._failure(record, total, errors, exc)

    def _import_budget(self, path: Path) -> ImportacaoArquivo:
        record = self._record(path)
        total = errors = 0
        staging = []
        target = []
        budget_totals = defaultdict(lambda: [Decimal("0")] * 4)
        try:
            self.db.execute(
                delete(StgOrcamento).where(StgOrcamento.arquivo_origem == path.name)
            )
            self.db.execute(delete(ParametroOrcamento))
            for row_number, sheet, item in iter_budget_rows(path):
                try:
                    product = self._product(item)
                    target_item = {
                        "produto_id": product.id,
                        "rede_id": self._dimension_id(DimRede, "nome", item["rede"]),
                        "canal_id": self._dimension_id(
                            DimCanal, "nome", item["canal"]
                        ),
                        "divisional_id": self._dimension_id(
                            DimDivisional, "nome", item["divisional"]
                        ),
                        "uf_id": self._dimension_id(DimUf, "sigla", item["uf"]),
                        "nivel": item["nivel"],
                        "nome_centro": item["nome_centro"],
                        "ano": item["ano"],
                        "mes": item["mes"],
                        "sellin_quantidade": item["sellin_quantidade"],
                        "sellin_valor_rs": item["sellin_valor_rs"],
                        "sellout_quantidade": item["sellout_quantidade"],
                        "sellout_valor_rs": item["sellout_valor_rs"],
                        "importacao_id": record.id,
                    }
                    staging.append(
                        {
                            "importacao_id": record.id,
                            "arquivo_origem": path.name,
                            "aba_origem": sheet,
                            "linha_origem": row_number,
                            **item,
                        }
                    )
                    target.append(target_item)
                    if item["nivel"] == "detalhado":
                        key = (
                            (item["canal"] or "").casefold(),
                            (item["divisional"] or "").casefold(),
                            item["codigo_sku"].casefold(),
                            item["ano"],
                            item["mes"],
                        )
                        for index, field in enumerate(
                            (
                                "sellin_quantidade",
                                "sellin_valor_rs",
                                "sellout_quantidade",
                                "sellout_valor_rs",
                            )
                        ):
                            budget_totals[key][index] += item[field] or Decimal("0")
                    total += 1
                    self._flush(StgOrcamento, staging, ParametroOrcamento, target)
                except Exception as exc:
                    errors += 1
                    self._row_error(record, sheet, row_number, exc)
            self._flush(
                StgOrcamento, staging, ParametroOrcamento, target, force=True
            )
            synced = self._sync_scenario_budgets(budget_totals)
            record.mensagem = f"{synced} ajustes colaborativos sincronizados."
            return self._finish(record, total, errors)
        except Exception as exc:
            return self._failure(record, total, errors, exc)

    def _import_prices(self, path: Path) -> ImportacaoArquivo:
        record = self._record(path)
        total = errors = 0
        staging = []
        target = []
        try:
            self.db.execute(delete(StgPreco).where(StgPreco.arquivo_origem == path.name))
            self.db.execute(delete(ParametroPreco))
            for row_number, sheet, item in iter_price_rows(path):
                try:
                    product = self._product(item)
                    canal_id = self._dimension_id(DimCanal, "nome", item["canal"])
                    staging.append(
                        {
                            "importacao_id": record.id,
                            "arquivo_origem": path.name,
                            "aba_origem": sheet,
                            "linha_origem": row_number,
                            **item,
                        }
                    )
                    target.append(
                        {
                            "produto_id": product.id,
                            "rede_id": self._dimension_id(
                                DimRede, "nome", item["rede"]
                            ),
                            "canal_id": canal_id,
                            "uf_id": self._dimension_id(DimUf, "sigla", item["uf"]),
                            "ano": item["ano"],
                            "mes": item["mes"],
                            "tipo": item["tipo"],
                            "preco_sellin": item["preco_sellin"],
                            "preco_sellout": item["preco_sellout"],
                            "importacao_id": record.id,
                        }
                    )
                    total += 1
                    self._flush(StgPreco, staging, ParametroPreco, target)
                except Exception as exc:
                    errors += 1
                    self._row_error(record, sheet, row_number, exc)
            self._flush(StgPreco, staging, ParametroPreco, target, force=True)
            return self._finish(record, total, errors)
        except Exception as exc:
            return self._failure(record, total, errors, exc)

    def _flush(
        self,
        staging_model,
        staging: list[dict],
        target_model,
        target: list[dict],
        *,
        force: bool = False,
    ) -> None:
        if not staging or (not force and len(staging) < BATCH_SIZE):
            return
        self.db.execute(insert(staging_model), staging)
        self.db.execute(insert(target_model), target)
        staging.clear()
        target.clear()

    def _sync_scenario_budgets(self, totals) -> int:
        synced = 0
        adjustments = self.db.scalars(select(CenarioAjusteDivisional))
        index_for = {
            ("sellin", "qtde"): 0,
            ("sellin", "rs"): 1,
            ("sellout", "qtde"): 2,
            ("sellout", "rs"): 3,
        }
        for adjustment in adjustments:
            key = (
                (adjustment.canal or "").casefold(),
                (adjustment.divisional or "").casefold(),
                (adjustment.codigo_sku or "").casefold(),
                adjustment.ano,
                adjustment.mes,
            )
            values = totals.get(key)
            index = index_for.get(
                (adjustment.tipo_indicador, adjustment.tipo_medida)
            )
            if values is not None and index is not None:
                adjustment.valor_orcamento = values[index]
                synced += 1
        return synced


def _value(values, index: int):
    return values[index] if index < len(values) else None


def _normalize_channel(value) -> str | None:
    text = clean_string(value)
    if not text:
        return None
    normalized = text.casefold()
    if normalized in {"rede", "redes"}:
        return "Redes"
    if normalized == "opl":
        return "OPL"
    if normalized == "ed":
        return "ED"
    if normalized == "independente":
        return "INDEPENDENTE"
    return text


def _normalize_uf(value) -> str | None:
    text = clean_string(value)
    return text.upper()[:2] if text and text != "-" else None


def _clean_dimension(value) -> str | None:
    text = clean_string(value)
    return None if text == "-" else text
