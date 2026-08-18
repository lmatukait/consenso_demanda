from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy.orm import Session

from app.calculation.scenario import CenarioBloqueadoError
from app.database import get_db
from app.schemas.cenarios import (
    AjusteDivisionalRead,
    AjusteRedeRead,
    AjustesDivisionaisPut,
    AjustesRedesPut,
    CenarioCreate,
    CenarioRead,
    CenarioUpdate,
    ComparacaoResponse,
    DashboardResponse,
    DuplicarCenarioRequest,
    PainelMatrizResponse,
    RecalculoEscopoRequest,
)
from app.services import calculation_service, cenarios, painel

router = APIRouter(prefix="/cenarios", tags=["cenarios"])


@router.get("", response_model=list[CenarioRead])
def listar(db: Session = Depends(get_db, scope="function")):
    return cenarios.listar_cenarios(db)


@router.get("/atual", response_model=CenarioRead)
def obter_atual(db: Session = Depends(get_db, scope="function")):
    return cenarios.obter_cenario_unico(db)


@router.post("", response_model=CenarioRead, status_code=status.HTTP_201_CREATED)
def criar(payload: CenarioCreate, db: Session = Depends(get_db, scope="function")):
    return cenarios.criar_cenario(db, payload)


@router.get("/{cenario_id}", response_model=CenarioRead)
def obter(cenario_id: UUID, db: Session = Depends(get_db, scope="function")):
    return _or_404(lambda: cenarios.obter_cenario(db, cenario_id))


@router.put("/{cenario_id}", response_model=CenarioRead)
def atualizar(
    cenario_id: UUID,
    payload: CenarioUpdate,
    usuario: str | None = None,
    db: Session = Depends(get_db, scope="function"),
):
    return _handle_write(lambda: cenarios.atualizar_cenario(db, cenario_id, payload, usuario))


@router.delete("/{cenario_id}", status_code=status.HTTP_204_NO_CONTENT)
def excluir(
    cenario_id: UUID,
    usuario: str | None = None,
    db: Session = Depends(get_db, scope="function"),
):
    _handle_write(lambda: cenarios.excluir_cenario_rascunho(db, cenario_id, usuario))
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/{cenario_id}/duplicar", response_model=CenarioRead)
def duplicar(
    cenario_id: UUID,
    payload: DuplicarCenarioRequest | None = None,
    db: Session = Depends(get_db, scope="function"),
):
    payload = payload or DuplicarCenarioRequest()
    return _or_404(
        lambda: cenarios.duplicar_cenario(
            db,
            cenario_id,
            nome=payload.nome,
            descricao=payload.descricao,
            usuario=payload.usuario,
        )
    )


@router.post("/{cenario_id}/aprovar", response_model=CenarioRead)
def aprovar(
    cenario_id: UUID,
    usuario: str | None = None,
    db: Session = Depends(get_db, scope="function"),
):
    return _handle_write(lambda: cenarios.aprovar_cenario(db, cenario_id, usuario))


@router.post("/{cenario_id}/congelar", response_model=CenarioRead)
def congelar(
    cenario_id: UUID,
    usuario: str | None = None,
    db: Session = Depends(get_db, scope="function"),
):
    return _or_404(lambda: cenarios.congelar_cenario(db, cenario_id, usuario))


@router.post("/{cenario_id}/calcular")
def calcular(cenario_id: UUID, db: Session = Depends(get_db, scope="function")):
    return _or_404(lambda: calculation_service.calcular_cenario(db, cenario_id))


@router.post("/{cenario_id}/recalcular")
def recalcular(cenario_id: UUID, db: Session = Depends(get_db, scope="function")):
    return _or_404(lambda: calculation_service.calcular_cenario(db, cenario_id))


@router.post("/{cenario_id}/recalcular-escopo")
def recalcular_escopo(
    cenario_id: UUID,
    payload: RecalculoEscopoRequest,
    db: Session = Depends(get_db, scope="function"),
):
    return _or_404(
        lambda: calculation_service.recalculate_scenario_scope(
            db,
            cenario_id,
            [item.model_dump() for item in payload.escopos],
        )
    )


