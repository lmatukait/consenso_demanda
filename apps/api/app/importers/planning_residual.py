import argparse
from collections.abc import Iterator
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path
from uuid import UUID
from xml.etree import ElementTree as ET
from xml.etree.ElementTree import iterparse
from zipfile import ZipFile

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.database import SessionLocal, get_engine
from app.models.entities import (
    CenarioAjusteDivisional,
    CenarioResultadoMensal,
    DimCanal,
    DimCategoria,
    DimDivisional,
    DimMarca,
    DimProduto,
    DimRede,
    DimUf,
)
from app.services.painel import PLANNING_RESIDUAL_BLOCK
from app.services.painel_cache import invalidate_panel_cache

SHEET_NAME = "Previs\u00e3o Vendas - Rede|UF|SKU"
MONTH_COLUMNS = (
    "GF",
    "GG",
    "GH",
    "GI",
    "GJ",
    "GK",
    "GL",
    "GM",
    "GN",
    "GO",
    "GP",
    "GQ",
)
XML_NS = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
REL_NS = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"


def utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def import_planning_residual(
    db: Session,
    workbook_path: Path,
    cenario_id: UUID,
) -> int:
    adjustment_keys = {
        (
            str(canal).casefold(),
            str(divisional).casefold(),
            str(codigo_sku).casefold(),
        )
        for canal, divisional, codigo_sku in db.execute(
            select(
                CenarioAjusteDivisional.canal,
                CenarioAjusteDivisional.divisional,
                CenarioAjusteDivisional.codigo_sku,
            )
            .where(
                CenarioAjusteDivisional.cenario_id == cenario_id,
                CenarioAjusteDivisional.tipo_indicador == "sellout",
                CenarioAjusteDivisional.tipo_medida == "qtde",
            )
            .distinct()
        )
    }
    db.execute(
        delete(CenarioResultadoMensal).where(
            CenarioResultadoMensal.cenario_id == cenario_id,
            CenarioResultadoMensal.bloco == PLANNING_RESIDUAL_BLOCK,
            CenarioResultadoMensal.tipo_indicador == "sellout",
            CenarioResultadoMensal.tipo_medida == "qtde",
        )
    )

    dimensions = _DimensionCache(db)
    total = 0
    calculated_at = utcnow()
    for row in iter_residual_rows(workbook_path, adjustment_keys):
        product = dimensions.product(
            row["codigo_sku"],
            row["material"],
            row["marca"],
            row["categoria"],
        )
        common = {
            "cenario_id": cenario_id,
            "produto_id": product.id,
            "rede_id": dimensions.id(DimRede, "nome", row["rede"]),
            "canal_id": dimensions.id(DimCanal, "nome", row["canal"]),
            "divisional_id": dimensions.id(
                DimDivisional, "nome", row["divisional"]
            ),
            "uf_id": dimensions.id(DimUf, "sigla", row["uf"]),
            "ano": 2026,
            "tipo_indicador": "sellout",
            "tipo_medida": "qtde",
            "bloco": PLANNING_RESIDUAL_BLOCK,
            "calculado_em": calculated_at,
        }
        for month, value in row["months"].items():
            if value == 0:
                continue
            db.add(
                CenarioResultadoMensal(
                    **common,
                    mes=month,
                    valor=value,
                    valor_base=value,
                )
            )
            total += 1
        if total and total % 1000 == 0:
            db.flush()

    db.commit()
    invalidate_panel_cache(cenario_id)
    return total


