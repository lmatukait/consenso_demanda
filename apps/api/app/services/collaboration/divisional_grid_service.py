from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import Decimal
from uuid import UUID

from sqlalchemy import delete, func, or_, select
from sqlalchemy.orm import Session

from app.calculation.rules import calcular_valor_aplicado
from app.calculation.scenario import validar_cenario_editavel
from app.models.entities import (
    CenarioAjusteDivisional,
    ColaboracaoAjusteDivisional,
    ColaboracaoCiclo,
    ColaboracaoSkuLiberado,
    DimCanal,
    DimCategoria,
    DimDivisional,
    DimMarca,
    DimProduto,
    DimRegional,
    DimUf,
    FatoEstoque,
    FatoPositivacao,
    FatoSellin,
    FatoSellout,
    ParametroOrcamento,
)
from app.schemas.cenarios import AjusteDivisionalItem
from app.schemas.colaboracao import (
    CollaborationCellChange,
    CollaborationCellsPatch,
    CollaborationCellHistoryEntry,
    CollaborationCellHistoryResponse,
    CollaborationCellValue,
    CollaborationColumn,
    CollaborationGridMetadata,
    CollaborationGridResponse,
    CollaborationGroup,
    CollaborationLinePatch,
    CollaborationRow,
    CollaborationSaveResponse,
    CollaborationSimulateRequest,
    CollaborationSimulateResponse,
    ColaboracaoCicloCreate,
    ColaboracaoCicloUpdate,
    ColaboracaoSkuLiberadoRead,
    ColaboracaoSkuLiberadoUpdate,
)
from app.services import cenarios
from app.services.painel import _carregar_precos_consenso, _preco_consenso
from app.services.painel_cache import invalidate_panel_cache_for_year

MONTH_LABELS = {
    1: "Jan",
    2: "Fev",
    3: "Mar",
    4: "Abr",
    5: "Mai",
    6: "Jun",
    7: "Jul",
    8: "Ago",
    9: "Set",
    10: "Out",
    11: "Nov",
    12: "Dez",
}
DEFAULT_YEAR = 2026
VALID_CYCLE_STATUS = {"rascunho", "aberto", "fechado", "congelado"}
COLLABORATION_INDICATOR = "sellout"
COLLABORATION_MEASURE = "qtde"
class CicloNotFoundError(LookupError):
    pass


class CicloBloqueadoError(ValueError):
    pass


@dataclass(frozen=True)
class GroupKey:
    canal: str
    divisional: str
    codigo_sku: str
    material: str | None
    marca: str | None


@dataclass
class GridBatchData:
    cycles: list[ColaboracaoCiclo]
    facts: dict[tuple[str, str, str, str, int], dict[int, Decimal | None]]
    budgets: dict[tuple[str, str, str, int], dict[int, Decimal | None]]
    adjustments: dict[tuple[str, str, str, str, str, int], dict[int, Decimal | None]]
    histories: dict[
        tuple[UUID, str, str, str],
        dict[int, ColaboracaoAjusteDivisional],
    ]


def utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def listar_ciclos(db: Session) -> list[ColaboracaoCiclo]:
    return list(db.scalars(select(ColaboracaoCiclo).order_by(ColaboracaoCiclo.criado_em.desc())))


def obter_ciclo_aberto(db: Session, ano: int | None = None) -> ColaboracaoCiclo | None:
    stmt = select(ColaboracaoCiclo).where(ColaboracaoCiclo.status == "aberto")
    if ano is not None:
        stmt = stmt.where(ColaboracaoCiclo.ano == ano)
    return db.scalar(stmt.order_by(ColaboracaoCiclo.criado_em.desc()))


def criar_ciclo(db: Session, payload: ColaboracaoCicloCreate) -> ColaboracaoCiclo:
    _validar_status(payload.status)
    ciclo = ColaboracaoCiclo(**payload.model_dump())
    ciclo.mes_corte = _mes_corte_para_inicio(ciclo.mes_inicio_editavel)
    db.add(ciclo)
    if ciclo.status == "aberto":
        _fechar_outros_ciclos_abertos(db, ciclo.ano, ciclo)
    db.commit()
    db.refresh(ciclo)
    invalidate_panel_cache_for_year(ciclo.ano)
    return ciclo


def atualizar_ciclo(
    db: Session,
    ciclo_id: UUID,
    payload: ColaboracaoCicloUpdate,
) -> ColaboracaoCiclo:
    ciclo = obter_ciclo(db, ciclo_id)
    values = payload.model_dump(exclude_unset=True)
    if "status" in values:
        _validar_status(values["status"])
    for field, value in values.items():
        setattr(ciclo, field, value)
    ciclo.mes_corte = _mes_corte_para_inicio(ciclo.mes_inicio_editavel)
    if ciclo.status == "aberto":
        ciclo.bloqueado = False
        _fechar_outros_ciclos_abertos(db, ciclo.ano, ciclo)
    ciclo.atualizado_em = utcnow()
    db.commit()
    db.refresh(ciclo)
    invalidate_panel_cache_for_year(ciclo.ano)
    return ciclo


def abrir_ciclo(db: Session, ciclo_id: UUID) -> ColaboracaoCiclo:
    ciclo = obter_ciclo(db, ciclo_id)
    ciclo.mes_corte = _mes_corte_para_inicio(ciclo.mes_inicio_editavel)
    ciclo.status = "aberto"
    ciclo.bloqueado = False
    ciclo.atualizado_em = utcnow()
    _fechar_outros_ciclos_abertos(db, ciclo.ano, ciclo)
    db.commit()
    db.refresh(ciclo)
    invalidate_panel_cache_for_year(ciclo.ano)
    return ciclo


def fechar_ciclo(db: Session, ciclo_id: UUID) -> ColaboracaoCiclo:
    ciclo = obter_ciclo(db, ciclo_id)
    ciclo.status = "fechado"
    ciclo.atualizado_em = utcnow()
    db.commit()
    db.refresh(ciclo)
    invalidate_panel_cache_for_year(ciclo.ano)
    return ciclo


def congelar_ciclo(db: Session, ciclo_id: UUID) -> ColaboracaoCiclo:
    ciclo = obter_ciclo(db, ciclo_id)
    ciclo.status = "congelado"
    ciclo.bloqueado = True
    ciclo.atualizado_em = utcnow()
    db.commit()
    db.refresh(ciclo)
    invalidate_panel_cache_for_year(ciclo.ano)
    return ciclo


def obter_ciclo(db: Session, ciclo_id: UUID) -> ColaboracaoCiclo:
    ciclo = db.get(ColaboracaoCiclo, ciclo_id)
    if ciclo is None:
        raise CicloNotFoundError("Ciclo colaborativo nao encontrado.")
    return ciclo


def obter_ciclo_referencia(db: Session, ano: int = DEFAULT_YEAR) -> ColaboracaoCiclo:
    ciclo = obter_ciclo_aberto(db, ano)
    if ciclo is None:
        ciclo = db.scalar(
            select(ColaboracaoCiclo)
            .where(ColaboracaoCiclo.ano == ano)
            .order_by(ColaboracaoCiclo.criado_em.desc())
        )
    if ciclo is not None:
        return ciclo
    ciclo = ColaboracaoCiclo(
        nome=f"Ciclo Maio {ano}",
        ano=ano,
        mes_corte=4,
        mes_inicio_editavel=5,
        status="aberto",
        bloqueado=False,
    )
    db.add(ciclo)
    db.commit()
    db.refresh(ciclo)
    return ciclo


def listar_skus_liberados(db: Session, ciclo_id: UUID) -> list[ColaboracaoSkuLiberadoRead]:
    obter_ciclo(db, ciclo_id)
    stmt = (
        select(ColaboracaoSkuLiberado, DimMarca.nome)
        .outerjoin(DimProduto, ColaboracaoSkuLiberado.codigo_sku == DimProduto.codigo_sku)
        .outerjoin(DimMarca, DimProduto.marca_id == DimMarca.id)
        .where(ColaboracaoSkuLiberado.ciclo_id == ciclo_id)
        .order_by(ColaboracaoSkuLiberado.codigo_sku)
    )
    return [
        ColaboracaoSkuLiberadoRead(
            id=item.id,
            ciclo_id=item.ciclo_id,
            codigo_sku=item.codigo_sku,
            material=item.material,
            marca=marca,
            ativo=bool(item.ativo),
            criado_em=item.criado_em,
            atualizado_em=item.atualizado_em,
        )
        for item, marca in db.execute(stmt)
    ]


