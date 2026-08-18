from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.calculation.scenario import CenarioBloqueadoError
from app.database import get_db
from app.schemas.colaboracao import (
    CollaborationCellsPatch,
    CollaborationCellHistoryResponse,
    CollaborationGridResponse,
    CollaborationLinePatch,
    CollaborationSaveResponse,
    CollaborationSimulateRequest,
    CollaborationSimulateResponse,
    ColaboracaoCicloCreate,
    ColaboracaoCicloRead,
    ColaboracaoCicloUpdate,
    ColaboracaoSkuLiberadoRead,
    ColaboracaoSkuLiberadoUpdate,
)
from app.services import cenarios
from app.services.collaboration import divisional_grid_service as service

router = APIRouter(tags=["colaboracao"])


@router.get("/colaboracao/ciclos", response_model=list[ColaboracaoCicloRead])
def listar_ciclos(db: Session = Depends(get_db, scope="function")):
    return service.listar_ciclos(db)


@router.get("/colaboracao/ciclos/atual", response_model=ColaboracaoCicloRead | None)
def ciclo_atual(
    ano: int | None = Query(default=None),
    db: Session = Depends(get_db, scope="function"),
):
    return service.obter_ciclo_aberto(db, ano)


@router.post(
    "/colaboracao/ciclos",
    response_model=ColaboracaoCicloRead,
    status_code=status.HTTP_201_CREATED,
)
def criar_ciclo(
    payload: ColaboracaoCicloCreate,
    db: Session = Depends(get_db, scope="function"),
):
    return _handle_write(lambda: service.criar_ciclo(db, payload))


@router.patch("/colaboracao/ciclos/{ciclo_id}", response_model=ColaboracaoCicloRead)
def atualizar_ciclo(
    ciclo_id: UUID,
    payload: ColaboracaoCicloUpdate,
    db: Session = Depends(get_db, scope="function"),
):
    return _handle_write(lambda: service.atualizar_ciclo(db, ciclo_id, payload))


@router.post("/colaboracao/ciclos/{ciclo_id}/abrir", response_model=ColaboracaoCicloRead)
def abrir_ciclo(ciclo_id: UUID, db: Session = Depends(get_db, scope="function")):
    return _handle_write(lambda: service.abrir_ciclo(db, ciclo_id))


@router.post("/colaboracao/ciclos/{ciclo_id}/fechar", response_model=ColaboracaoCicloRead)
def fechar_ciclo(ciclo_id: UUID, db: Session = Depends(get_db, scope="function")):
    return _handle_write(lambda: service.fechar_ciclo(db, ciclo_id))


@router.post("/colaboracao/ciclos/{ciclo_id}/congelar", response_model=ColaboracaoCicloRead)
def congelar_ciclo(ciclo_id: UUID, db: Session = Depends(get_db, scope="function")):
    return _handle_write(lambda: service.congelar_ciclo(db, ciclo_id))


@router.get(
    "/colaboracao/ciclos/{ciclo_id}/skus",
    response_model=list[ColaboracaoSkuLiberadoRead],
)
def listar_skus_liberados(
    ciclo_id: UUID,
    db: Session = Depends(get_db, scope="function"),
):
    return _handle_read(lambda: service.listar_skus_liberados(db, ciclo_id))


@router.put(
    "/colaboracao/ciclos/{ciclo_id}/skus",
    response_model=list[ColaboracaoSkuLiberadoRead],
)
def salvar_skus_liberados(
    ciclo_id: UUID,
    payload: ColaboracaoSkuLiberadoUpdate,
    db: Session = Depends(get_db, scope="function"),
):
    return _handle_write(lambda: service.substituir_skus_liberados(db, ciclo_id, payload))


@router.get(
    "/cenarios/{cenario_id}/colaboracao/divisionais/grid",
    response_model=CollaborationGridResponse,
)
def grid_divisional(
    cenario_id: UUID,
    ciclo_id: UUID | None = Query(default=None),
    canal: str | None = Query(default=None),
    divisional: str | None = Query(default=None),
    regional: str | None = Query(default=None),
    marca: str | None = Query(default=None),
    submarca: str | None = Query(default=None),
    categoria: str | None = Query(default=None),
    codigo_sku: str | None = Query(default=None),
    medida: str | None = Query(default=None),
    unidade: str | None = Query(default=None),
    search: str | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100),
    db: Session = Depends(get_db, scope="function"),
):
    return _handle_read(
        lambda: service.montar_grade_divisional(
            db,
            cenario_id,
            ciclo_id=ciclo_id,
            canal=canal,
            divisional=divisional,
            regional=regional,
            marca=marca,
            submarca=submarca,
            categoria=categoria,
            codigo_sku=codigo_sku,
            medida=medida,
            unidade=unidade,
            search=search,
            page=page,
            page_size=page_size,
        )
    )


@router.patch(
    "/cenarios/{cenario_id}/colaboracao/divisionais/celulas",
    response_model=CollaborationSaveResponse,
)
def salvar_celulas(
    cenario_id: UUID,
    payload: CollaborationCellsPatch,
    db: Session = Depends(get_db, scope="function"),
):
    return _handle_write(lambda: service.salvar_celulas(db, cenario_id, payload))


@router.patch(
    "/cenarios/{cenario_id}/colaboracao/divisionais/linha",
    response_model=CollaborationSaveResponse,
)
def salvar_linha(
    cenario_id: UUID,
    payload: CollaborationLinePatch,
    db: Session = Depends(get_db, scope="function"),
):
    return _handle_write(lambda: service.salvar_linha(db, cenario_id, payload))


@router.post(
    "/cenarios/{cenario_id}/colaboracao/divisionais/simular",
    response_model=CollaborationSimulateResponse,
)
def simular(
    cenario_id: UUID,
    payload: CollaborationSimulateRequest,
    db: Session = Depends(get_db, scope="function"),
):
    return _handle_read(lambda: service.simular_impacto(db, cenario_id, payload))


@router.post(
    "/cenarios/{cenario_id}/colaboracao/divisionais/recalcular",
    response_model=CollaborationSaveResponse,
)
def recalcular(
    cenario_id: UUID,
    ciclo_id: UUID,
    db: Session = Depends(get_db, scope="function"),
):
    return _handle_write(lambda: service.recalcular_escopo_colaboracao(db, cenario_id, ciclo_id))


@router.get(
    "/cenarios/{cenario_id}/colaboracao/divisionais/historico",
    response_model=CollaborationCellHistoryResponse,
)
def historico_celula(
    cenario_id: UUID,
    canal: str,
    divisional: str,
    codigo_sku: str,
    ano: int,
    mes: int = Query(ge=1, le=12),
    db: Session = Depends(get_db, scope="function"),
):
    return _handle_read(
        lambda: service.listar_historico_celula(
            db,
            cenario_id,
            canal=canal,
            divisional=divisional,
            codigo_sku=codigo_sku,
            ano=ano,
            mes=mes,
        )
    )


def _handle_read(fn):
    try:
        return fn()
    except cenarios.CenarioNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except service.CicloNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


def _handle_write(fn):
    try:
        return _handle_read(fn)
    except (CenarioBloqueadoError, service.CicloBloqueadoError) as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc
