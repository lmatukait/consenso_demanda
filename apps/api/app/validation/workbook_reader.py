from pathlib import Path
from zipfile import ZipFile

from openpyxl import load_workbook


class WorkbookReader:
    def __init__(self, path: Path):
        self.path = path

    def values(self):
        return load_workbook(self.path, read_only=True, data_only=True)

    def formulas(self):
        return load_workbook(self.path, read_only=True, data_only=False)

    def workbook_health(self) -> dict[str, object]:
        with ZipFile(self.path) as archive:
            formula_xml = (
                content
                for name in archive.namelist()
                if name.startswith("xl/worksheets/") and name.endswith(".xml")
                for content in [archive.read(name)]
            )
            invalid_references = sum(content.count(b"#REF!") for content in formula_xml)
            return {
                "has_calc_chain": "xl/calcChain.xml" in archive.namelist(),
                "external_links": len(
                    [
                        name
                        for name in archive.namelist()
                        if name.startswith("xl/externalLinks/externalLink")
                        and name.endswith(".xml")
                    ]
                ),
                "invalid_formula_references": invalid_references,
            }