def substituir_skus_liberados(
    db: Session,
    ciclo_id: UUID,
    payload: ColaboracaoSkuLiberadoUpdate,
) -> list[ColaboracaoSkuLiberadoRead]:
    ciclo = obter_ciclo(db, ciclo_id)
    db.execute(delete(ColaboracaoSkuLiberado).where(ColaboracaoSkuLiberado.ciclo_id == ciclo_id))
    ciclo.skus_liberados_configurados = not payload.todos_liberados
    ciclo.atualizado_em = utcnow()
    if not payload.todos_liberados:
        produtos = _produtos_por_sku(db, payload.codigos_sku)
        now = utcnow()
        for codigo_sku in _normalizar_codigos_sku(payload.codigos_sku):
            produto = produtos.get(codigo_sku.casefold())
            db.add(
                ColaboracaoSkuLiberado(
                    ciclo_id=ciclo_id,
                    codigo_sku=codigo_sku,
                    material=produto.material if produto else None,
                    ativo=True,
                    criado_em=now,
                )
            )
    db.commit()
    return listar_skus_liberados(db, ciclo_id)


def build_grid_columns() -> list[CollaborationColumn]:
    base = [
        ("tipo", "Tipo"),
        ("medida", "Medida"),
        ("ano", "Ano"),
        ("descricao", "Descrição"),
        ("canal", "Canal"),
        ("divisional", "Divisional"),
        ("material", "Material"),
        ("codigo_sku", "Código"),
    ]
    columns = [CollaborationColumn(key=key, label=label) for key, label in base]
    columns.extend(
        CollaborationColumn(key=str(month), label=label, month=month)
        for month, label in MONTH_LABELS.items()
    )
    columns.extend(
        [
            CollaborationColumn(key="ano_total", label="Ano"),
            CollaborationColumn(key="media", label="Média"),
            CollaborationColumn(key="observacao", label="Observação"),
        ]
    )
    return columns


def month_is_editable(ciclo: ColaboracaoCiclo, month: int, scenario_locked: bool = False) -> bool:
    return (
        not scenario_locked
        and not ciclo.bloqueado
        and ciclo.status == "aberto"
        and month >= ciclo.mes_inicio_editavel
    )


def sku_is_released(db: Session, ciclo: ColaboracaoCiclo, codigo_sku: str) -> bool:
    if not ciclo.skus_liberados_configurados:
        return True
    return (
        db.scalar(
            select(ColaboracaoSkuLiberado.id).where(
                ColaboracaoSkuLiberado.ciclo_id == ciclo.id,
                ColaboracaoSkuLiberado.codigo_sku == codigo_sku,
                ColaboracaoSkuLiberado.ativo.is_(True),
            )
        )
        is not None
    )


def montar_grade_divisional(
    db: Session,
    cenario_id: UUID,
    *,
    ciclo_id: UUID | None = None,
    canal: str | None = None,
    divisional: str | None = None,
    regional: str | None = None,
    marca: str | None = None,
    submarca: str | None = None,
    categoria: str | None = None,
    codigo_sku: str | None = None,
    medida: str | None = None,
    unidade: str | None = None,
    search: str | None = None,
    page: int = 1,
    page_size: int = 25,
) -> CollaborationGridResponse:
    cenario = cenarios.obter_cenario(db, cenario_id)
    ciclo = obter_ciclo(db, ciclo_id) if ciclo_id else obter_ciclo_referencia(db)
    page = max(page, 1)
    page_size = max(min(page_size, 100), 1)
    released_skus = _released_sku_codes(db, ciclo)

    filters = {
        "canal": canal,
        "divisional": divisional,
        "regional": regional,
        "marca": marca,
        "submarca": submarca,
        "categoria": categoria,
        "codigo_sku": codigo_sku,
        "medida": "Todos",
        "unidade": "Qtde",
        "search": search,
    }

    total_groups, selected_groups = _load_group_keys_page(
        db,
        year=ciclo.ano,
        canal=canal,
        divisional=divisional,
        regional=regional,
        marca=marca,
        submarca=submarca,
        categoria=categoria,
        codigo_sku=codigo_sku,
        search=search,
        released_skus=released_skus,
        page=page,
        page_size=page_size,
    )
    scenario_locked = bool(cenario.bloqueado or cenario.status == "congelado")
    selected_skus = {group.codigo_sku for group in selected_groups}
    selected_channels = {group.canal for group in selected_groups}
    selected_channels.update({"Independente", "Redes"})
    consensus_prices = _carregar_precos_consenso(
        db,
        scenario_year=ciclo.ano,
        indicador="sellout",
        codigo_skus=selected_skus,
        canais=selected_channels,
    )
    collaboration_cycles = _collaboration_cycles_for_year(db, ciclo)
    batch_data = _load_grid_batch_data(
        db,
        cenario_id,
        ciclo,
        selected_groups,
        collaboration_cycles,
    )
    groups = [
        _build_group_rows_batched(
            ciclo,
            group,
            scenario_locked,
            consensus_prices,
            batch_data,
        )
        for group in selected_groups
    ]

    return CollaborationGridResponse(
        metadata=CollaborationGridMetadata(
            cenario_id=cenario_id,
            ciclo_id=ciclo.id,
            ano=ciclo.ano,
            mes_corte=ciclo.mes_corte,
            mes_inicio_editavel=ciclo.mes_inicio_editavel,
            filtros=filters,
            page=page,
            page_size=page_size,
            total_groups=total_groups,
        ),
        columns=build_grid_columns(),
        groups=groups,
    )


def salvar_celulas(
    db: Session,
    cenario_id: UUID,
    payload: CollaborationCellsPatch,
) -> CollaborationSaveResponse:
    cenario = cenarios.obter_cenario(db, cenario_id)
    validar_cenario_editavel(cenario.status, cenario.bloqueado)
    ciclo = obter_ciclo(db, payload.ciclo_id)
    _validar_ciclo_editavel(ciclo)

    history_rows: list[ColaboracaoAjusteDivisional] = []
    mirror_items: list[AjusteDivisionalItem] = []
    for change in payload.changes:
        if not month_is_editable(ciclo, change.mes):
            raise CicloBloqueadoError("Mes realizado ou ciclo fechado nao pode ser editado.")
        if not sku_is_released(db, ciclo, change.codigo_sku):
            raise CicloBloqueadoError("SKU nao liberado para colaboracao neste ciclo.")
        tipo_indicador, tipo_medida = COLLABORATION_INDICATOR, COLLABORATION_MEASURE
        history = _upsert_history_cell(
            db,
            cenario_id,
            ciclo,
            change,
            tipo_indicador,
            tipo_medida,
            usuario=payload.usuario,
        )
        history_rows.append(history)
        mirror_items.append(_history_to_ajuste_item(history))

    if mirror_items:
        cenarios.upsert_ajustes_divisionais(db, cenario_id, mirror_items, payload.usuario)
    return CollaborationSaveResponse(saved=len(history_rows), recalculated_scopes=len(mirror_items))


def salvar_linha(
    db: Session,
    cenario_id: UUID,
    payload: CollaborationLinePatch,
) -> CollaborationSaveResponse:
    cenario = cenarios.obter_cenario(db, cenario_id)
    validar_cenario_editavel(cenario.status, cenario.bloqueado)
    ciclo = obter_ciclo(db, payload.ciclo_id)
    _validar_ciclo_editavel(ciclo)
    tipo_indicador, tipo_medida = COLLABORATION_INDICATOR, COLLABORATION_MEASURE
    if not sku_is_released(db, ciclo, payload.codigo_sku):
        raise CicloBloqueadoError("SKU nao liberado para colaboracao neste ciclo.")

    mirror_items: list[AjusteDivisionalItem] = []
    for month in range(1, 13):
        existing = _find_history(
            db,
            cenario_id,
            ciclo.id,
            tipo_indicador,
            tipo_medida,
            payload.canal,
            payload.divisional,
            payload.codigo_sku,
            payload.ano,
            month,
        )
        if existing is None:
            existing = _history_from_current_or_empty(
                db,
                cenario_id,
                ciclo,
                tipo_indicador,
                tipo_medida,
                payload.canal,
                payload.divisional,
                payload.codigo_sku,
                payload.material,
                payload.ano,
                month,
            )
            db.add(existing)
        old_obs = existing.observacao
        old_considerar = existing.considerar_novo_valor
        existing.observacao = payload.observacao
        existing.considerar_novo_valor = payload.considerar_novo_valor
        existing.valor_final_aplicado = calcular_valor_aplicado(
            existing.observacao,
            existing.considerar_novo_valor,
            existing.valor_contribuicao_comercial,
            existing.valor_orcamento,
            existing.valor_base,
        )
        existing.usuario_alteracao = payload.usuario
        existing.data_alteracao = utcnow()
        if old_obs != existing.observacao:
            cenarios.registrar_log(
                db,
                cenario_id,
                "colaboracao_ajuste_divisional",
                existing.id,
                "observacao",
                old_obs,
                existing.observacao,
                payload.usuario,
            )
        if old_considerar != existing.considerar_novo_valor:
            cenarios.registrar_log(
                db,
                cenario_id,
                "colaboracao_ajuste_divisional",
                existing.id,
                "considerar_novo_valor",
                old_considerar,
                existing.considerar_novo_valor,
                payload.usuario,
            )
        mirror_items.append(_history_to_ajuste_item(existing))

    cenarios.upsert_ajustes_divisionais(db, cenario_id, mirror_items, payload.usuario)
    return CollaborationSaveResponse(saved=len(mirror_items), recalculated_scopes=len(mirror_items))


