from datetime import datetime, timezone
from decimal import Decimal
from uuid import UUID

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.calculation.rules import calcular_valor_aplicado
from app.calculation.scenario import duplicar_nome_cenario, validar_cenario_editavel
from app.models.entities import (
    Cenario,
    CenarioAjusteDivisional,
    CenarioAjusteRede,
    CenarioLogAlteracao,
    CenarioResultadoAgregado,
    CenarioResultadoMensal,
    DimCanal,
    DimProduto,
    ParametroBaseIm,
)
from app.schemas.cenarios import (
    AjusteDivisionalItem,
    AjusteRedeItem,
    CenarioCreate,
    CenarioUpdate,
)


class CenarioNotFoundError(LookupError):
    pass


class CenarioStatusError(ValueError):
    pass


def utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def listar_cenarios(db: Session) -> list[Cenario]:
    return [obter_cenario_unico(db)]


def obter_cenario_unico(db: Session) -> Cenario:
    cenario = db.scalar(
        select(Cenario)
        .where(Cenario.nome.in_(("Cenario Operacional", "Cenário Base 2026", "Cenario Base 2026")))
        .order_by(Cenario.criado_em.desc())
    )
    if cenario is None:
        cenario = db.scalar(select(Cenario).order_by(Cenario.criado_em.desc()))
    if cenario is None:
        cenario = Cenario(
            nome="Cenario Operacional",
            descricao="Cenario unico operacional da aplicacao.",
            status="rascunho",
            bloqueado=False,
        )
        db.add(cenario)
        db.commit()
        db.refresh(cenario)
        return cenario
    if cenario.bloqueado or cenario.status == "congelado":
        cenario.status = "rascunho"
        cenario.bloqueado = False
        cenario.atualizado_em = utcnow()
        db.commit()
        db.refresh(cenario)
    return cenario


def obter_cenario(db: Session, cenario_id: UUID) -> Cenario:
    cenario = db.get(Cenario, cenario_id)
    if cenario is None:
        raise CenarioNotFoundError("Cenario nao encontrado.")
    return cenario


def criar_cenario(db: Session, payload: CenarioCreate) -> Cenario:
    cenario = Cenario(
        nome=payload.nome,
        descricao=payload.descricao,
        criado_por=payload.criado_por,
        cenario_base_id=payload.cenario_base_id,
    )
    db.add(cenario)
    db.flush()
    registrar_log(db, cenario.id, "cenario", cenario.id, "criar", None, cenario.nome, payload.criado_por)
    db.commit()
    db.refresh(cenario)
    return cenario


def atualizar_cenario(db: Session, cenario_id: UUID, payload: CenarioUpdate, usuario: str | None = None) -> Cenario:
    cenario = obter_cenario(db, cenario_id)
    validar_cenario_editavel(cenario.status, cenario.bloqueado)

    allowed_status = {"rascunho", "em_analise", "aprovado", "congelado"}
    for field in ("nome", "descricao", "status"):
        value = getattr(payload, field)
        if value is None:
            continue
        if field == "status" and value not in allowed_status:
            raise CenarioStatusError("Status de cenario invalido.")
        old_value = getattr(cenario, field)
        if old_value != value:
            setattr(cenario, field, value)
            registrar_log(db, cenario.id, "cenario", cenario.id, field, old_value, value, usuario)

    cenario.atualizado_em = utcnow()
    if cenario.status == "congelado":
        cenario.bloqueado = True
    db.commit()
    db.refresh(cenario)
    return cenario


