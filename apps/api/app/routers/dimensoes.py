from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.entities import DimCanal, DimDivisional, DimMarca, DimProduto, DimRede, DimRegional
from app.schemas.dimensoes import DimensaoRead, ProdutoRead

router = APIRouter(prefix="/dimensoes", tags=["dimensoes"])


@router.get("/produtos", response_model=list[ProdutoRead])
def produtos(
    q: str | None = None,
    limit: int = Query(default=100, le=5000),
    db: Session = Depends(get_db, scope="function"),
):
    stmt = (
        select(DimProduto, DimMarca.nome)
        .outerjoin(DimMarca, DimProduto.marca_id == DimMarca.id)
        .order_by(DimProduto.codigo_sku)
        .limit(limit)
    )
    if q:
        stmt = stmt.where((DimProduto.codigo_sku.contains(q)) | (DimProduto.material.contains(q)))
    return [
        {
            "id": produto.id,
            "codigo_sku": produto.codigo_sku,
            "material": produto.material,
            "marca": marca,
            "submarca": produto.submarca,
            "lancamento": produto.lancamento,
            "classificacao": produto.classificacao,
        }
        for produto, marca in db.execute(stmt)
    ]


@router.get("/marcas", response_model=list[DimensaoRead])
def marcas(
    limit: int = Query(default=500, le=5000),
    db: Session = Depends(get_db, scope="function"),
):
    return list(db.scalars(select(DimMarca).order_by(DimMarca.nome).limit(limit)))


@router.get("/redes", response_model=list[DimensaoRead])
def redes(
    limit: int = Query(default=500, le=5000),
    db: Session = Depends(get_db, scope="function"),
):
    return list(db.scalars(select(DimRede).order_by(DimRede.nome).limit(limit)))


@router.get("/canais", response_model=list[DimensaoRead])
def canais(
    limit: int = Query(default=500, le=5000),
    db: Session = Depends(get_db, scope="function"),
):
    return list(db.scalars(select(DimCanal).order_by(DimCanal.nome).limit(limit)))


@router.get("/divisionais", response_model=list[DimensaoRead])
def divisionais(
    limit: int = Query(default=500, le=5000),
    db: Session = Depends(get_db, scope="function"),
):
    return list(db.scalars(select(DimDivisional).order_by(DimDivisional.nome).limit(limit)))


@router.get("/regionais", response_model=list[DimensaoRead])
def regionais(
    limit: int = Query(default=500, le=5000),
    db: Session = Depends(get_db, scope="function"),
):
    return list(db.scalars(select(DimRegional).order_by(DimRegional.nome).limit(limit)))