def simular_impacto(
    db: Session,
    cenario_id: UUID,
    payload: CollaborationSimulateRequest,
) -> CollaborationSimulateResponse:
    obter_ciclo(db, payload.ciclo_id)
    cenarios.obter_cenario(db, cenario_id)
    impacto = Decimal("0")
    for change in payload.changes:
        tipo_indicador, tipo_medida = COLLABORATION_INDICATOR, COLLABORATION_MEASURE
        current = _find_current_adjustment(
            db,
            cenario_id,
            tipo_indicador,
            tipo_medida,
            change.canal,
            change.divisional,
            change.codigo_sku,
            change.ano,
            change.mes,
        )
        old_value = Decimal(str(current.valor_contribuicao_comercial or 0)) if current else Decimal("0")
        new_value = Decimal(str(change.valor_contribuicao_comercial or 0))
        impacto += new_value - old_value
    return CollaborationSimulateResponse(
        changed_cells=len(payload.changes),
        impacto_total=impacto,
        panel_impact={"mensagem": "Impacto preliminar calculado sem persistir."}
        if payload.return_panel_impact
        else None,
    )


def recalcular_escopo_colaboracao(
    db: Session,
    cenario_id: UUID,
    ciclo_id: UUID,
) -> CollaborationSaveResponse:
    obter_ciclo(db, ciclo_id)
    from app.services.calculation_service import recalculate_scenario_scope

    scopes = [
        {
            "ano": ano,
            "mes": mes,
            "tipo_indicador": tipo_indicador,
            "tipo_medida": tipo_medida,
        }
        for ano, mes, tipo_indicador, tipo_medida in db.execute(
            select(
                ColaboracaoAjusteDivisional.ano,
                ColaboracaoAjusteDivisional.mes,
                ColaboracaoAjusteDivisional.tipo_indicador,
                ColaboracaoAjusteDivisional.tipo_medida,
            )
            .where(
                ColaboracaoAjusteDivisional.cenario_id == cenario_id,
                ColaboracaoAjusteDivisional.ciclo_id == ciclo_id,
            )
            .distinct()
        )
    ]
    recalculate_scenario_scope(db, cenario_id, scopes)
    return CollaborationSaveResponse(saved=0, recalculated_scopes=len(scopes))


def listar_historico_celula(
    db: Session,
    cenario_id: UUID,
    *,
    canal: str,
    divisional: str,
    codigo_sku: str,
    ano: int,
    mes: int,
) -> CollaborationCellHistoryResponse:
    cenarios.obter_cenario(db, cenario_id)
    stmt = (
        select(ColaboracaoAjusteDivisional, ColaboracaoCiclo)
        .join(ColaboracaoCiclo, ColaboracaoAjusteDivisional.ciclo_id == ColaboracaoCiclo.id)
        .where(
            ColaboracaoAjusteDivisional.cenario_id == cenario_id,
            ColaboracaoAjusteDivisional.tipo_indicador == COLLABORATION_INDICATOR,
            ColaboracaoAjusteDivisional.tipo_medida == COLLABORATION_MEASURE,
            ColaboracaoAjusteDivisional.canal == canal,
            ColaboracaoAjusteDivisional.divisional == divisional,
            ColaboracaoAjusteDivisional.codigo_sku == codigo_sku,
            ColaboracaoAjusteDivisional.ano == ano,
            ColaboracaoAjusteDivisional.mes == mes,
        )
        .order_by(ColaboracaoCiclo.mes_inicio_editavel, ColaboracaoCiclo.criado_em)
    )
    entries: list[CollaborationCellHistoryEntry] = []
    for ajuste, ciclo in db.execute(stmt):
        valor_exibido = calcular_valor_aplicado(
            ajuste.observacao,
            bool(ajuste.considerar_novo_valor),
            ajuste.valor_contribuicao_comercial,
            ajuste.valor_orcamento,
            ajuste.valor_base,
        )
        entries.append(
            CollaborationCellHistoryEntry(
                ciclo_id=ciclo.id,
                ciclo_nome=ciclo.nome,
                ciclo_status=ciclo.status,
                mes_inicio_editavel=ciclo.mes_inicio_editavel,
                valor_contribuicao_comercial=ajuste.valor_contribuicao_comercial,
                valor_orcamento=ajuste.valor_orcamento,
                valor_base=ajuste.valor_base,
                valor_final_aplicado=ajuste.valor_final_aplicado,
                valor_exibido=valor_exibido,
                observacao=ajuste.observacao,
                considerar_novo_valor=bool(ajuste.considerar_novo_valor),
                origem=ajuste.origem,
                usuario_alteracao=ajuste.usuario_alteracao,
                data_alteracao=ajuste.data_alteracao,
            )
        )
    return CollaborationCellHistoryResponse(
        cenario_id=cenario_id,
        canal=canal,
        divisional=divisional,
        codigo_sku=codigo_sku,
        ano=ano,
        mes=mes,
        entries=entries,
    )


def _load_grid_batch_data(
    db: Session,
    cenario_id: UUID,
    ciclo: ColaboracaoCiclo,
    groups: list[GroupKey],
    cycles: list[ColaboracaoCiclo],
) -> GridBatchData:
    batch = GridBatchData(cycles=cycles, facts={}, budgets={}, adjustments={}, histories={})
    if not groups:
        return batch

    sku_codes = {group.codigo_sku for group in groups}
    channel_names = {group.canal for group in groups}
    divisional_names = {group.divisional for group in groups}

    fact_specs = (
        ("positivacao", FatoPositivacao, range(ciclo.ano - 3, ciclo.ano + 1)),
        ("sellout", FatoSellout, range(ciclo.ano - 3, ciclo.ano + 1)),
        ("estoque", FatoEstoque, (ciclo.ano,)),
    )
    for source, fact_model, years in fact_specs:
        stmt = (
            select(
                DimCanal.nome,
                DimDivisional.nome,
                DimProduto.codigo_sku,
                fact_model.ano,
                fact_model.mes,
                func.coalesce(func.sum(fact_model.quantidade), 0),
            )
            .join(DimProduto, fact_model.produto_id == DimProduto.id)
            .join(DimCanal, fact_model.canal_id == DimCanal.id)
            .join(DimDivisional, fact_model.divisional_id == DimDivisional.id)
            .where(
                fact_model.ano.in_(list(years)),
                DimProduto.codigo_sku.in_(sku_codes),
                DimCanal.nome.in_(channel_names),
                DimDivisional.nome.in_(divisional_names),
            )
            .group_by(
                DimCanal.nome,
                DimDivisional.nome,
                DimProduto.codigo_sku,
                fact_model.ano,
                fact_model.mes,
            )
        )
        for canal, divisional, codigo_sku, ano, mes, value in db.execute(stmt):
            key = (source, canal, divisional, codigo_sku, int(ano))
            batch.facts.setdefault(key, {})[int(mes)] = Decimal(str(value or 0))

    budget_stmt = (
        select(
            DimCanal.nome,
            DimDivisional.nome,
            DimProduto.codigo_sku,
            ParametroOrcamento.ano,
            ParametroOrcamento.mes,
            func.coalesce(func.sum(ParametroOrcamento.sellout_quantidade), 0),
        )
        .join(DimProduto, ParametroOrcamento.produto_id == DimProduto.id)
        .join(DimCanal, ParametroOrcamento.canal_id == DimCanal.id)
        .join(DimDivisional, ParametroOrcamento.divisional_id == DimDivisional.id)
        .where(
            ParametroOrcamento.ano == ciclo.ano,
            DimProduto.codigo_sku.in_(sku_codes),
            DimCanal.nome.in_(channel_names),
            DimDivisional.nome.in_(divisional_names),
        )
        .group_by(
            DimCanal.nome,
            DimDivisional.nome,
            DimProduto.codigo_sku,
            ParametroOrcamento.ano,
            ParametroOrcamento.mes,
        )
    )
    for canal, divisional, codigo_sku, ano, mes, value in db.execute(budget_stmt):
        key = (canal, divisional, codigo_sku, int(ano))
        batch.budgets.setdefault(key, {})[int(mes)] = Decimal(str(value or 0))

    adjustment_stmt = (
        select(
            CenarioAjusteDivisional.tipo_indicador,
            CenarioAjusteDivisional.tipo_medida,
            CenarioAjusteDivisional.canal,
            CenarioAjusteDivisional.divisional,
            CenarioAjusteDivisional.codigo_sku,
            CenarioAjusteDivisional.ano,
            CenarioAjusteDivisional.mes,
            func.coalesce(func.sum(CenarioAjusteDivisional.valor_base), 0),
        )
        .where(
            CenarioAjusteDivisional.cenario_id == cenario_id,
            CenarioAjusteDivisional.tipo_indicador.in_(("positivacao", "sellout")),
            CenarioAjusteDivisional.tipo_medida == "qtde",
            CenarioAjusteDivisional.ano == ciclo.ano,
            CenarioAjusteDivisional.canal.in_(channel_names),
            CenarioAjusteDivisional.divisional.in_(divisional_names),
            CenarioAjusteDivisional.codigo_sku.in_(sku_codes),
            CenarioAjusteDivisional.valor_base.is_not(None),
        )
        .group_by(
            CenarioAjusteDivisional.tipo_indicador,
            CenarioAjusteDivisional.tipo_medida,
            CenarioAjusteDivisional.canal,
            CenarioAjusteDivisional.divisional,
            CenarioAjusteDivisional.codigo_sku,
            CenarioAjusteDivisional.ano,
            CenarioAjusteDivisional.mes,
        )
    )
    for indicador, medida, canal, divisional, codigo_sku, ano, mes, value in db.execute(
        adjustment_stmt
    ):
        key = (indicador, medida, canal, divisional, codigo_sku, int(ano))
        batch.adjustments.setdefault(key, {})[int(mes)] = Decimal(str(value or 0))

    cycle_ids = [item.id for item in cycles]
    history_stmt = select(ColaboracaoAjusteDivisional).where(
        ColaboracaoAjusteDivisional.cenario_id == cenario_id,
        ColaboracaoAjusteDivisional.ciclo_id.in_(cycle_ids),
        ColaboracaoAjusteDivisional.tipo_indicador == COLLABORATION_INDICATOR,
        ColaboracaoAjusteDivisional.tipo_medida == COLLABORATION_MEASURE,
        ColaboracaoAjusteDivisional.ano == ciclo.ano,
        ColaboracaoAjusteDivisional.canal.in_(channel_names),
        ColaboracaoAjusteDivisional.divisional.in_(divisional_names),
        ColaboracaoAjusteDivisional.codigo_sku.in_(sku_codes),
    )
    for record in db.scalars(history_stmt):
        key = (record.ciclo_id, record.canal, record.divisional, record.codigo_sku)
        batch.histories.setdefault(key, {})[int(record.mes)] = record
    return batch


