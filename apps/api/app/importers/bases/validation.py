from pathlib import Path

from app.importers.bases.mapping import BASE_DEFINITIONS, EXPECTED_FILENAMES


class MissingBaseFilesError(ValueError):
    def __init__(self, missing: tuple[str, ...]):
        self.missing = missing
        super().__init__(str(self))

    def __str__(self) -> str:
        return "Arquivos obrigatorios ausentes: " + ", ".join(self.missing)


def validate_bases_folder(folder: Path) -> None:
    if not folder.exists() or not folder.is_dir():
        raise ValueError(f"Pasta de bases nao encontrada: {folder}")
    missing = tuple(name for name in EXPECTED_FILENAMES if not (folder / name).is_file())
    if missing:
        raise MissingBaseFilesError(missing)


def definition_for(filename: str):
    return next((item for item in BASE_DEFINITIONS if item.filename == filename), None)
