import json
from collections.abc import Iterator
from datetime import datetime, timezone
from pathlib import Path

from openpyxl import load_workbook
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.importers.bases.mapping import (
    BASE_DEFINITIONS,
    EXPECTED_FILENAMES,
    BaseDefinition,
)
from app.importers.bases.normalization import (
    canonical_header,
    clean_string,
    normalize_business_value,
    parse_month_year,
    should_mirror_sellin_to_sellout,
)
from app.importers.bases.validation import validate_bases_folder
from app.importers.bases.supplemental_importer import SupplementalBasesImporter
from app.models.entities import (
    DimCanal,
    DimCategoria,
    DimDivisional,
    DimMarca,
    DimProduto,
    DimRede,
    DimRegional,
    DimUf,
    FatoEstoque,
    FatoPositivacao,
    FatoSellin,
    FatoSellout,
    ImportacaoArquivo,
    ImportacaoErro,
)

NETWORK_TYPE_PRIORITY_FILES = {
    "estoque_redes.xlsx",
    "sellout_redes.xlsx",
    "sellout_qtd_redes.xlsx",
}
NETWORK_TYPE_MAPA = "mapa"
NETWORK_TYPE_MDTR = "mdtr"


def utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


class BasesFolderImporter:
    def __init__(self, db: Session, usuario: str | None = None):
        self.db = db
        self.usuario = usuario
        self.cache: dict[tuple[type, str], object] = {}

    def run(
        self, folder: Path, filenames: set[str] | None = None
    ) -> list[ImportacaoArquivo]:
        validate_bases_folder(folder)
        unknown = (filenames or set()) - set(EXPECTED_FILENAMES)
        if unknown:
            raise ValueError(
                "Arquivos de base desconhecidos: " + ", ".join(sorted(unknown))
            )
        results = []
        for definition in BASE_DEFINITIONS:
            if filenames is None or definition.filename in filenames:
                results.append(
                    self._import_file(folder / definition.filename, definition)
                )
        results.extend(
            SupplementalBasesImporter(self.db, self, self.usuario).run(
                folder, filenames
            )
        )
        return results

    def _import_file(self, path: Path, definition: BaseDefinition) -> ImportacaoArquivo:
        record = ImportacaoArquivo(
            nome_arquivo=path.name,
            caminho_arquivo=str(path),
            status="processando",
            usuario=self.usuario,
        )
        self.db.add(record)
        self.db.flush()
        total = 0
        errors = 0
        try:
            fact_model = self._fact_model(definition.fact_kind)
            self.db.execute(
                delete(definition.staging_model).where(
                    definition.staging_model.arquivo_origem == path.name
                )
            )
            self.db.execute(
                delete(fact_model).where(
                    fact_model.origem_aba.in_((path.name, definition.original_sheet))
                )
            )
            if definition.fact_kind == "sellin":
                self.db.execute(
                    delete(FatoSellout).where(
                        FatoSellout.origem_aba.in_((path.name, definition.original_sheet))
                    )
                )
            for row_number, sheet_name, item in iter_normalized_rows(path, definition):
                try:
                    self.db.add(
                        definition.staging_model(
                            importacao_id=record.id,
                            arquivo_origem=path.name,
                            aba_origem=sheet_name,
                            linha_origem=row_number,
                            raw_json=json.dumps(item, ensure_ascii=True, default=str),
                            **item,
                        )
                    )
                    self.db.add(self._build_fact(definition, path.name, record.id, item))
                    if (
                        definition.fact_kind == "sellin"
                        and should_mirror_sellin_to_sellout(
                            item.get("canal"), item.get("divisional")
                        )
                    ):
                        self.db.add(
                            self._build_fact(
                                definition,
                                path.name,
                                record.id,
                                item,
                                fact_kind="sellout",
                            )
                        )
                    total += 1
                    if total % 1000 == 0:
                        self.db.flush()
                except Exception as exc:
                    errors += 1
                    self.db.add(
                        ImportacaoErro(
                            importacao_id=record.id,
                            aba=sheet_name,
                            linha=row_number,
                            mensagem=f"{exc.__class__.__name__}: {exc}"[:4000],
                        )
                    )
            record.status = "concluida" if errors == 0 else "concluida_com_erros"
            record.total_linhas = total
            record.total_erros = errors
            record.finalizado_em = utcnow()
            self.db.commit()
        except Exception as exc:
            self.db.rollback()
            record = self.db.merge(record)
            record.status = "erro"
            record.total_linhas = total
            record.total_erros = errors + 1
            record.mensagem = f"{exc.__class__.__name__}: {exc}"[:4000]
            record.finalizado_em = utcnow()
            self.db.commit()
            raise
        return record

    def _build_fact(
        self,
        definition,
        filename,
        importacao_id,
        item,
        *,
        fact_kind: str | None = None,
    ):
        produto = self._dimension(DimProduto, "codigo_sku", item.get("codigo_sku"))
        if produto:
            produto.material = produto.material or item.get("material")
            marca = self._dimension(DimMarca, "nome", item.get("marca"))
            categoria = self._dimension(DimCategoria, "nome", item.get("categoria"))
            produto.marca_id = produto.marca_id or (marca.id if marca else None)
            produto.categoria_id = produto.categoria_id or (categoria.id if categoria else None)
            produto.submarca = produto.submarca or item.get("submarca")

        dimensions = {
            "produto_id": produto.id if produto else None,
            "rede_id": self._dimension_id(DimRede, "nome", item.get("rede")),
            "canal_id": self._dimension_id(DimCanal, "nome", item.get("canal")),
            "regional_id": self._dimension_id(DimRegional, "nome", item.get("regional")),
            "divisional_id": self._dimension_id(
                DimDivisional, "nome", item.get("divisional")
            ),
            "uf_id": self._dimension_id(DimUf, "sigla", item.get("uf")),
        }
        common = {
            "ano": item["ano"],
            "mes": item["mes"],
            "origem_aba": filename,
            "importacao_id": importacao_id,
        }
        fact_kind = fact_kind or definition.fact_kind
        if fact_kind == "sellin":
            return FatoSellin(
                **common,
                **dimensions,
                valor_rs=item.get("valor_rs"),
                quantidade=item.get("quantidade"),
            )
        if fact_kind == "sellout":
            return FatoSellout(
                **common,
                **dimensions,
                valor_rs=item.get("valor_rs"),
                quantidade=item.get("quantidade"),
            )
        if definition.fact_kind == "estoque":
            return FatoEstoque(
                **common,
                **dimensions,
                quantidade=item.get("estoque"),
            )
        return FatoPositivacao(
            **common,
            **dimensions,
            quantidade=item.get("positivacao"),
            origem=item.get("origem"),
        )

    def _dimension_id(self, model, field, value):
        instance = self._dimension(model, field, value)
        return instance.id if instance else None

    def _dimension(self, model, field: str, value):
        value = clean_string(value)
        if not value:
            return None
        key = (model, value.casefold())
        if key in self.cache:
            return self.cache[key]
        column = getattr(model, field)
        instance = self.db.scalar(select(model).where(func.lower(column) == value.casefold()))
        if instance is None:
            instance = model(**{field: value})
            self.db.add(instance)
            self.db.flush()
        self.cache[key] = instance
        return instance

    @staticmethod
    def _fact_model(kind: str):
        return {
            "sellin": FatoSellin,
            "sellout": FatoSellout,
            "estoque": FatoEstoque,
            "positivacao": FatoPositivacao,
        }[kind]