def _batch_month_values(
    source: dict[tuple, dict[int, Decimal | None]],
    key: tuple,
) -> dict[int, Decimal | None]:
    stored = source.get(key, {})
    return {month: stored.get(month) for month in range(1, 13)}


def _build_group_rows_batched(
    ciclo: ColaboracaoCiclo,
    group: GroupKey,
    scenario_locked: bool,
    consensus_prices: dict[tuple[str, int, str, str | None], Decimal],
    batch: GridBatchData,
) -> CollaborationGroup:
    rows: list[CollaborationRow] = []
    for year in (2023, 2024, 2025):
        rows.append(_batch_reference_row(batch, group, "positivacao", "positivacao", "qtde", year, "Positivação"))
    rows.append(_batch_sellout_per_positivation_row(batch, group, 2025, "Giro de Unidades por PDV"))
    rows.append(
        _batch_adjustment_row(
            batch,
            group,
            "positivacao",
            "qtde",
            ciclo.ano,
            "Positivação - Realizado YTD + Projeção YTG",
        )
    )
    rows.append(_batch_sellout_per_positivation_row(batch, group, ciclo.ano, "Giro de Unidades por PDV"))
    rows.append(_batch_reference_row(batch, group, "estoque", "estoque", "qtde", ciclo.ano, "Dias de Estoque"))
    rows.append(_empty_reference_row(group, "atributo", "texto", ciclo.ano, "Marcas Foco"))
    rows.append(_empty_reference_row(group, "atributo", "texto", ciclo.ano, "Lançamento Estratégico"))

    for year in (2023, 2024, 2025):
        rows.append(_batch_reference_row(batch, group, "sellout", "sellout", "qtde", year, "Real"))
    rows.append(_batch_budget_row(batch, group, ciclo.ano, "Orçamento"))
    rows.append(
        _batch_adjustment_row(
            batch,
            group,
            "sellout",
            "qtde",
            ciclo.ano,
            "Real + Projeção Estatística",
        )
    )
    rows.append(
        _empty_reference_row(
            group,
            "sellout",
            "qtde",
            ciclo.ano,
            "Real + Projeção Estatística Mercado",
        )
    )

    for cycle in batch.cycles:
        collaboration_row = _batch_collaboration_row(
            cycle,
            group,
            scenario_locked,
            batch,
            force_readonly=cycle.id != ciclo.id,
        )
        rows.append(collaboration_row)
        if cycle.id == ciclo.id:
            rows.append(_consensus_value_row(group, collaboration_row, consensus_prices))

    return CollaborationGroup(
        group_key=f"{group.canal}|{group.divisional}|{group.codigo_sku}",
        canal=group.canal,
        divisional=group.divisional,
        codigo_sku=group.codigo_sku,
        material=group.material,
        marca=group.marca,
        rows=rows,
    )


def _batch_reference_row(
    batch: GridBatchData,
    group: GroupKey,
    source_name: str,
    tipo_indicador: str,
    tipo_medida: str,
    year: int,
    descricao: str,
) -> CollaborationRow:
    values = _batch_month_values(
        batch.facts,
        (source_name, group.canal, group.divisional, group.codigo_sku, year),
    )
    return _make_row(
        group,
        tipo_indicador,
        tipo_medida,
        year,
        descricao,
        source="fato_normalizado",
        editable=False,
        values=values,
    )


def _batch_budget_row(
    batch: GridBatchData,
    group: GroupKey,
    year: int,
    descricao: str,
) -> CollaborationRow:
    values = _batch_month_values(batch.budgets, (group.canal, group.divisional, group.codigo_sku, year))
    return _make_row(
        group,
        "sellout",
        "qtde",
        year,
        descricao,
        source="parametro_orcamento",
        editable=False,
        values=values,
    )


def _batch_adjustment_row(
    batch: GridBatchData,
    group: GroupKey,
    tipo_indicador: str,
    tipo_medida: str,
    year: int,
    descricao: str,
) -> CollaborationRow:
    values = _batch_month_values(
        batch.adjustments,
        (tipo_indicador, tipo_medida, group.canal, group.divisional, group.codigo_sku, year),
    )
    return _make_row(
        group,
        tipo_indicador,
        tipo_medida,
        year,
        descricao,
        source="cenario_ajuste_divisional",
        editable=False,
        values=values,
    )


def _batch_sellout_per_positivation_row(
    batch: GridBatchData,
    group: GroupKey,
    year: int,
    descricao: str,
) -> CollaborationRow:
    sellout = _batch_month_values(
        batch.facts,
        ("sellout", group.canal, group.divisional, group.codigo_sku, year),
    )
    positivacao = _batch_month_values(
        batch.facts,
        ("positivacao", group.canal, group.divisional, group.codigo_sku, year),
    )
    values: dict[int, Decimal | None] = {}
    for month in range(1, 13):
        denominator = Decimal(str(positivacao.get(month) or 0))
        values[month] = Decimal(str(sellout.get(month) or 0)) / denominator if denominator else None
    return _make_row(
        group,
        "giro",
        "indice",
        year,
        descricao,
        source="calculado_existente",
        editable=False,
        values=values,
    )


def _batch_collaboration_row(
    ciclo: ColaboracaoCiclo,
    group: GroupKey,
    scenario_locked: bool,
    batch: GridBatchData,
    *,
    force_readonly: bool,
) -> CollaborationRow:
    budget = _batch_month_values(
        batch.budgets,
        (group.canal, group.divisional, group.codigo_sku, ciclo.ano),
    )
    previous = _batch_previous_collaboration_values(batch, ciclo, group)
    values = (
        {
            month: previous.get(month) if previous.get(month) is not None else budget.get(month)
            for month in range(1, 13)
        }
        if any(value is not None for value in previous.values())
        else budget
    )

    observacao = "Contribuição Comercial"
    considerar = True
    history = batch.histories.get((ciclo.id, group.canal, group.divisional, group.codigo_sku), {})
    for month in sorted(history):
        record = history[month]
        values[int(month)] = calcular_valor_aplicado(
            record.observacao,
            bool(record.considerar_novo_valor),
            record.valor_contribuicao_comercial,
            record.valor_orcamento,
            record.valor_base,
        )
        observacao = record.observacao or observacao
        considerar = bool(record.considerar_novo_valor)

    row = _make_row(
        group,
        "sellout",
        "qtde",
        ciclo.ano,
        f"Real + Colaboração Comercial - {ciclo.nome}",
        source="colaboracao_divisional",
        editable=not force_readonly
        and not scenario_locked
        and ciclo.status == "aberto"
        and not ciclo.bloqueado,
        values=values,
        editable_months={
            month
            for month in range(1, 13)
            if not force_readonly and month_is_editable(ciclo, month, scenario_locked)
        },
    )
    row.observacao = observacao
    row.considerar_novo_valor = considerar
    return row