def duplicar_cenario(
    db: Session,
    cenario_id: UUID,
    nome: str | None = None,
    descricao: str | None = None,
    usuario: str | None = None,
) -> Cenario:
    origem = obter_cenario(db, cenario_id)
    novo = Cenario(
        nome=nome or duplicar_nome_cenario(origem.nome),
        descricao=descricao if descricao is not None else origem.descricao,
        status="rascunho",
        criado_por=usuario,
        cenario_base_id=origem.id,
        bloqueado=False,
    )
    db.add(novo)
    db.flush()

    for ajuste in listar_ajustes_divisionais(db, origem.id, limit=None, incluir_valor_im=False):
        db.add(
            CenarioAjusteDivisional(
                cenario_id=novo.id,
                tipo_indicador=ajuste.tipo_indicador,
                tipo_medida=ajuste.tipo_medida,
                canal=ajuste.canal,
                divisional=ajuste.divisional,
                material=ajuste.material,
                codigo_sku=ajuste.codigo_sku,
                descricao=ajuste.descricao,
                ano=ajuste.ano,
                mes=ajuste.mes,
                valor_contribuicao_comercial=ajuste.valor_contribuicao_comercial,
                valor_orcamento=ajuste.valor_orcamento,
                observacao=ajuste.observacao,
                considerar_novo_valor=ajuste.considerar_novo_valor,
                valor_base=ajuste.valor_base,
                valor_final_aplicado=ajuste.valor_final_aplicado,
                usuario_alteracao=usuario,
                data_alteracao=utcnow(),
            )
        )

    for ajuste in listar_ajustes_redes(db, origem.id, limit=None):
        db.add(
            CenarioAjusteRede(
                cenario_id=novo.id,
                rede=ajuste.rede,
                codigo_sku=ajuste.codigo_sku,
                ano=ajuste.ano,
                mes=ajuste.mes,
                tipo_medida=ajuste.tipo_medida,
                valor=ajuste.valor,
                usuario_alteracao=usuario,
                data_alteracao=utcnow(),
            )
        )

    registrar_log(db, novo.id, "cenario", novo.id, "duplicar", str(origem.id), str(novo.id), usuario)
    db.commit()
    db.refresh(novo)
    return novo


def aprovar_cenario(db: Session, cenario_id: UUID, usuario: str | None = None) -> Cenario:
    cenario = obter_cenario(db, cenario_id)
    validar_cenario_editavel(cenario.status, cenario.bloqueado)
    old_status = cenario.status
    cenario.status = "aprovado"
    cenario.atualizado_em = utcnow()
    registrar_log(db, cenario.id, "cenario", cenario.id, "status", old_status, cenario.status, usuario)
    db.commit()
    db.refresh(cenario)
    return cenario


def congelar_cenario(db: Session, cenario_id: UUID, usuario: str | None = None) -> Cenario:
    cenario = obter_cenario(db, cenario_id)
    old_status = cenario.status
    old_bloqueado = cenario.bloqueado
    cenario.status = "congelado"
    cenario.bloqueado = True
    cenario.atualizado_em = utcnow()
    registrar_log(db, cenario.id, "cenario", cenario.id, "status", old_status, cenario.status, usuario)
    registrar_log(db, cenario.id, "cenario", cenario.id, "bloqueado", old_bloqueado, True, usuario)
    db.commit()
    db.refresh(cenario)
    return cenario


def excluir_cenario_rascunho(db: Session, cenario_id: UUID, usuario: str | None = None) -> None:
    cenario = obter_cenario(db, cenario_id)
    if cenario.status != "rascunho":
        raise CenarioStatusError("Somente cenarios em rascunho podem ser excluidos.")
    db.execute(delete(CenarioResultadoAgregado).where(CenarioResultadoAgregado.cenario_id == cenario.id))
    db.execute(delete(CenarioResultadoMensal).where(CenarioResultadoMensal.cenario_id == cenario.id))
    db.execute(delete(CenarioAjusteRede).where(CenarioAjusteRede.cenario_id == cenario.id))
    db.execute(delete(CenarioAjusteDivisional).where(CenarioAjusteDivisional.cenario_id == cenario.id))
    registrar_log(db, cenario.id, "cenario", cenario.id, "excluir", cenario.nome, None, usuario)
    db.delete(cenario)
    db.commit()