def iter_residual_rows(
    workbook_path: Path,
    adjustment_keys: set[tuple[str, str, str]],
) -> Iterator[dict[str, object]]:
    with ZipFile(workbook_path) as archive:
        shared_strings = _shared_strings(archive)
        sheet_path = _sheet_path(archive, SHEET_NAME)
        current: dict[str, str] = {}
        with archive.open(sheet_path) as stream:
            for _, element in iterparse(stream, events=("end",)):
                if element.tag == XML_NS + "c":
                    reference = element.attrib.get("r", "")
                    column = "".join(char for char in reference if char.isalpha())
                    if column in {
                        "B",
                        "C",
                        "D",
                        "E",
                        "F",
                        "G",
                        "H",
                        "I",
                        "J",
                        *MONTH_COLUMNS,
                    }:
                        value_node = element.find(XML_NS + "v")
                        value = None if value_node is None else value_node.text
                        if value is not None and element.attrib.get("t") == "s":
                            value = shared_strings[int(value)]
                        if value is not None:
                            current[column] = value
                    element.clear()
                    continue

                if element.tag != XML_NS + "row":
                    continue
                eligible = all(
                    str(current.get(column, "")).strip()
                    for column in ("E", "F", "H", "I")
                )
                key = (
                    str(current.get("B", "")).casefold(),
                    str(current.get("E", "")).casefold(),
                    str(current.get("G", "")).casefold(),
                )
                if eligible and key not in adjustment_keys:
                    months = {
                        month: _decimal(current.get(column))
                        for month, column in enumerate(MONTH_COLUMNS, start=1)
                    }
                    if any(months.values()):
                        yield {
                            "canal": current.get("B"),
                            "uf": current.get("C"),
                            "rede": current.get("D"),
                            "divisional": current.get("E"),
                            "material": current.get("F"),
                            "codigo_sku": current.get("G"),
                            "marca": current.get("H"),
                            "categoria": current.get("J"),
                            "months": months,
                        }
                current = {}
                element.clear()


def _shared_strings(archive: ZipFile) -> list[str]:
    root = ET.fromstring(archive.read("xl/sharedStrings.xml"))
    return [
        "".join(node.text or "" for node in item.iter(XML_NS + "t"))
        for item in root
    ]


def _sheet_path(archive: ZipFile, sheet_name: str) -> str:
    workbook = ET.fromstring(archive.read("xl/workbook.xml"))
    relationships = ET.fromstring(archive.read("xl/_rels/workbook.xml.rels"))
    targets = {
        relationship.attrib["Id"]: relationship.attrib["Target"]
        for relationship in relationships
    }
    sheets = workbook.find(XML_NS + "sheets")
    if sheets is None:
        raise ValueError("Workbook sem lista de abas.")
    for sheet in sheets:
        if sheet.attrib.get("name") != sheet_name:
            continue
        relationship_id = sheet.attrib[REL_NS + "id"]
        target = targets[relationship_id].lstrip("/")
        return target if target.startswith("xl/") else f"xl/{target}"
    raise ValueError(f"Aba obrigatoria ausente: {sheet_name}")


def _decimal(value: object) -> Decimal:
    try:
        return Decimal(str(value or 0))
    except InvalidOperation:
        return Decimal("0")


class _DimensionCache:
    def __init__(self, db: Session):
        self.db = db
        self.cache: dict[tuple[type, str], object] = {}

    def id(self, model, field: str, value: object):
        instance = self.get(model, field, value)
        return instance.id if instance is not None else None

    def get(self, model, field: str, value: object):
        text = str(value or "").strip()
        if not text:
            return None
        key = (model, text.casefold())
        if key in self.cache:
            return self.cache[key]
        column = getattr(model, field)
        instance = self.db.scalar(
            select(model).where(func.lower(column) == text.casefold())
        )
        if instance is None:
            instance = model(**{field: text})
            self.db.add(instance)
            self.db.flush()
        self.cache[key] = instance
        return instance

    def product(
        self,
        codigo_sku: object,
        material: object,
        marca: object,
        categoria: object,
    ) -> DimProduto:
        product = self.get(DimProduto, "codigo_sku", codigo_sku)
        if product is None:
            raise ValueError("Linha residual sem codigo de SKU.")
        if material and not product.material:
            product.material = str(material)
        brand = self.get(DimMarca, "nome", marca)
        if brand is not None and not product.marca_id:
            product.marca_id = brand.id
        category = self.get(DimCategoria, "nome", categoria)
        if category is not None and not product.categoria_id:
            product.categoria_id = category.id
        return product


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Importa o residual nao editavel do planejamento mensal."
    )
    parser.add_argument("--workbook", type=Path, required=True)
    parser.add_argument("--scenario-id", type=UUID, required=True)
    args = parser.parse_args()

    get_engine()
    with SessionLocal() as db:
        total = import_planning_residual(
            db,
            args.workbook,
            args.scenario_id,
        )
    print(f"Residual de planejamento: {total} valores importados.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