def _batch_previous_collaboration_values(
    batch: GridBatchData,
    ciclo: ColaboracaoCiclo,
    group: GroupKey,
) -> dict[int, Decimal | None]:
    values: dict[int, Decimal | None] = {month: None for month in range(1, 13)}
    previous_cycles = sorted(
        (
            item
            for item in batch.cycles
            if item.ano == ciclo.ano and item.mes_inicio_editavel < ciclo.mes_inicio_editavel
        ),
        key=lambda item: (item.mes_inicio_editavel, item.criado_em or datetime.min),
        reverse=True,
    )
    for month in range(1, 13):
        for previous_cycle in previous_cycles:
            history = batch.histories.get(
                (previous_cycle.id, group.canal, group.divisional, group.codigo_sku),
                {},
            )
            record = history.get(month)
            if record is None:
                continue
            values[month] = calcular_valor_aplicado(
                record.observacao,
                bool(record.considerar_novo_valor),
                record.valor_contribuicao_comercial,
                record.valor_orcamento,
                record.valor_base,
            )
            break
    return values


def _build_group_rows(
    db: Session,
    cenario_id: UUID,
    ciclo: ColaboracaoCiclo,
    group: GroupKey,
    tipo_indicador: str,
    tipo_medida: str,
    scenario_locked: bool,
    *,
    show_all_indicators: bool = False,
    consensus_prices: dict[tuple[str, int, str, str | None], Decimal] | None = None,
) -> CollaborationGroup:
    if show_all_indicators:
        rows = _all_indicator_rows(
            db,
            cenario_id,
            ciclo,
            group,
            scenario_locked,
            consensus_prices or {},
        )
        return CollaborationGroup(
            group_key=f"{group.canal}|{group.divisional}|{group.codigo_sku}",
            canal=group.canal,
            divisional=group.divisional,
            codigo_sku=group.codigo_sku,
            material=group.material,
            marca=group.marca,
            rows=rows,
        )

    rows: list[CollaborationRow] = []
    if tipo_indicador in {"sellout", "sellin"}:
        fact_model = FatoSellout if tipo_indicador == "sellout" else FatoSellin
        for year in (2023, 2024, 2025):
            rows.append(
                _reference_row(
                    db,
                    fact_model,
                    group,
                    tipo_indicador,
                    tipo_medida,
                    year,
                    f"Real {year}",
                )
            )
        rows.append(_budget_row(db, group, tipo_indicador, tipo_medida, ciclo.ano))
    elif tipo_indicador == "positivacao":
        for year in (2023, 2024, 2025, ciclo.ano):
            rows.append(
                _reference_row(
                    db,
                    FatoPositivacao,
                    group,
                    tipo_indicador,
                    "qtde",
                    year,
                    f"Positivação {year}",
                )
            )
    elif tipo_indicador == "estoque":
        rows.append(
            _reference_row(db, FatoEstoque, group, tipo_indicador, "qtde", ciclo.ano, "Dias de Estoque")
        )

    collaboration_row = _collaboration_row(
        db,
        cenario_id,
        ciclo,
        group,
        tipo_indicador,
        tipo_medida,
        scenario_locked,
    )
    rows.append(collaboration_row)
    if tipo_indicador == "sellout" and tipo_medida == "qtde":
        rows.append(_consensus_value_row(group, collaboration_row, consensus_prices or {}))
    return CollaborationGroup(
        group_key=f"{group.canal}|{group.divisional}|{group.codigo_sku}",
        canal=group.canal,
        divisional=group.divisional,
        codigo_sku=group.codigo_sku,
        material=group.material,
        marca=group.marca,
        rows=rows,
    )


def _all_indicator_rows(
    db: Session,
    cenario_id: UUID,
    ciclo: ColaboracaoCiclo,
    group: GroupKey,
    scenario_locked: bool,
    consensus_prices: dict[tuple[str, int, str, str | None], Decimal],
) -> list[CollaborationRow]:
    rows: list[CollaborationRow] = []
    for year in (2023, 2024, 2025):
        rows.append(
            _reference_row(db, FatoPositivacao, group, "positivacao", "qtde", year, "Positivação")
        )
    rows.append(_sellout_per_positivation_row(db, group, 2025, "Giro de Unidades por PDV"))
    rows.append(
        _adjustment_reference_row(
            db,
            cenario_id,
            group,
            "positivacao",
            "qtde",
            ciclo.ano,
            "Positivação - Realizado YTD + Projeção YTG",
            "valor_base",
        )
    )
    rows.append(_sellout_per_positivation_row(db, group, ciclo.ano, "Giro de Unidades por PDV"))
    rows.append(_reference_row(db, FatoEstoque, group, "estoque", "qtde", ciclo.ano, "Dias de Estoque"))
    rows.append(_empty_reference_row(group, "atributo", "texto", ciclo.ano, "Marcas Foco"))
    rows.append(_empty_reference_row(group, "atributo", "texto", ciclo.ano, "Lançamento Estratégico"))

    for year in (2023, 2024, 2025):
        rows.append(_reference_row(db, FatoSellout, group, "sellout", "qtde", year, "Real"))
    rows.append(_budget_row(db, group, "sellout", "qtde", ciclo.ano, descricao="Orçamento"))
    rows.append(
        _adjustment_reference_row(
            db,
            cenario_id,
            group,
            "sellout",
            "qtde",
            ciclo.ano,
            "Real + Projeção Estatística",
            "valor_base",
        )
    )
    rows.append(
        _empty_reference_row(
            group,
            "sellout",
            "qtde",
            ciclo.ano,
            "Real + Projeção Estatística Mercado",
        )
    )

    for cycle in _collaboration_cycles_for_year(db, ciclo):
        collaboration_row = _collaboration_row(
            db,
            cenario_id,
            cycle,
            group,
            "sellout",
            "qtde",
            scenario_locked,
            force_readonly=cycle.id != ciclo.id,
            descricao=f"Real + Colaboração Comercial ({_short_cycle_name(cycle.nome)})",
        )
        rows.append(collaboration_row)
        if cycle.id == ciclo.id:
            rows.append(_consensus_value_row(group, collaboration_row, consensus_prices))
    return rows


def _consensus_value_row(
    group: GroupKey,
    quantity_row: CollaborationRow,
    consensus_prices: dict[tuple[str, int, str, str | None], Decimal],
) -> CollaborationRow:
    prices = {
        month: _preco_consenso(
            consensus_prices,
            codigo_sku=group.codigo_sku,
            month=month,
            canal=group.canal,
        )
        for month in range(1, 13)
    }
    values = {
        month: (
            quantity_row.values[str(month)].raw_value * prices[month]
            if quantity_row.values[str(month)].raw_value is not None and prices[month] is not None
            else None
        )
        for month in range(1, 13)
    }
    row = _make_row(
        group,
        "sellout",
        "rs",
        quantity_row.ano,
        f"Valor - {quantity_row.descricao}",
        source="preco_consenso_demanda",
        editable=False,
        values=values,
    )
    row.derived_from_row_id = quantity_row.row_id
    for month, price in prices.items():
        row.values[str(month)].unit_price = price
    return row


def _reference_row(
    db: Session,
    fact_model,
    group: GroupKey,
    tipo_indicador: str,
    tipo_medida: str,
    year: int,
    descricao: str,
) -> CollaborationRow:
    values = _monthly_fact_values(db, fact_model, group, year, tipo_medida)
    return _make_row(
        group,
        tipo_indicador,
        tipo_medida,
        year,
        descricao,
        source="fato_normalizado",
        editable=False,
        values=values,
    )


def _budget_row(
    db: Session,
    group: GroupKey,
    tipo_indicador: str,
    tipo_medida: str,
    year: int,
    descricao: str | None = None,
) -> CollaborationRow:
    values = _monthly_budget_values(db, group, tipo_indicador, tipo_medida, year)
    return _make_row(
        group,
        tipo_indicador,
        tipo_medida,
        year,
        descricao or f"{_metric_label(tipo_indicador)} Orçamento {year}",
        source="parametro_orcamento",
        editable=False,
        values=values,
    )


def _adjustment_reference_row(
    db: Session,
    cenario_id: UUID,
    group: GroupKey,
    tipo_indicador: str,
    tipo_medida: str,
    year: int,
    descricao: str,
    field_name: str,
) -> CollaborationRow:
    values = _monthly_adjustment_values(
        db,
        cenario_id,
        group,
        tipo_indicador,
        tipo_medida,
        year,
        field_name,
    )
    return _make_row(
        group,
        tipo_indicador,
        tipo_medida,
        year,
        descricao,
        source="cenario_ajuste_divisional",
        editable=False,
        values=values,
    )


def _empty_reference_row(
    group: GroupKey,
    tipo_indicador: str,
    tipo_medida: str,
    year: int,
    descricao: str,
) -> CollaborationRow:
    return _make_row(
        group,
        tipo_indicador,
        tipo_medida,
        year,
        descricao,
        source="fonte_pendente",
        editable=False,
        values={month: None for month in range(1, 13)},
    )


def _sellout_per_positivation_row(
    db: Session,
    group: GroupKey,
    year: int,
    descricao: str,
) -> CollaborationRow:
    sellout = _monthly_fact_values(db, FatoSellout, group, year, "qtde")
    positivacao = _monthly_fact_values(db, FatoPositivacao, group, year, "qtde")
    values: dict[int, Decimal | None] = {}
    for month in range(1, 13):
        denominator = Decimal(str(positivacao.get(month) or 0))
        if denominator:
            values[month] = Decimal(str(sellout.get(month) or 0)) / denominator
        else:
            values[month] = None
    return _make_row(
        group,
        "giro",
        "indice",
        year,
        descricao,
        source="calculado_existente",
        editable=False,
        values=values,
    )


def _collaboration_row(
    db: Session,
    cenario_id: UUID,
    ciclo: ColaboracaoCiclo,
    group: GroupKey,
    tipo_indicador: str,
    tipo_medida: str,
    scenario_locked: bool,
    *,
    force_readonly: bool = False,
    descricao: str | None = None,
) -> CollaborationRow:
    values = _collaboration_default_values(db, cenario_id, ciclo, group, tipo_indicador, tipo_medida)
    observacao = "Contribuição Comercial"
    considerar = True
    history = {
        item.mes: item
        for item in db.scalars(
            select(ColaboracaoAjusteDivisional).where(
                ColaboracaoAjusteDivisional.cenario_id == cenario_id,
                ColaboracaoAjusteDivisional.ciclo_id == ciclo.id,
                ColaboracaoAjusteDivisional.tipo_indicador == tipo_indicador,
                ColaboracaoAjusteDivisional.tipo_medida == tipo_medida,
                ColaboracaoAjusteDivisional.canal == group.canal,
                ColaboracaoAjusteDivisional.divisional == group.divisional,
                ColaboracaoAjusteDivisional.codigo_sku == group.codigo_sku,
                ColaboracaoAjusteDivisional.ano == ciclo.ano,
            )
        )
    }
    for month, record in history.items():
        applied = calcular_valor_aplicado(
            record.observacao,
            bool(record.considerar_novo_valor),
            record.valor_contribuicao_comercial,
            record.valor_orcamento,
            record.valor_base,
        )
        values[int(month)] = applied
        observacao = record.observacao or observacao
        considerar = bool(record.considerar_novo_valor)

    row = _make_row(
        group,
        tipo_indicador,
        tipo_medida,
        ciclo.ano,
        f"Real + Colaboração Comercial - {ciclo.nome}",
        source="colaboracao_divisional",
        editable=not force_readonly
        and not scenario_locked
        and ciclo.status == "aberto"
        and not ciclo.bloqueado,
        values=values,
        editable_months={
            month
            for month in range(1, 13)
            if not force_readonly and month_is_editable(ciclo, month, scenario_locked)
        },
    )
    row.observacao = observacao
    row.considerar_novo_valor = considerar
    return row


def _collaboration_default_values(
    db: Session,
    cenario_id: UUID,
    ciclo: ColaboracaoCiclo,
    group: GroupKey,
    tipo_indicador: str,
    tipo_medida: str,
) -> dict[int, Decimal | None]:
    budget = _monthly_budget_values(db, group, tipo_indicador, tipo_medida, ciclo.ano)
    previous = _monthly_previous_collaboration_values(
        db,
        cenario_id,
        ciclo,
        group,
        tipo_indicador,
        tipo_medida,
    )
    if not any(value is not None for value in previous.values()):
        return budget
    return {
        month: previous.get(month) if previous.get(month) is not None else budget.get(month)
        for month in range(1, 13)
    }


def _monthly_previous_collaboration_values(
    db: Session,
    cenario_id: UUID,
    ciclo: ColaboracaoCiclo,
    group: GroupKey,
    tipo_indicador: str,
    tipo_medida: str,
) -> dict[int, Decimal | None]:
    values: dict[int, Decimal | None] = {month: None for month in range(1, 13)}
    stmt = (
        select(ColaboracaoAjusteDivisional, ColaboracaoCiclo)
        .join(ColaboracaoCiclo, ColaboracaoAjusteDivisional.ciclo_id == ColaboracaoCiclo.id)
        .where(
            ColaboracaoAjusteDivisional.cenario_id == cenario_id,
            ColaboracaoAjusteDivisional.tipo_indicador == tipo_indicador,
            ColaboracaoAjusteDivisional.tipo_medida == tipo_medida,
            ColaboracaoAjusteDivisional.canal == group.canal,
            ColaboracaoAjusteDivisional.divisional == group.divisional,
            ColaboracaoAjusteDivisional.codigo_sku == group.codigo_sku,
            ColaboracaoAjusteDivisional.ano == ciclo.ano,
            ColaboracaoCiclo.ano == ciclo.ano,
            ColaboracaoCiclo.mes_inicio_editavel < ciclo.mes_inicio_editavel,
        )
        .order_by(
            ColaboracaoAjusteDivisional.mes,
            ColaboracaoCiclo.mes_inicio_editavel.desc(),
            ColaboracaoCiclo.criado_em.desc(),
        )
    )
    for ajuste, _previous_cycle in db.execute(stmt):
        month = int(ajuste.mes)
        if values[month] is not None:
            continue
        applied = calcular_valor_aplicado(
            ajuste.observacao,
            bool(ajuste.considerar_novo_valor),
            ajuste.valor_contribuicao_comercial,
            ajuste.valor_orcamento,
            ajuste.valor_base,
        )
        values[month] = applied
    return values


def _make_row(
    group: GroupKey,
    tipo_indicador: str,
    tipo_medida: str,
    year: int,
    descricao: str,
    *,
    source: str,
    editable: bool,
    values: dict[int, Decimal | None],
    editable_months: set[int] | None = None,
) -> CollaborationRow:
    editable_months = editable_months or set()
    total = sum(Decimal(str(value or 0)) for value in values.values())
    non_empty = [value for value in values.values() if value is not None]
    media = total / Decimal(len(non_empty)) if non_empty else Decimal("0")
    row_values = {
        str(month): CollaborationCellValue(
            raw_value=_to_decimal_or_none(values.get(month)),
            formatted_value=_format_value(values.get(month), tipo_medida),
            editable=editable and month in editable_months,
        )
        for month in range(1, 13)
    }
    return CollaborationRow(
        row_id=(
            f"{source}|{group.canal}|{group.divisional}|{group.codigo_sku}|"
            f"{tipo_indicador}|{tipo_medida}|{year}|{_row_id_part(descricao)}"
        ),
        tipo=_metric_label(tipo_indicador),
        medida=_measure_label(tipo_medida),
        ano=year,
        descricao=descricao,
        canal=group.canal,
        divisional=group.divisional,
        material=group.material,
        codigo_sku=group.codigo_sku,
        editable=editable,
        source=source,
        values=row_values,
        ano_total=total,
        media=media,
    )


def _row_id_part(value: str | None) -> str:
    return (value or "").strip().replace("|", "/")


def _load_group_keys(
    db: Session,
    *,
    year: int,
    canal: str | None,
    divisional: str | None,
    regional: str | None,
    marca: str | None,
    submarca: str | None,
    categoria: str | None,
    codigo_sku: str | None,
    search: str | None,
    released_skus: set[str] | None,
) -> list[GroupKey]:
    stmt = _group_keys_statement(
        year=year,
        canal=canal,
        divisional=divisional,
        regional=regional,
        marca=marca,
        submarca=submarca,
        categoria=categoria,
        codigo_sku=codigo_sku,
        search=search,
        released_skus=released_skus,
    )
    return [
        GroupKey(canal_nome, divisional_nome, codigo, material, marca_nome)
        for canal_nome, divisional_nome, codigo, material, marca_nome in db.execute(stmt)
        if _is_valid_group_code(codigo)
    ]


def _load_group_keys_page(
    db: Session,
    *,
    year: int,
    canal: str | None,
    divisional: str | None,
    regional: str | None,
    marca: str | None,
    submarca: str | None,
    categoria: str | None,
    codigo_sku: str | None,
    search: str | None,
    released_skus: set[str] | None,
    page: int,
    page_size: int,
) -> tuple[int, list[GroupKey]]:
    stmt = _group_keys_statement(
        year=year,
        canal=canal,
        divisional=divisional,
        regional=regional,
        marca=marca,
        submarca=submarca,
        categoria=categoria,
        codigo_sku=codigo_sku,
        search=search,
        released_skus=released_skus,
    )
    count_stmt = select(func.count()).select_from(stmt.order_by(None).subquery())
    total = int(db.scalar(count_stmt) or 0)
    offset = (page - 1) * page_size
    rows = db.execute(stmt.offset(offset).limit(page_size))
    groups = [
        GroupKey(canal_nome, divisional_nome, codigo, material, marca_nome)
        for canal_nome, divisional_nome, codigo, material, marca_nome in rows
        if _is_valid_group_code(codigo)
    ]
    return total, groups