@router.get("/{cenario_id}/dashboard", response_model=DashboardResponse)
def dashboard(
    cenario_id: UUID,
    ano: int | None = None,
    db: Session = Depends(get_db, scope="function"),
):
    return _or_404(lambda: calculation_service.montar_dashboard(db, cenario_id, ano))


@router.get("/{cenario_id}/painel/matriz", response_model=PainelMatrizResponse)
def painel_matriz(
    cenario_id: UUID,
    canal: str | None = Query(default=None),
    regional: str | None = Query(default=None),
    divisional: str | None = Query(default=None),
    uf: str | None = Query(default=None),
    rede: str | None = Query(default=None),
    marca: str | None = Query(default=None),
    material: str | None = Query(default=None),
    categoria: str | None = Query(default=None),
    sku: str | None = Query(default=None),
    medida: str | None = Query(default=None),
    unidade: str | None = Query(default=None),
    ano: int | None = Query(default=None),
    mes_corte: int | None = Query(default=None, ge=1, le=12),
    db: Session = Depends(get_db, scope="function"),
):
    return _or_404(
        lambda: painel.montar_painel_matriz(
            db,
            cenario_id,
            canal=canal,
            regional=regional,
            divisional=divisional,
            uf=uf,
            rede=rede,
            marca=marca,
            material=material,
            categoria=categoria,
            sku=sku,
            medida=medida,
            unidade=unidade,
            ano=ano,
            mes_corte=mes_corte,
        )
    )


@router.get("/{cenario_id}/comparar/{outro_cenario_id}", response_model=ComparacaoResponse)
def comparar(
    cenario_id: UUID,
    outro_cenario_id: UUID,
    db: Session = Depends(get_db, scope="function"),
):
    return _or_404(lambda: calculation_service.comparar_cenarios(db, cenario_id, outro_cenario_id))


@router.get("/{cenario_id}/ajustes/divisionais", response_model=list[AjusteDivisionalRead])
def listar_divisionais(
    cenario_id: UUID,
    mes: int | None = Query(default=None),
    canal: str | None = Query(default=None),
    divisional: str | None = Query(default=None),
    codigo_sku: str | None = Query(default=None),
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=500, ge=1, le=100000),
    db: Session = Depends(get_db, scope="function"),
):
    _or_404(lambda: cenarios.obter_cenario(db, cenario_id))
    return cenarios.listar_ajustes_divisionais(
        db,
        cenario_id,
        offset=offset,
        limit=limit,
        mes=mes,
        canal=canal,
        divisional=divisional,
        codigo_sku=codigo_sku,
    )


@router.put("/{cenario_id}/ajustes/divisionais", response_model=list[AjusteDivisionalRead])
def salvar_divisionais(
    cenario_id: UUID,
    payload: AjustesDivisionaisPut,
    db: Session = Depends(get_db, scope="function"),
):
    return _handle_write(
        lambda: cenarios.upsert_ajustes_divisionais(db, cenario_id, payload.ajustes, payload.usuario)
    )


@router.get("/{cenario_id}/ajustes/redes", response_model=list[AjusteRedeRead])
def listar_redes(
    cenario_id: UUID,
    mes: int | None = Query(default=None),
    rede: str | None = Query(default=None),
    codigo_sku: str | None = Query(default=None),
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=500, ge=1, le=100000),
    db: Session = Depends(get_db, scope="function"),
):
    _or_404(lambda: cenarios.obter_cenario(db, cenario_id))
    return cenarios.listar_ajustes_redes(
        db,
        cenario_id,
        offset=offset,
        limit=limit,
        mes=mes,
        rede=rede,
        codigo_sku=codigo_sku,
    )


@router.put("/{cenario_id}/ajustes/redes", response_model=list[AjusteRedeRead])
def salvar_redes(
    cenario_id: UUID,
    payload: AjustesRedesPut,
    db: Session = Depends(get_db, scope="function"),
):
    return _handle_write(lambda: cenarios.upsert_ajustes_redes(db, cenario_id, payload.ajustes, payload.usuario))


def _or_404(fn):
    try:
        return fn()
    except cenarios.CenarioNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


def _handle_write(fn):
    try:
        return _or_404(fn)
    except CenarioBloqueadoError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
    except cenarios.CenarioStatusError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