def iter_normalized_rows(
    path: Path, definition: BaseDefinition
) -> Iterator[tuple[int, str, dict]]:
    workbook = load_workbook(path, read_only=True, data_only=True)
    try:
        worksheet = workbook[workbook.sheetnames[0]]
        yield from iter_worksheet_rows(worksheet, definition, path.name)
    finally:
        workbook.close()


def iter_worksheet_rows(
    worksheet,
    definition: BaseDefinition,
    source_name: str,
    raw_row_filter=None,
) -> Iterator[tuple[int, str, dict]]:
    rows = worksheet.iter_rows(values_only=True)
    headers = next(rows)
    canonical = {index: canonical_header(value) for index, value in enumerate(headers)}
    preferred_type_by_rede = _preferred_network_type_by_rede(
        worksheet,
        canonical,
    ) if source_name in NETWORK_TYPE_PRIORITY_FILES else {}
    month_columns = {}
    seen_months = set()
    for index, value in enumerate(headers):
        parsed = parse_month_year(value)
        if parsed is not None and parsed not in seen_months:
            month_columns[index] = parsed
            seen_months.add(parsed)
    available = {name for name in canonical.values() if name}
    missing = [
        field
        for field in definition.required_fields
        if field not in available and field not in definition.constants
    ]
    if missing:
        raise ValueError(
            f"{source_name}: colunas obrigatorias ausentes: {', '.join(missing)}"
        )
    for row_number, values in enumerate(rows, start=2):
        if not any(value not in (None, "") for value in values):
            continue
        if preferred_type_by_rede and not _matches_preferred_network_type(
            values,
            canonical,
            preferred_type_by_rede,
        ):
            continue
        if raw_row_filter is not None and not raw_row_filter(values):
            continue
        base = {}
        for index, field in canonical.items():
            if field and index < len(values):
                base[field] = normalize_business_value(field, values[index])
        base.update(definition.constants)
        if not base.get("rede") and base.get("grupo_cliente"):
            base["rede"] = base["grupo_cliente"]
        if month_columns:
            for index, (year, month) in month_columns.items():
                value = normalize_business_value(
                    definition.value_field,
                    values[index] if index < len(values) else None,
                )
                if value is None:
                    continue
                item = {**base, "ano": year, "mes": month, definition.value_field: value}
                yield row_number, worksheet.title, _stage_payload(item)
        else:
            if not base.get("ano") or not base.get("mes"):
                continue
            if definition.expected_years and base["ano"] not in definition.expected_years:
                continue
            yield row_number, worksheet.title, _stage_payload(base)


def _stage_payload(item: dict) -> dict:
    allowed = {
        "ano",
        "mes",
        "canal",
        "regional",
        "divisional",
        "uf",
        "rede",
        "grupo_cliente",
        "codigo_sku",
        "material",
        "marca",
        "submarca",
        "categoria",
        "valor_rs",
        "quantidade",
        "estoque",
        "positivacao",
        "origem",
    }
    return {key: item.get(key) for key in allowed}


def _preferred_network_type_by_rede(worksheet, canonical: dict[int, str | None]) -> dict[str, str]:
    tipo_index = _index_for_field(canonical, "tipo")
    rede_index = _index_for_field(canonical, "rede")
    if tipo_index is None or rede_index is None:
        return {}

    available_types: dict[str, set[str]] = {}
    rows = worksheet.iter_rows(values_only=True)
    next(rows, None)
    for values in rows:
        rede = clean_string(values[rede_index] if rede_index < len(values) else None)
        tipo = _normalize_network_type(values[tipo_index] if tipo_index < len(values) else None)
        if not rede or tipo not in {NETWORK_TYPE_MAPA, NETWORK_TYPE_MDTR}:
            continue
        available_types.setdefault(rede.casefold(), set()).add(tipo)

    return {
        rede: NETWORK_TYPE_MAPA if NETWORK_TYPE_MAPA in tipos else NETWORK_TYPE_MDTR
        for rede, tipos in available_types.items()
    }


def _matches_preferred_network_type(
    values: tuple,
    canonical: dict[int, str | None],
    preferred_type_by_rede: dict[str, str],
) -> bool:
    tipo_index = _index_for_field(canonical, "tipo")
    rede_index = _index_for_field(canonical, "rede")
    if tipo_index is None or rede_index is None:
        return True

    rede = clean_string(values[rede_index] if rede_index < len(values) else None)
    if not rede:
        return True
    preferred_type = preferred_type_by_rede.get(rede.casefold())
    if preferred_type is None:
        return True
    return _normalize_network_type(values[tipo_index] if tipo_index < len(values) else None) == preferred_type


def _normalize_network_type(value: object) -> str | None:
    text = clean_string(value)
    if not text:
        return None
    normalized = text.casefold().strip()
    if normalized in {NETWORK_TYPE_MAPA, NETWORK_TYPE_MDTR}:
        return normalized
    return None


def _index_for_field(canonical: dict[int, str | None], field: str) -> int | None:
    return next((index for index, name in canonical.items() if name == field), None)


def import_bases_folder(
    db: Session,
    folder: Path,
    usuario: str | None = None,
    filenames: set[str] | None = None,
):
    return BasesFolderImporter(db, usuario=usuario).run(folder, filenames)