def _group_keys_statement(
    *,
    year: int,
    canal: str | None,
    divisional: str | None,
    regional: str | None,
    marca: str | None,
    submarca: str | None,
    categoria: str | None,
    codigo_sku: str | None,
    search: str | None,
    released_skus: set[str] | None,
):
    group_ids = (
        select(
            FatoSellout.canal_id.label("canal_id"),
            FatoSellout.divisional_id.label("divisional_id"),
            FatoSellout.produto_id.label("produto_id"),
        )
        .where(FatoSellout.ano.between(year - 3, year))
        .distinct()
        .subquery()
    )
    stmt = (
        select(
            func.coalesce(DimCanal.nome, "Todos"),
            func.coalesce(DimDivisional.nome, "Sem divisional"),
            DimProduto.codigo_sku,
            DimProduto.material,
            DimMarca.nome,
        )
        .select_from(group_ids)
        .join(DimProduto, group_ids.c.produto_id == DimProduto.id)
        .outerjoin(DimCanal, group_ids.c.canal_id == DimCanal.id)
        .outerjoin(DimDivisional, group_ids.c.divisional_id == DimDivisional.id)
        .outerjoin(DimRegional, DimDivisional.regional_id == DimRegional.id)
        .outerjoin(DimMarca, DimProduto.marca_id == DimMarca.id)
        .outerjoin(DimCategoria, DimProduto.categoria_id == DimCategoria.id)
        .where(DimProduto.codigo_sku != "", DimProduto.codigo_sku != "-")
        .order_by(
            DimProduto.material,
            DimProduto.codigo_sku,
            DimCanal.nome,
            DimDivisional.nome,
        )
    )
    stmt = _apply_common_filters(stmt, canal, divisional, regional, marca, submarca, categoria, codigo_sku, search)
    if released_skus is not None:
        stmt = stmt.where(DimProduto.codigo_sku.in_(released_skus))
    return stmt


def _is_valid_group_code(codigo_sku: str | None) -> bool:
    return bool(codigo_sku and codigo_sku.strip() not in {"", "-"})


def _apply_common_filters(
    stmt,
    canal: str | None,
    divisional: str | None,
    regional: str | None,
    marca: str | None,
    submarca: str | None,
    categoria: str | None,
    codigo_sku: str | None,
    search: str | None,
):
    if canal:
        stmt = stmt.where(DimCanal.nome == canal)
    if divisional:
        stmt = stmt.where(DimDivisional.nome == divisional)
    if regional:
        stmt = stmt.where(DimRegional.nome == regional)
    if marca:
        stmt = stmt.where(DimMarca.nome == marca)
    if submarca:
        stmt = stmt.where(DimProduto.submarca == submarca)
    if categoria:
        stmt = stmt.where(DimCategoria.nome == categoria)
    if codigo_sku:
        stmt = stmt.where(DimProduto.codigo_sku == codigo_sku)
    if search:
        term = f"%{search}%"
        stmt = stmt.where(or_(DimProduto.codigo_sku.like(term), DimProduto.material.like(term)))
    return stmt


def _monthly_fact_values(
    db: Session,
    fact_model,
    group: GroupKey,
    year: int,
    tipo_medida: str,
) -> dict[int, Decimal | None]:
    value_column = _fact_value_column(fact_model, tipo_medida)
    stmt = (
        select(fact_model.mes, func.coalesce(func.sum(value_column), 0))
        .join(DimProduto, fact_model.produto_id == DimProduto.id)
        .outerjoin(DimCanal, fact_model.canal_id == DimCanal.id)
        .outerjoin(DimDivisional, fact_model.divisional_id == DimDivisional.id)
        .outerjoin(DimUf, fact_model.uf_id == DimUf.id)
        .where(
            fact_model.ano == year,
            DimProduto.codigo_sku == group.codigo_sku,
            DimCanal.nome == group.canal,
            DimDivisional.nome == group.divisional,
        )
        .group_by(fact_model.mes)
    )
    values = {month: None for month in range(1, 13)}
    for month, value in db.execute(stmt):
        values[int(month)] = Decimal(str(value or 0))
    return values


def _monthly_budget_values(
    db: Session,
    group: GroupKey,
    tipo_indicador: str,
    tipo_medida: str,
    year: int,
) -> dict[int, Decimal | None]:
    value_column = _budget_value_column(tipo_indicador, tipo_medida)
    stmt = (
        select(ParametroOrcamento.mes, func.coalesce(func.sum(value_column), 0))
        .join(DimProduto, ParametroOrcamento.produto_id == DimProduto.id)
        .outerjoin(DimCanal, ParametroOrcamento.canal_id == DimCanal.id)
        .outerjoin(DimDivisional, ParametroOrcamento.divisional_id == DimDivisional.id)
        .where(
            ParametroOrcamento.ano == year,
            DimProduto.codigo_sku == group.codigo_sku,
            DimCanal.nome == group.canal,
            DimDivisional.nome == group.divisional,
        )
        .group_by(ParametroOrcamento.mes)
    )
    values = {month: None for month in range(1, 13)}
    for month, value in db.execute(stmt):
        values[int(month)] = Decimal(str(value or 0))
    return values


def _monthly_adjustment_values(
    db: Session,
    cenario_id: UUID,
    group: GroupKey,
    tipo_indicador: str,
    tipo_medida: str,
    year: int,
    field_name: str,
) -> dict[int, Decimal | None]:
    value_column = getattr(CenarioAjusteDivisional, field_name)
    stmt = (
        select(CenarioAjusteDivisional.mes, func.coalesce(func.sum(value_column), 0))
        .where(
            CenarioAjusteDivisional.cenario_id == cenario_id,
            CenarioAjusteDivisional.tipo_indicador == tipo_indicador,
            CenarioAjusteDivisional.tipo_medida == tipo_medida,
            CenarioAjusteDivisional.canal == group.canal,
            CenarioAjusteDivisional.divisional == group.divisional,
            CenarioAjusteDivisional.codigo_sku == group.codigo_sku,
            CenarioAjusteDivisional.ano == year,
            value_column.is_not(None),
        )
        .group_by(CenarioAjusteDivisional.mes)
    )
    values = {month: None for month in range(1, 13)}
    for month, value in db.execute(stmt):
        values[int(month)] = Decimal(str(value or 0))
    return values


def _collaboration_cycles_for_year(db: Session, current_cycle: ColaboracaoCiclo) -> list[ColaboracaoCiclo]:
    cycles = list(
        db.scalars(
            select(ColaboracaoCiclo)
            .where(ColaboracaoCiclo.ano == current_cycle.ano)
            .order_by(ColaboracaoCiclo.mes_inicio_editavel, ColaboracaoCiclo.criado_em)
        )
    )
    if not any(cycle.id == current_cycle.id for cycle in cycles):
        cycles.append(current_cycle)
        cycles.sort(key=lambda item: (item.mes_inicio_editavel, item.criado_em or datetime.min))
    return cycles


def _short_cycle_name(name: str) -> str:
    return name.replace("Ciclo ", "").strip() or name


def _upsert_history_cell(
    db: Session,
    cenario_id: UUID,
    ciclo: ColaboracaoCiclo,
    change: CollaborationCellChange,
    tipo_indicador: str,
    tipo_medida: str,
    *,
    usuario: str | None,
) -> ColaboracaoAjusteDivisional:
    existing = _find_history(
        db,
        cenario_id,
        ciclo.id,
        tipo_indicador,
        tipo_medida,
        change.canal,
        change.divisional,
        change.codigo_sku,
        change.ano,
        change.mes,
    )
    if existing is None:
        existing = _history_from_current_or_empty(
            db,
            cenario_id,
            ciclo,
            tipo_indicador,
            tipo_medida,
            change.canal,
            change.divisional,
            change.codigo_sku,
            change.material,
            change.ano,
            change.mes,
        )
        db.add(existing)
    old_value = existing.valor_contribuicao_comercial
    existing.valor_contribuicao_comercial = change.valor_contribuicao_comercial
    existing.considerar_novo_valor = True
    existing.observacao = existing.observacao or "Contribuição Comercial"
    existing.valor_final_aplicado = calcular_valor_aplicado(
        existing.observacao,
        existing.considerar_novo_valor,
        existing.valor_contribuicao_comercial,
        existing.valor_orcamento,
        existing.valor_base,
    )
    existing.origem = "colaboracao_divisional"
    existing.usuario_alteracao = usuario
    existing.data_alteracao = utcnow()
    if old_value != existing.valor_contribuicao_comercial:
        cenarios.registrar_log(
            db,
            cenario_id,
            "colaboracao_ajuste_divisional",
            existing.id,
            "valor_contribuicao_comercial",
            old_value,
            existing.valor_contribuicao_comercial,
            usuario,
        )
    return existing