def listar_ajustes_divisionais(
    db: Session,
    cenario_id: UUID,
    offset: int = 0,
    limit: int | None = 500,
    mes: int | None = None,
    canal: str | None = None,
    divisional: str | None = None,
    codigo_sku: str | None = None,
    incluir_valor_im: bool = True,
) -> list[CenarioAjusteDivisional]:
    stmt = (
        select(CenarioAjusteDivisional)
        .where(CenarioAjusteDivisional.cenario_id == cenario_id)
    )
    if mes is not None:
        stmt = stmt.where(CenarioAjusteDivisional.mes == mes)
    if canal is not None:
        stmt = stmt.where(CenarioAjusteDivisional.canal == canal)
    if divisional is not None:
        stmt = stmt.where(CenarioAjusteDivisional.divisional == divisional)
    if codigo_sku is not None:
        stmt = stmt.where(CenarioAjusteDivisional.codigo_sku == codigo_sku)

    stmt = stmt.order_by(
        CenarioAjusteDivisional.canal,
        CenarioAjusteDivisional.divisional,
        CenarioAjusteDivisional.codigo_sku,
        CenarioAjusteDivisional.ano,
        CenarioAjusteDivisional.mes,
    ).offset(offset)
    
    if limit is not None:
        stmt = stmt.limit(limit)
    ajustes = list(db.scalars(stmt))
    if incluir_valor_im:
        _anexar_valores_base_im(db, ajustes)
    return ajustes


def listar_ajustes_redes(
    db: Session,
    cenario_id: UUID,
    offset: int = 0,
    limit: int | None = 500,
    mes: int | None = None,
    rede: str | None = None,
    codigo_sku: str | None = None,
) -> list[CenarioAjusteRede]:
    stmt = (
        select(CenarioAjusteRede)
        .where(CenarioAjusteRede.cenario_id == cenario_id)
    )
    if mes is not None:
        stmt = stmt.where(CenarioAjusteRede.mes == mes)
    if rede is not None:
        stmt = stmt.where(CenarioAjusteRede.rede == rede)
    if codigo_sku is not None:
        stmt = stmt.where(CenarioAjusteRede.codigo_sku == codigo_sku)

    stmt = stmt.order_by(
        CenarioAjusteRede.rede,
        CenarioAjusteRede.codigo_sku,
        CenarioAjusteRede.ano,
        CenarioAjusteRede.mes,
        CenarioAjusteRede.tipo_medida,
    ).offset(offset)
    
    if limit is not None:
        stmt = stmt.limit(limit)
    return list(db.scalars(stmt))


def _base_im_canal(canal: str | None) -> str:
    return "REDES" if (canal or "").casefold() == "redes" else "INDEPENDENTE"


def _chave_distribuicao_im(
    tipo_indicador: str,
    tipo_medida: str,
    canal: str,
    codigo_sku: str,
    ano: int,
    mes: int,
) -> tuple[str, str, str, str, int, int]:
    return (
        tipo_indicador.casefold(),
        tipo_medida.casefold(),
        _base_im_canal(canal).casefold(),
        codigo_sku.casefold(),
        int(ano),
        int(mes),
    )


def _peso_distribuicao_im(
    valor_contribuicao: Decimal | None,
    valor_base: Decimal | None,
) -> Decimal:
    valor = valor_contribuicao if valor_contribuicao is not None else valor_base
    return abs(Decimal(str(valor or 0)))


def _distribuir_valor_im(
    valor_im_total: Decimal,
    peso: Decimal,
    peso_total: Decimal,
    quantidade: int,
) -> Decimal:
    if peso_total:
        return valor_im_total * peso / peso_total
    return valor_im_total / Decimal(max(quantidade, 1))


