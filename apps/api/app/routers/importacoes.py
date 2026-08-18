from pathlib import Path
from uuid import UUID, uuid4

from fastapi import APIRouter, BackgroundTasks, Depends, File, HTTPException, Query, UploadFile, status
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import get_db
from app.importers.bases.validation import MissingBaseFilesError, validate_bases_folder
from app.schemas.importacoes import ImportacaoArquivoRead, ImportacaoErroRead
from app.services import importacoes

router = APIRouter(prefix="/importacoes", tags=["importacoes"])


@router.post("/bases", response_model=ImportacaoArquivoRead, status_code=status.HTTP_202_ACCEPTED)
def importar_bases(
    background_tasks: BackgroundTasks,
    usuario: str | None = None,
    db: Session = Depends(get_db, scope="function"),
):
    folder = Path(get_settings().bases_dir)
    try:
        validate_bases_folder(folder)
    except (ValueError, MissingBaseFilesError) as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    importacao = importacoes.iniciar_registro_importacao_bases(db, folder, usuario)
    background_tasks.add_task(
        importacoes.processar_importacao_bases,
        importacao_id=importacao.id,
        folder=folder,
        usuario=usuario,
    )
    return importacao


@router.post("/excel", response_model=ImportacaoArquivoRead, status_code=status.HTTP_202_ACCEPTED)
def importar_excel(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    usuario: str | None = None,
    cenario_id: UUID | None = None,
    db: Session = Depends(get_db, scope="function"),
):
    if not file.filename or not file.filename.lower().endswith(".xlsx"):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Arquivo deve ser .xlsx")

    settings = get_settings()
    upload_dir = Path(settings.upload_dir)
    upload_dir.mkdir(parents=True, exist_ok=True)
    safe_name = Path(file.filename).name
    target = upload_dir / f"{uuid4()}_{safe_name}"

    with target.open("wb") as output:
        while chunk := file.file.read(1024 * 1024):
            output.write(chunk)

    try:
        importacao = importacoes.iniciar_registro_importacao(db, target, usuario=usuario)
        background_tasks.add_task(
            importacoes.processar_importacao_excel,
            importacao_id=importacao.id,
            path=target,
            cenario_id=cenario_id,
        )
        return importacao
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Falha ao registrar importacao: {exc.__class__.__name__}",
        ) from exc


@router.get("/{importacao_id}/status", response_model=ImportacaoArquivoRead)
def status_importacao(
    importacao_id: UUID,
    db: Session = Depends(get_db, scope="function"),
):
    try:
        return importacoes.obter_importacao(db, importacao_id)
    except importacoes.ImportacaoNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.get("/{importacao_id}/erros", response_model=list[ImportacaoErroRead])
def erros_importacao(
    importacao_id: UUID,
    limit: int = Query(default=1000, ge=1, le=10000),
    db: Session = Depends(get_db, scope="function"),
):
    try:
        return importacoes.listar_erros(db, importacao_id, limit=limit)
    except importacoes.ImportacaoNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