def _history_from_current_or_empty(
    db: Session,
    cenario_id: UUID,
    ciclo: ColaboracaoCiclo,
    tipo_indicador: str,
    tipo_medida: str,
    canal: str,
    divisional: str,
    codigo_sku: str,
    material: str | None,
    ano: int,
    mes: int,
) -> ColaboracaoAjusteDivisional:
    group = GroupKey(
        canal=canal,
        divisional=divisional,
        codigo_sku=codigo_sku,
        material=material,
        marca=None,
    )
    default_values = _collaboration_default_values(
        db,
        cenario_id,
        ciclo,
        group,
        tipo_indicador,
        tipo_medida,
    )
    budget_values = _monthly_budget_values(db, group, tipo_indicador, tipo_medida, ano)
    default_value = default_values.get(mes)
    budget_value = budget_values.get(mes)
    return ColaboracaoAjusteDivisional(
        cenario_id=cenario_id,
        ciclo_id=ciclo.id,
        tipo_indicador=tipo_indicador,
        tipo_medida=tipo_medida,
        canal=canal,
        divisional=divisional,
        material=material,
        codigo_sku=codigo_sku,
        ano=ano,
        mes=mes,
        valor_contribuicao_comercial=default_value,
        valor_orcamento=budget_value,
        valor_base=default_value,
        valor_final_aplicado=default_value,
        observacao="Contribuição Comercial",
        considerar_novo_valor=True,
        origem="colaboracao_divisional",
    )


def _find_history(
    db: Session,
    cenario_id: UUID,
    ciclo_id: UUID,
    tipo_indicador: str,
    tipo_medida: str,
    canal: str,
    divisional: str,
    codigo_sku: str,
    ano: int,
    mes: int,
) -> ColaboracaoAjusteDivisional | None:
    return db.scalar(
        select(ColaboracaoAjusteDivisional).where(
            ColaboracaoAjusteDivisional.cenario_id == cenario_id,
            ColaboracaoAjusteDivisional.ciclo_id == ciclo_id,
            ColaboracaoAjusteDivisional.tipo_indicador == tipo_indicador,
            ColaboracaoAjusteDivisional.tipo_medida == tipo_medida,
            ColaboracaoAjusteDivisional.canal == canal,
            ColaboracaoAjusteDivisional.divisional == divisional,
            ColaboracaoAjusteDivisional.codigo_sku == codigo_sku,
            ColaboracaoAjusteDivisional.ano == ano,
            ColaboracaoAjusteDivisional.mes == mes,
        )
    )


def _find_current_adjustment(
    db: Session,
    cenario_id: UUID,
    tipo_indicador: str,
    tipo_medida: str,
    canal: str,
    divisional: str,
    codigo_sku: str,
    ano: int,
    mes: int,
) -> CenarioAjusteDivisional | None:
    return db.scalar(
        select(CenarioAjusteDivisional).where(
            CenarioAjusteDivisional.cenario_id == cenario_id,
            CenarioAjusteDivisional.tipo_indicador == tipo_indicador,
            CenarioAjusteDivisional.tipo_medida == tipo_medida,
            CenarioAjusteDivisional.canal == canal,
            CenarioAjusteDivisional.divisional == divisional,
            CenarioAjusteDivisional.codigo_sku == codigo_sku,
            CenarioAjusteDivisional.ano == ano,
            CenarioAjusteDivisional.mes == mes,
        )
    )


def _history_to_ajuste_item(history: ColaboracaoAjusteDivisional) -> AjusteDivisionalItem:
    return AjusteDivisionalItem(
        tipo_indicador=history.tipo_indicador,
        tipo_medida=history.tipo_medida,
        canal=history.canal,
        divisional=history.divisional,
        material=history.material,
        codigo_sku=history.codigo_sku,
        descricao=history.descricao,
        ano=history.ano,
        mes=history.mes,
        valor_contribuicao_comercial=history.valor_contribuicao_comercial,
        valor_orcamento=history.valor_orcamento,
        observacao=history.observacao,
        considerar_novo_valor=history.considerar_novo_valor,
        valor_base=history.valor_base,
        usuario_alteracao=history.usuario_alteracao,
    )


def _parse_metric(medida: str | None, unidade: str | None) -> tuple[str, str]:
    metric = (medida or "sellout").casefold()
    if "sellin" in metric or "sell-in" in metric:
        tipo_indicador = "sellin"
    elif "posit" in metric:
        tipo_indicador = "positivacao"
    elif "estoque" in metric:
        tipo_indicador = "estoque"
    elif "giro" in metric:
        tipo_indicador = "giro"
    else:
        tipo_indicador = "sellout"

    measure = (unidade or "").casefold()
    if "r$" in measure or "rs" in measure or "valor" in measure:
        tipo_medida = "rs"
    elif "dia" in measure:
        tipo_medida = "dias"
    elif "indice" in measure or "índice" in measure:
        tipo_medida = "indice"
    else:
        tipo_medida = "qtde"
    return tipo_indicador, tipo_medida


def _is_all_indicators_filter(medida: str | None) -> bool:
    normalized = (medida or "").strip().casefold()
    return normalized in {"", "todos", "todos os indicadores", "all"}


def _metric_label(tipo_indicador: str) -> str:
    return {
        "sellin": "SellIn",
        "sellout": "SellOut",
        "positivacao": "Positivação",
        "estoque": "Estoque",
        "giro": "Giro",
        "dias_estoque": "Dias de Estoque",
        "atributo": "Atributo",
    }.get(tipo_indicador, tipo_indicador)


def _measure_label(tipo_medida: str) -> str:
    return {"rs": "R$", "qtde": "Qtde", "dias": "Dias", "indice": "Índice", "texto": ""}.get(
        tipo_medida, tipo_medida
    )


def _fact_value_column(fact_model, tipo_medida: str):
    if tipo_medida == "rs" and hasattr(fact_model, "valor_rs"):
        return fact_model.valor_rs
    return fact_model.quantidade


def _budget_value_column(tipo_indicador: str, tipo_medida: str):
    if tipo_indicador == "sellin" and tipo_medida == "rs":
        return ParametroOrcamento.sellin_valor_rs
    if tipo_indicador == "sellin":
        return ParametroOrcamento.sellin_quantidade
    if tipo_medida == "rs":
        return ParametroOrcamento.sellout_valor_rs
    return ParametroOrcamento.sellout_quantidade


def _to_decimal_or_none(value: Decimal | int | float | str | None) -> Decimal | None:
    if value is None:
        return None
    return Decimal(str(value))


def _format_value(value: Decimal | int | float | str | None, tipo_medida: str) -> str:
    if value is None:
        return ""
    decimal_value = Decimal(str(value))
    if tipo_medida == "rs":
        return f"R$ {decimal_value:,.0f}".replace(",", ".")
    if tipo_medida == "dias":
        return f"{decimal_value:,.1f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return f"{decimal_value:,.0f}".replace(",", ".")


def _normalizar_codigos_sku(codigos_sku: list[str]) -> list[str]:
    seen: set[str] = set()
    normalized: list[str] = []
    for codigo in codigos_sku:
        clean = str(codigo or "").strip()
        key = clean.casefold()
        if not clean or key in seen:
            continue
        seen.add(key)
        normalized.append(clean)
    return normalized


def _produtos_por_sku(db: Session, codigos_sku: list[str]) -> dict[str, DimProduto]:
    normalized = _normalizar_codigos_sku(codigos_sku)
    if not normalized:
        return {}
    return {
        produto.codigo_sku.casefold(): produto
        for produto in db.scalars(select(DimProduto).where(DimProduto.codigo_sku.in_(normalized)))
    }


def _released_sku_codes(db: Session, ciclo: ColaboracaoCiclo) -> set[str] | None:
    if not ciclo.skus_liberados_configurados:
        return None
    return set(
        db.scalars(
            select(ColaboracaoSkuLiberado.codigo_sku).where(
                ColaboracaoSkuLiberado.ciclo_id == ciclo.id,
                ColaboracaoSkuLiberado.ativo.is_(True),
            )
        )
    )


def _fechar_outros_ciclos_abertos(
    db: Session,
    ano: int,
    ciclo_aberto: ColaboracaoCiclo,
) -> None:
    for other in db.scalars(
        select(ColaboracaoCiclo).where(
            ColaboracaoCiclo.ano == ano,
            ColaboracaoCiclo.status == "aberto",
            ColaboracaoCiclo.id != ciclo_aberto.id,
        )
    ):
        other.status = "fechado"
        other.atualizado_em = utcnow()


def _validar_status(status: str) -> None:
    if status not in VALID_CYCLE_STATUS:
        raise ValueError("Status de ciclo colaborativo invalido.")


def _mes_corte_para_inicio(mes_inicio_editavel: int) -> int:
    return max(1, int(mes_inicio_editavel) - 1)


def _validar_ciclo_editavel(ciclo: ColaboracaoCiclo) -> None:
    if ciclo.bloqueado or ciclo.status in {"fechado", "congelado"}:
        raise CicloBloqueadoError("Ciclo colaborativo fechado ou congelado.")