def _anexar_valores_base_im(
    db: Session,
    ajustes: list[CenarioAjusteDivisional],
) -> None:
    if not ajustes:
        return

    valores: dict[tuple[str, str, int, int], Decimal | None] = {}
    pesos: dict[tuple[str, str, str, str, int, int], Decimal] = {}
    quantidades: dict[tuple[str, str, str, str, int, int], int] = {}
    codigos_sku = sorted({ajuste.codigo_sku for ajuste in ajustes})
    anos = sorted({ajuste.ano for ajuste in ajustes})
    meses = sorted({ajuste.mes for ajuste in ajustes})
    canais = sorted({_base_im_canal(ajuste.canal) for ajuste in ajustes})
    cenario_id = ajustes[0].cenario_id

    for inicio in range(0, len(codigos_sku), 500):
        lote_skus = codigos_sku[inicio : inicio + 500]
        rows = db.execute(
            select(
                DimProduto.codigo_sku,
                DimCanal.nome,
                ParametroBaseIm.ano,
                ParametroBaseIm.mes,
                ParametroBaseIm.valor,
            )
            .join(DimProduto, ParametroBaseIm.produto_id == DimProduto.id)
            .join(DimCanal, ParametroBaseIm.canal_id == DimCanal.id)
            .where(
                DimProduto.codigo_sku.in_(lote_skus),
                DimCanal.nome.in_(canais),
                ParametroBaseIm.ano.in_(anos),
                ParametroBaseIm.mes.in_(meses),
            )
        ).all()
        for codigo_sku, canal, ano, mes, valor in rows:
            key = (codigo_sku.casefold(), canal.casefold(), int(ano), int(mes))
            valores[key] = Decimal(str(valor)) if valor is not None else None

        ajustes_peso = db.execute(
            select(
                CenarioAjusteDivisional.tipo_indicador,
                CenarioAjusteDivisional.tipo_medida,
                CenarioAjusteDivisional.canal,
                CenarioAjusteDivisional.codigo_sku,
                CenarioAjusteDivisional.ano,
                CenarioAjusteDivisional.mes,
                CenarioAjusteDivisional.valor_contribuicao_comercial,
                CenarioAjusteDivisional.valor_base,
            ).where(
                CenarioAjusteDivisional.cenario_id == cenario_id,
                CenarioAjusteDivisional.codigo_sku.in_(lote_skus),
                CenarioAjusteDivisional.ano.in_(anos),
                CenarioAjusteDivisional.mes.in_(meses),
            )
        ).all()
        for (
            tipo_indicador,
            tipo_medida,
            canal,
            codigo_sku,
            ano,
            mes,
            valor_contribuicao,
            valor_base,
        ) in ajustes_peso:
            key = _chave_distribuicao_im(
                tipo_indicador,
                tipo_medida,
                canal,
                codigo_sku,
                ano,
                mes,
            )
            pesos[key] = pesos.get(key, Decimal("0")) + _peso_distribuicao_im(
                valor_contribuicao,
                valor_base,
            )
            quantidades[key] = quantidades.get(key, 0) + 1

    for ajuste in ajustes:
        base_key = (
            ajuste.codigo_sku.casefold(),
            _base_im_canal(ajuste.canal).casefold(),
            int(ajuste.ano),
            int(ajuste.mes),
        )
        valor_im_total = valores.get(base_key)
        if valor_im_total is None:
            ajuste.valor_im = None
            continue

        distribuicao_key = _chave_distribuicao_im(
            ajuste.tipo_indicador,
            ajuste.tipo_medida,
            ajuste.canal,
            ajuste.codigo_sku,
            ajuste.ano,
            ajuste.mes,
        )
        peso_total = pesos.get(distribuicao_key, Decimal("0"))
        peso = _peso_distribuicao_im(
            ajuste.valor_contribuicao_comercial,
            ajuste.valor_base,
        )
        ajuste.valor_im = _distribuir_valor_im(
            valor_im_total,
            peso,
            peso_total,
            quantidades.get(distribuicao_key, 1),
        )


def upsert_ajustes_divisionais(
    db: Session,
    cenario_id: UUID,
    ajustes: list[AjusteDivisionalItem],
    usuario: str | None = None,
) -> list[CenarioAjusteDivisional]:
    cenario = obter_cenario(db, cenario_id)
    validar_cenario_editavel(cenario.status, cenario.bloqueado)

    saved: list[CenarioAjusteDivisional] = []
    for item in ajustes:
        values = item.model_dump()

        final = calcular_valor_aplicado(
            values.get("observacao"),
            bool(values.get("considerar_novo_valor")),
            values.get("valor_contribuicao_comercial"),
            values.get("valor_orcamento"),
            values.get("valor_base"),
        )
        existing = db.scalar(
            select(CenarioAjusteDivisional).where(
                CenarioAjusteDivisional.cenario_id == cenario_id,
                CenarioAjusteDivisional.tipo_indicador == item.tipo_indicador,
                CenarioAjusteDivisional.tipo_medida == item.tipo_medida,
                CenarioAjusteDivisional.canal == item.canal,
                CenarioAjusteDivisional.divisional == item.divisional,
                CenarioAjusteDivisional.codigo_sku == item.codigo_sku,
                CenarioAjusteDivisional.ano == item.ano,
                CenarioAjusteDivisional.mes == item.mes,
            )
        )
        if existing is None:
            existing = CenarioAjusteDivisional(cenario_id=cenario_id)
            db.add(existing)

        values["valor_final_aplicado"] = final
        values["usuario_alteracao"] = usuario or item.usuario_alteracao
        values["data_alteracao"] = utcnow()

        for field, value in values.items():
            old_value = getattr(existing, field, None)
            if old_value != value:
                setattr(existing, field, value)
                registrar_log(db, cenario_id, "cenario_ajuste_divisional", existing.id, field, old_value, value, usuario)
        saved.append(existing)

    cenario.atualizado_em = utcnow()
    db.commit()
    from app.services.calculation_service import recalculate_scenario_scope

    recalculate_scenario_scope(
        db,
        cenario_id,
        [
            {
                "ano": adjustment.ano,
                "mes": adjustment.mes,
                "tipo_indicador": adjustment.tipo_indicador,
                "tipo_medida": adjustment.tipo_medida,
            }
            for adjustment in saved
        ],
    )
    for ajuste in saved:
        db.refresh(ajuste)
    _anexar_valores_base_im(db, saved)
    return saved


