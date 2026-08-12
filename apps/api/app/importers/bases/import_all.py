import argparse
from pathlib import Path

from app.config import get_settings
from app.database import SessionLocal, get_engine
from app.importers.bases.base_importer import import_bases_folder


def main() -> int:
    parser = argparse.ArgumentParser(description="Importa as bases operacionais separadas.")
    parser.add_argument("--folder", type=Path, default=get_settings().bases_dir)
    parser.add_argument("--usuario")
    parser.add_argument("--files", nargs="*")
    args = parser.parse_args()
    get_engine()
    with SessionLocal() as db:
        results = import_bases_folder(
            db,
            args.folder,
            usuario=args.usuario,
            filenames=set(args.files) if args.files else None,
        )
        summary = [
            (result.nome_arquivo, result.status, result.total_linhas or 0)
            for result in results
        ]
    for filename, status, total_rows in summary:
        print(f"{filename}: {status} ({total_rows} linhas)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
