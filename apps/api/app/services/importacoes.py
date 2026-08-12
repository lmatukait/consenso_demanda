from datetime import datetime, timezone
from pathlib import Path
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.importers.excel_importer import WorkbookImporter
from app.importers.bases import import_bases_folder
from app.models.entities import ImportacaoArquivo, ImportacaoErro


class ImportacaoNotFoundError(LookupError):
    pass


def utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def iniciar_registro_importacao(
    db: Session,
    path: Path,
    usuario: str | None = None,
) -> ImportacaoArquivo:
    importacao = ImportacaoArquivo(
        nome_arquivo=path.name,
        caminho_arquivo=str(path),
        status="pendente",
        usuario=usuario,
    )
    db.add(importacao)
    db.commit()
    db.refresh(importacao)
    return importacao


def processar_importacao_excel(
    importacao_id: UUID,
    path: Path,
    cenario_id: UUID | None = None,
) -> None:
    from app.database import SessionLocal
    db = SessionLocal()
    try:
        importacao = db.get(ImportacaoArquivo, importacao_id)
        if not importacao:
            return
        importer = WorkbookImporter(db, importacao, cenario_id=cenario_id)
        importer.run(path)
    except Exception as exc:
        db.rollback()
        importacao = db.get(ImportacaoArquivo, importacao_id)
        if importacao:
            importacao.status = "erro"
            importacao.mensagem = f"Erro imprevisto: {exc.__class__.__name__}: {exc}"
            importacao.finalizado_em = utcnow()
            db.commit()
    finally:
        db.close()


def iniciar_registro_importacao_bases(
    db: Session,
    folder: Path,
    usuario: str | None = None,
) -> ImportacaoArquivo:
    importacao = ImportacaoArquivo(
        nome_arquivo="bases/",
        caminho_arquivo=str(folder),
        status="pendente",
        usuario=usuario,
    )
    db.add(importacao)
    db.commit()
    db.refresh(importacao)
    return importacao


def processar_importacao_bases(
    importacao_id: UUID,
    folder: Path,
    usuario: str | None = None,
) -> None:
    from app.database import SessionLocal

    db = SessionLocal()
    try:
        importacao = db.get(ImportacaoArquivo, importacao_id)
        if importacao is None:
            return
        importacao.status = "processando"
        db.commit()
        results = import_bases_folder(db, folder, usuario=usuario)
        importacao = db.get(ImportacaoArquivo, importacao_id)
        importacao.status = (
            "concluida"
            if all(item.status == "concluida" for item in results)
            else "concluida_com_erros"
        )
        importacao.total_linhas = sum(item.total_linhas or 0 for item in results)
        importacao.total_erros = sum(item.total_erros or 0 for item in results)
        importacao.mensagem = "; ".join(
            f"{item.nome_arquivo}: {item.status}" for item in results
        )
        importacao.finalizado_em = utcnow()
        db.commit()
    except Exception as exc:
        db.rollback()
        importacao = db.get(ImportacaoArquivo, importacao_id)
        if importacao:
            importacao.status = "erro"
            importacao.mensagem = f"{exc.__class__.__name__}: {exc}"[:4000]
            importacao.finalizado_em = utcnow()
            db.commit()
    finally:
        db.close()


def criar_importacao_excel(
    db: Session,
    path: Path,
    usuario: str | None = None,
    cenario_id: UUID | None = None,
) -> ImportacaoArquivo:
    importacao = ImportacaoArquivo(
        nome_arquivo=path.name,
        caminho_arquivo=str(path),
        status="pendente",
        usuario=usuario,
    )
    db.add(importacao)
    db.flush()
    importer = WorkbookImporter(db, importacao, cenario_id=cenario_id)
    return importer.run(path)


def obter_importacao(db: Session, importacao_id: UUID) -> ImportacaoArquivo:
    importacao = db.scalar(
        select(ImportacaoArquivo)
        .where(ImportacaoArquivo.id == importacao_id)
        .with_hint(ImportacaoArquivo, "WITH (NOLOCK)")
    )
    if importacao is None:
        raise ImportacaoNotFoundError("Importacao nao encontrada.")
    return importacao


def listar_erros(db: Session, importacao_id: UUID, limit: int = 1000) -> list[ImportacaoErro]:
    obter_importacao(db, importacao_id)
    return list(
        db.scalars(
            select(ImportacaoErro)
            .where(ImportacaoErro.importacao_id == importacao_id)
            .with_hint(ImportacaoErro, "WITH (NOLOCK)")
            .order_by(ImportacaoErro.criado_em)
            .limit(limit)
        )
    )