def upsert_ajustes_redes(
    db: Session,
    cenario_id: UUID,
    ajustes: list[AjusteRedeItem],
    usuario: str | None = None,
) -> list[CenarioAjusteRede]:
    cenario = obter_cenario(db, cenario_id)
    validar_cenario_editavel(cenario.status, cenario.bloqueado)

    saved: list[CenarioAjusteRede] = []
    for item in ajustes:
        existing = db.scalar(
            select(CenarioAjusteRede).where(
                CenarioAjusteRede.cenario_id == cenario_id,
                CenarioAjusteRede.rede == item.rede,
                CenarioAjusteRede.codigo_sku == item.codigo_sku,
                CenarioAjusteRede.ano == item.ano,
                CenarioAjusteRede.mes == item.mes,
                CenarioAjusteRede.tipo_medida == item.tipo_medida,
            )
        )
        if existing is None:
            existing = CenarioAjusteRede(cenario_id=cenario_id)
            db.add(existing)

        values = item.model_dump()
        values["usuario_alteracao"] = usuario or item.usuario_alteracao
        values["data_alteracao"] = utcnow()
        for field, value in values.items():
            old_value = getattr(existing, field, None)
            if old_value != value:
                setattr(existing, field, value)
                registrar_log(db, cenario_id, "cenario_ajuste_rede", existing.id, field, old_value, value, usuario)
        saved.append(existing)

    cenario.atualizado_em = utcnow()
    db.commit()
    from app.services.calculation_service import recalculate_scenario_scope

    recalculate_scenario_scope(
        db,
        cenario_id,
        [
            {
                "ano": adjustment.ano,
                "mes": adjustment.mes,
                "tipo_indicador": _parse_rede_indicator(adjustment.tipo_medida)[0],
                "tipo_medida": _parse_rede_indicator(adjustment.tipo_medida)[1],
            }
            for adjustment in saved
        ],
    )
    for ajuste in saved:
        db.refresh(ajuste)
    return saved


def registrar_log(
    db: Session,
    cenario_id: UUID,
    entidade: str,
    entidade_id: UUID | None,
    campo: str,
    valor_anterior: object,
    valor_novo: object,
    usuario: str | None,
) -> None:
    db.add(
        CenarioLogAlteracao(
            cenario_id=cenario_id,
            entidade=entidade,
            entidade_id=entidade_id,
            campo=campo,
            valor_anterior=_serialize_log_value(valor_anterior),
            valor_novo=_serialize_log_value(valor_novo),
            usuario=usuario,
            data_alteracao=utcnow(),
        )
    )


def _serialize_log_value(value: object) -> str | None:
    if value is None:
        return None
    if isinstance(value, Decimal):
        return str(value)
    return str(value)


def _parse_rede_indicator(value: str) -> tuple[str, str]:
    normalized = (value or "").casefold()
    indicator = "sellin" if "sellin" in normalized or "sell-in" in normalized else "sellout"
    measure = "rs" if "r$" in normalized or "valor" in normalized or normalized.endswith("_rs") else "qtde"
    return indicator, measure
