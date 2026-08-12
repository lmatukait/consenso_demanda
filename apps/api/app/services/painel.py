from collections import defaultdict
from decimal import Decimal
from uuid import UUID

from sqlalchemy import and_, func, select
from sqlalchemy.orm import Session

from app.calculation.panel import montar_matriz_painel
from app.calculation.rules import calcular_valor_aplicado, deve_aplicar_ajuste_rede
from app.models.entities import (
    CenarioAjusteDivisional,
    CenarioAjusteRede,
    CenarioResultadoMensal,
    ColaboracaoCiclo,
    DimCanal,
    DimCategoria,
    DimDivisional,
    DimMarca,
    DimProduto,
    DimRede,
    DimRegional,
    DimUf,
    FatoEstoque,
    FatoPositivacao,
    FatoSellin,
    FatoSellout,
    ImportacaoArquivo,
    ParametroBaseIm,
    ParametroOrcamento,
    ParametroPhase,
    ParametroPreco,
)
from app.services.cenarios import obter_cenario
from app.services.painel_cache import get_panel_cache, set_panel_cache

PLANNING_RESIDUAL_BLOCK = "ResidualPlanejamento"
def montar_painel_matriz(
    db: Session,
    cenario_id: UUID,
    *,
    canal: str | None = None,
    regional: str | None = None,
    divisional: str | None = None,
    uf: str | None = None,
    rede: str | None = None,
    marca: str | None = None,
    material: str | None = None,
    categoria: str | None = None,
    sku: str | None = None,
    medida: str | None = None,
    unidade: str | None = None,
    ano: int | None = None,
    mes_corte: int | None = None,
) -> dict[str, object]:
    cenario = obter_cenario(db, cenario_id)
    scenario_year = ano or 2026
    if mes_corte is None:
        ciclo_aberto = db.scalar(
            select(ColaboracaoCiclo)
            .where(ColaboracaoCiclo.ano == scenario_year, ColaboracaoCiclo.status == "aberto")
            .order_by(ColaboracaoCiclo.criado_em.desc())
        )
        mes_corte = ciclo_aberto.mes_corte if ciclo_aberto else 4
    indicador, tipo_medida = _normalizar_medida(medida, unidade)
    filtros = {
        "canal": canal,
        "regional": regional,
        "divisional": divisional,
        "uf": uf,
        "rede": rede,
        "marca": marca,
        "material": material,
        "categoria": categoria,
        "sku": sku,
        "medida": indicador,
        "unidade": tipo_medida,
        "ano": scenario_year,
    }
    cache_key = (
        "painel_matriz",
        str(cenario_id),
        indicador,
        tipo_medida,
        scenario_year,
        mes_corte,
        db.scalar(
            select(func.max(ImportacaoArquivo.finalizado_em)).where(
                ImportacaoArquivo.status == "concluida"
            )
        ),
        tuple(sorted((key, value) for key, value in filtros.items() if value is not None)),
    )
    cached = get_panel_cache(cache_key)
    if cached is not None:
        return cached

    monthly_values = _carregar_resultados_mensais(
        db,
        cenario_id,
        indicador=indicador,
        tipo_medida=tipo_medida,
        canal=canal,
        regional=regional,
        divisional=divisional,
        uf=uf,
        rede=rede,
        marca=marca,
        material=material,
        categoria=categoria,
        sku=sku,
    )
    fact_values = _carregar_fatos_mensais(
        db,
        indicador=indicador,
        tipo_medida=tipo_medida,
        canal=canal,
        regional=regional,
        divisional=divisional,
        uf=uf,
        rede=rede,
        marca=marca,
        material=material,
        categoria=categoria,
        sku=sku,
    )
    monthly_values = _preferir_resultados_senao_fatos(monthly_values, fact_values)
    consensus_prices = None
    if tipo_medida == "rs" and indicador in {"sellin", "sellout"}:
        consensus_prices = _carregar_precos_consenso(
            db, scenario_year=scenario_year, indicador=indicador
        )
        final_values = _carregar_ajuste_em_reais(
            db,
            cenario_id,
            scenario_year=scenario_year,
            indicador=indicador,
            value_field=None,
            prices=consensus_prices,
            canal=canal,
            divisional=divisional,
            material=material,
            sku=sku,
        )
        base_values = _carregar_ajuste_em_reais(
            db,
            cenario_id,
            scenario_year=scenario_year,
            indicador=indicador,
            value_field="valor_base",
            prices=consensus_prices,
            canal=canal,
            divisional=divisional,
            material=material,
            sku=sku,
        )
        adjustment_budget_values = {}
    else:
        final_values = _carregar_ajuste_aplicado_mensal(
            db,
            cenario_id,
            scenario_year=scenario_year,
            indicador=indicador,
            tipo_medida=tipo_medida,
            canal=canal,
            divisional=divisional,
            material=material,
            sku=sku,
        )
        base_values = _carregar_ajuste_mensal(
            db,
            cenario_id,
            scenario_year=scenario_year,
            indicador=indicador,
            tipo_medida=tipo_medida,
            value_field="valor_base",
            canal=canal,
            divisional=divisional,
            material=material,
            sku=sku,
        )
        adjustment_budget_values = _carregar_ajuste_mensal(
            db,
            cenario_id,
            scenario_year=scenario_year,
            indicador=indicador,
            tipo_medida=tipo_medida,
            value_field="valor_orcamento",
            canal=canal,
            divisional=divisional,
            material=material,
            sku=sku,
        )
    budget_values = _carregar_orcamento_mensal(
        db,
        scenario_year=scenario_year,
        indicador=indicador,
        tipo_medida=tipo_medida,
        canal=canal,
        regional=regional,
        divisional=divisional,
        uf=uf,
        rede=rede,
        marca=marca,
        material=material,
        categoria=categoria,
        sku=sku,
    )
    budget_values = _prefer_month_values(budget_values, adjustment_budget_values)
    rede_overlay_values = _carregar_ajuste_rede_aplicavel(
        db,
        cenario_id,
        scenario_year=scenario_year,
        indicador=indicador,
        tipo_medida=tipo_medida,
        canal=canal,
        divisional=divisional,
        rede=rede,
        material=material,
        sku=sku,
        prices=consensus_prices,
    )
    if tipo_medida == "rs" and consensus_prices is not None:
        collaborative_values = _carregar_ajuste_em_reais(
            db,
            cenario_id,
            scenario_year=scenario_year,
            indicador=indicador,
            value_field=None,
            prices=consensus_prices,
            canal=canal,
            divisional=divisional,
            material=material,
            sku=sku,
        )
    else:
        collaborative_values = _carregar_ajuste_aplicado_mensal(
            db,
            cenario_id,
            scenario_year=scenario_year,
            indicador=indicador,
            tipo_medida=tipo_medida,
            canal=canal,
            divisional=divisional,
            material=material,
            sku=sku,
        )
    collaborative_values = _sum_month_values(collaborative_values, rede_overlay_values)
    scenario_projection_values = _sum_month_values(
        _prefer_month_values(final_values, monthly_values.get(scenario_year), base_values),
        rede_overlay_values,
    )
    # Meses anteriores ao ciclo aberto sao sempre realizados puros, sem
    # colaboracao, ajuste divisional ou residual de planejamento.
    realized_values = dict(fact_values.get(scenario_year, {}))
    scenario_values = _merge_at_cutoff(
        realized_values,
        scenario_projection_values,
        mes_corte,
    )
    im_values = _carregar_base_im_mensal(
        db,
        scenario_year=scenario_year,
        indicador=indicador,
        tipo_medida=tipo_medida,
        canal=canal,
        marca=marca,
        material=material,
        categoria=categoria,
        sku=sku,
    )
    phase_values = _carregar_phase_projection_mensal(
        db,
        budget_year=scenario_year,
        projection_year=scenario_year + 1,
        indicador=indicador,
        tipo_medida=tipo_medida,
        canal=canal,
        regional=regional,
        divisional=divisional,
        uf=uf,
        rede=rede,
        marca=marca,
        material=material,
        categoria=categoria,
        sku=sku,
    )
    if phase_values:
        monthly_values[scenario_year + 1] = phase_values
    real_im_values = (
        _merge_at_cutoff(realized_values, im_values, mes_corte)
        if im_values
        else scenario_values
    )
    kind = "currency" if tipo_medida == "rs" else "quantity"
    matrix = montar_matriz_painel(
        monthly_values,
        collaborative_values,
        fct_values=scenario_values,
        ma_values=real_im_values or scenario_values,
        budget_values=budget_values,
        cenario_id=cenario_id,
        mes_corte=mes_corte,
        filtros=filtros,
        kind=kind,
        scenario_year=scenario_year,
        ultima_atualizacao=cenario.atualizado_em or cenario.criado_em,
    )
    set_panel_cache(cache_key, matrix)
    return matrix


def _carregar_resultados_mensais(
    db: Session,
    cenario_id: UUID,
    *,
    indicador: str,
    tipo_medida: str,
    canal: str | None,
    regional: str | None,
    divisional: str | None,
    uf: str | None,
    rede: str | None,
    marca: str | None,
    material: str | None,
    categoria: str | None,
    sku: str | None,
) -> dict[int, dict[int, Decimal]]:
    stmt = select(
        CenarioResultadoMensal.ano,
        CenarioResultadoMensal.mes,
        func.coalesce(func.sum(CenarioResultadoMensal.valor), 0),
    ).where(
        CenarioResultadoMensal.cenario_id == cenario_id,
        CenarioResultadoMensal.tipo_indicador == indicador,
        CenarioResultadoMensal.tipo_medida == tipo_medida,
        CenarioResultadoMensal.bloco == "RealFCT",
    )

    if canal:
        stmt = stmt.join(DimCanal, CenarioResultadoMensal.canal_id == DimCanal.id).where(DimCanal.nome == canal)
    if regional:
        stmt = stmt.join(DimRegional, CenarioResultadoMensal.regional_id == DimRegional.id).where(DimRegional.nome == regional)
    if divisional:
        stmt = stmt.join(DimDivisional, CenarioResultadoMensal.divisional_id == DimDivisional.id).where(DimDivisional.nome == divisional)
    if uf:
        stmt = stmt.join(DimUf, CenarioResultadoMensal.uf_id == DimUf.id).where(DimUf.sigla == uf)
    if rede:
        stmt = stmt.join(DimRede, CenarioResultadoMensal.rede_id == DimRede.id).where(DimRede.nome == rede)
    if sku or marca or material or categoria:
        stmt = stmt.join(DimProduto, CenarioResultadoMensal.produto_id == DimProduto.id)
        if sku:
            stmt = stmt.where(DimProduto.codigo_sku == sku)
        if material:
            stmt = stmt.where(DimProduto.material == material)
        if marca:
            stmt = stmt.join(DimMarca, DimProduto.marca_id == DimMarca.id).where(DimMarca.nome == marca)
        if categoria:
            stmt = stmt.join(DimCategoria, DimProduto.categoria_id == DimCategoria.id).where(DimCategoria.nome == categoria)

    stmt = stmt.group_by(CenarioResultadoMensal.ano, CenarioResultadoMensal.mes)
    values: dict[int, dict[int, Decimal]] = defaultdict(dict)
    for year, month, total in db.execute(stmt):
        values[int(year)][int(month)] = Decimal(str(total or 0))
    return dict(values)


def _carregar_fatos_mensais(
    db: Session,
    *,
    indicador: str,
    tipo_medida: str,
    canal: str | None,
    regional: str | None,
    divisional: str | None,
    uf: str | None,
    rede: str | None,
    marca: str | None,
    material: str | None,
    categoria: str | None,
    sku: str | None,
) -> dict[int, dict[int, Decimal]]:
    model, value_column = _fato_model_e_coluna(indicador, tipo_medida)
    if model is None or value_column is None:
        return {}

    return _carregar_fatos_mensais_por_modelo(
        db,
        model=model,
        value_column=value_column,
        canal=canal,
        regional=regional,
        divisional=divisional,
        uf=uf,
        rede=rede,
        marca=marca,
        material=material,
        categoria=categoria,
        sku=sku,
    )


def _carregar_fatos_mensais_por_modelo(
    db: Session,
    *,
    model,
    value_column,
    canal: str | None,
    regional: str | None,
    divisional: str | None,
    uf: str | None,
    rede: str | None,
    marca: str | None,
    material: str | None,
    categoria: str | None,
    sku: str | None,
) -> dict[int, dict[int, Decimal]]:
    stmt = select(
        model.ano,
        model.mes,
        func.coalesce(func.sum(value_column), 0),
    ).where(value_column.is_not(None))

    if canal:
        stmt = stmt.join(DimCanal, model.canal_id == DimCanal.id).where(DimCanal.nome == canal)
    if regional and hasattr(model, "regional_id"):
        stmt = stmt.join(DimRegional, model.regional_id == DimRegional.id).where(DimRegional.nome == regional)
    if divisional:
        stmt = stmt.join(DimDivisional, model.divisional_id == DimDivisional.id).where(DimDivisional.nome == divisional)
    if uf and hasattr(model, "uf_id"):
        stmt = stmt.join(DimUf, model.uf_id == DimUf.id).where(DimUf.sigla == uf)
    if rede:
        stmt = stmt.join(DimRede, model.rede_id == DimRede.id).where(DimRede.nome == rede)
    if sku or marca or material or categoria:
        stmt = stmt.join(DimProduto, model.produto_id == DimProduto.id)
        if sku:
            stmt = stmt.where(DimProduto.codigo_sku == sku)
        if material:
            stmt = stmt.where(DimProduto.material == material)
        if marca:
            stmt = stmt.join(DimMarca, DimProduto.marca_id == DimMarca.id).where(DimMarca.nome == marca)
        if categoria:
            stmt = stmt.join(DimCategoria, DimProduto.categoria_id == DimCategoria.id).where(DimCategoria.nome == categoria)

    stmt = stmt.group_by(model.ano, model.mes)
    values: dict[int, dict[int, Decimal]] = defaultdict(dict)
    for year, month, total in db.execute(stmt):
        values[int(year)][int(month)] = Decimal(str(total or 0))
    return dict(values)


def _carregar_ajuste_mensal(
    db: Session,
    cenario_id: UUID,
    *,
    scenario_year: int,
    indicador: str,
    tipo_medida: str,
    value_field: str,
    canal: str | None,
    divisional: str | None,
    material: str | None,
    sku: str | None,
) -> dict[int, Decimal]:
    column = getattr(CenarioAjusteDivisional, value_field)
    stmt = select(
        CenarioAjusteDivisional.mes,
        func.coalesce(func.sum(column), 0),
    ).where(
        CenarioAjusteDivisional.cenario_id == cenario_id,
        CenarioAjusteDivisional.ano == scenario_year,
        CenarioAjusteDivisional.tipo_indicador == indicador,
        CenarioAjusteDivisional.tipo_medida == tipo_medida,
        column.is_not(None),
    )
    if canal:
        stmt = stmt.where(CenarioAjusteDivisional.canal == canal)
    if divisional:
        stmt = stmt.where(CenarioAjusteDivisional.divisional == divisional)
    if material:
        stmt = stmt.where(CenarioAjusteDivisional.material == material)
    if sku:
        stmt = stmt.where(CenarioAjusteDivisional.codigo_sku == sku)

    stmt = stmt.group_by(CenarioAjusteDivisional.mes)
    return {int(month): Decimal(str(total or 0)) for month, total in db.execute(stmt)}


def _carregar_residuo_planejamento_mensal(
    db: Session,
    cenario_id: UUID,
    *,
    scenario_year: int,
    indicador: str,
    tipo_medida: str,
    canal: str | None,
    regional: str | None,
    divisional: str | None,
    uf: str | None,
    rede: str | None,
    marca: str | None,
    material: str | None,
    categoria: str | None,
    sku: str | None,
) -> dict[int, Decimal]:
    stmt = select(
        CenarioResultadoMensal.mes,
        func.coalesce(func.sum(CenarioResultadoMensal.valor), 0),
    ).where(
        CenarioResultadoMensal.cenario_id == cenario_id,
        CenarioResultadoMensal.ano == scenario_year,
        CenarioResultadoMensal.tipo_indicador == indicador,
        CenarioResultadoMensal.tipo_medida == tipo_medida,
        CenarioResultadoMensal.bloco == PLANNING_RESIDUAL_BLOCK,
    )
    if canal:
        stmt = stmt.join(
            DimCanal, CenarioResultadoMensal.canal_id == DimCanal.id
        ).where(DimCanal.nome == canal)
    if regional:
        stmt = stmt.join(
            DimRegional, CenarioResultadoMensal.regional_id == DimRegional.id
        ).where(DimRegional.nome == regional)
    if divisional:
        stmt = stmt.join(
            DimDivisional, CenarioResultadoMensal.divisional_id == DimDivisional.id
        ).where(DimDivisional.nome == divisional)
    if uf:
        stmt = stmt.join(DimUf, CenarioResultadoMensal.uf_id == DimUf.id).where(
            DimUf.sigla == uf
        )
    if rede:
        stmt = stmt.join(
            DimRede, CenarioResultadoMensal.rede_id == DimRede.id
        ).where(DimRede.nome == rede)
    if sku or marca or material or categoria:
        stmt = stmt.join(
            DimProduto, CenarioResultadoMensal.produto_id == DimProduto.id
        )
        if sku:
            stmt = stmt.where(DimProduto.codigo_sku == sku)
        if material:
            stmt = stmt.where(DimProduto.material == material)
        if marca:
            stmt = stmt.join(DimMarca, DimProduto.marca_id == DimMarca.id).where(
                DimMarca.nome == marca
            )
        if categoria:
            stmt = stmt.join(
                DimCategoria, DimProduto.categoria_id == DimCategoria.id
            ).where(DimCategoria.nome == categoria)

    stmt = stmt.group_by(CenarioResultadoMensal.mes)
    return {
        int(month): Decimal(str(total or 0))
        for month, total in db.execute(stmt)
    }


def _carregar_ajuste_aplicado_mensal(
    db: Session,
    cenario_id: UUID,
    *,
    scenario_year: int,
    indicador: str,
    tipo_medida: str,
    canal: str | None,
    divisional: str | None,
    material: str | None,
    sku: str | None,
) -> dict[int, Decimal]:
    stmt = select(CenarioAjusteDivisional).where(
        CenarioAjusteDivisional.cenario_id == cenario_id,
        CenarioAjusteDivisional.ano == scenario_year,
        CenarioAjusteDivisional.tipo_indicador == indicador,
        CenarioAjusteDivisional.tipo_medida == tipo_medida,
    )
    if canal:
        stmt = stmt.where(CenarioAjusteDivisional.canal == canal)
    if divisional:
        stmt = stmt.where(CenarioAjusteDivisional.divisional == divisional)
    if material:
        stmt = stmt.where(CenarioAjusteDivisional.material == material)
    if sku:
        stmt = stmt.where(CenarioAjusteDivisional.codigo_sku == sku)

    ajustes = list(db.scalars(stmt))
    values: dict[int, Decimal] = defaultdict(lambda: Decimal("0"))
    for ajuste in ajustes:
        valor_base = ajuste.valor_base
        aplicado = calcular_valor_aplicado(
            ajuste.observacao,
            bool(ajuste.considerar_novo_valor),
            ajuste.valor_contribuicao_comercial,
            ajuste.valor_orcamento,
            valor_base,
        )
        values[int(ajuste.mes)] += Decimal(str(aplicado or 0))
    return dict(values)


def _carregar_precos_consenso(
    db: Session,
    *,
    scenario_year: int,
    indicador: str,
    codigo_skus: set[str] | None = None,
    canais: set[str] | None = None,
) -> dict[tuple[str, int, str, str | None], Decimal]:
    price_column = (
        ParametroPreco.preco_sellin if indicador == "sellin" else ParametroPreco.preco_sellout
    )
    stmt = (
        select(
            DimProduto.codigo_sku,
            ParametroPreco.mes,
            DimCanal.nome,
            DimRede.nome,
            price_column,
        )
        .join(DimProduto, ParametroPreco.produto_id == DimProduto.id)
        .join(DimCanal, ParametroPreco.canal_id == DimCanal.id)
        .outerjoin(DimRede, ParametroPreco.rede_id == DimRede.id)
        .where(
            ParametroPreco.ano == scenario_year,
            price_column.is_not(None),
        )
    )
    if codigo_skus is not None:
        if not codigo_skus:
            return {}
        stmt = stmt.where(DimProduto.codigo_sku.in_(codigo_skus))
    if canais is not None:
        if not canais:
            return {}
        stmt = stmt.where(DimCanal.nome.in_(canais))
    totals: dict[tuple[str, int, str, str | None], Decimal] = defaultdict(
        lambda: Decimal("0")
    )
    counts: dict[tuple[str, int, str, str | None], int] = defaultdict(int)
    for codigo_sku, month, channel, network, price in db.execute(stmt):
        if not codigo_sku or not channel or price is None:
            continue
        sku_key = codigo_sku.casefold()
        channel_key = channel.casefold()
        network_key = network.casefold() if network else None
        group_key = "redes" if channel_key == "redes" else "independente"
        keys = {
            (sku_key, int(month), channel_key, network_key),
            (sku_key, int(month), channel_key, None),
            (sku_key, int(month), group_key, None),
        }
        for key in keys:
            totals[key] += Decimal(str(price))
            counts[key] += 1
    return {key: total / counts[key] for key, total in totals.items() if counts[key]}


def _preco_consenso(
    prices: dict[tuple[str, int, str, str | None], Decimal],
    *,
    codigo_sku: str,
    month: int,
    canal: str | None,
    rede: str | None = None,
) -> Decimal | None:
    sku_key = codigo_sku.casefold()
    channel_key = (canal or "").casefold()
    network_key = rede.casefold() if rede else None
    group_key = "redes" if channel_key == "redes" else "independente"
    return (
        prices.get((sku_key, int(month), channel_key, network_key))
        or prices.get((sku_key, int(month), channel_key, None))
        or prices.get((sku_key, int(month), group_key, None))
    )


def _carregar_ajuste_em_reais(
    db: Session,
    cenario_id: UUID,
    *,
    scenario_year: int,
    indicador: str,
    value_field: str | None,
    prices: dict[tuple[str, int, str, str | None], Decimal],
    canal: str | None,
    divisional: str | None,
    material: str | None,
    sku: str | None,
) -> dict[int, Decimal]:
    stmt = select(CenarioAjusteDivisional).where(
        CenarioAjusteDivisional.cenario_id == cenario_id,
        CenarioAjusteDivisional.ano == scenario_year,
        CenarioAjusteDivisional.tipo_indicador == indicador,
        CenarioAjusteDivisional.tipo_medida == "qtde",
    )
    if canal:
        stmt = stmt.where(CenarioAjusteDivisional.canal == canal)
    if divisional:
        stmt = stmt.where(CenarioAjusteDivisional.divisional == divisional)
    if material:
        stmt = stmt.where(CenarioAjusteDivisional.material == material)
    if sku:
        stmt = stmt.where(CenarioAjusteDivisional.codigo_sku == sku)

    values: dict[int, Decimal] = defaultdict(lambda: Decimal("0"))
    for ajuste in db.scalars(stmt):
        if value_field is None:
            quantity = calcular_valor_aplicado(
                ajuste.observacao,
                bool(ajuste.considerar_novo_valor),
                ajuste.valor_contribuicao_comercial,
                ajuste.valor_orcamento,
                ajuste.valor_base,
            )
        else:
            quantity = getattr(ajuste, value_field)
        price = _preco_consenso(
            prices,
            codigo_sku=ajuste.codigo_sku,
            month=int(ajuste.mes),
            canal=ajuste.canal,
        )
        if quantity is not None and price is not None:
            values[int(ajuste.mes)] += Decimal(str(quantity)) * price
    return dict(values)


def _carregar_base_im_cache(db: Session) -> dict[tuple[str, str, int, int], Decimal]:
    stmt = (
        select(
            DimProduto.codigo_sku,
            DimCanal.nome,
            ParametroBaseIm.ano,
            ParametroBaseIm.mes,
            ParametroBaseIm.valor,
        )
        .join(DimProduto, ParametroBaseIm.produto_id == DimProduto.id)
        .join(DimCanal, ParametroBaseIm.canal_id == DimCanal.id)
    )
    return {
        (codigo.casefold(), canal.casefold(), int(ano), int(mes)): Decimal(str(valor))
        for codigo, canal, ano, mes, valor in db.execute(stmt)
        if codigo and canal and valor is not None
    }


def _base_im_value(
    cache: dict[tuple[str, str, int, int], Decimal],
    canal: str | None,
    codigo_sku: str | None,
    ano: int,
    mes: int,
) -> Decimal | None:
    if not codigo_sku:
        return None
    canal_base = "REDES" if (canal or "").casefold() == "redes" else "INDEPENDENTE"
    return cache.get((codigo_sku.casefold(), canal_base.casefold(), int(ano), int(mes)))


def _base_im_channel_names(canal: str | None) -> tuple[str, ...]:
    if canal and canal.casefold() == "redes":
        return ("REDES",)
    if canal:
        return ("INDEPENDENTE",)
    return ("INDEPENDENTE", "REDES")


def _carregar_base_im_mensal(
    db: Session,
    *,
    scenario_year: int,
    indicador: str,
    tipo_medida: str,
    canal: str | None,
    marca: str | None,
    material: str | None,
    categoria: str | None,
    sku: str | None,
) -> dict[int, Decimal]:
    if indicador != "sellout" or tipo_medida not in {"qtde", "rs"}:
        return {}
    if tipo_medida == "rs":
        return _carregar_base_im_em_reais(
            db,
            scenario_year=scenario_year,
            canal=canal,
            marca=marca,
            material=material,
            categoria=categoria,
            sku=sku,
        )
    stmt = (
        select(
            ParametroBaseIm.mes,
            func.coalesce(func.sum(ParametroBaseIm.valor), 0),
        )
        .join(DimProduto, ParametroBaseIm.produto_id == DimProduto.id)
        .join(DimCanal, ParametroBaseIm.canal_id == DimCanal.id)
        .where(
            ParametroBaseIm.ano == scenario_year,
            func.upper(DimCanal.nome).in_(_base_im_channel_names(canal)),
        )
    )
    if sku:
        stmt = stmt.where(DimProduto.codigo_sku == sku)
    if material:
        stmt = stmt.where(DimProduto.material == material)
    if marca:
        stmt = stmt.join(DimMarca, DimProduto.marca_id == DimMarca.id).where(
            DimMarca.nome == marca
        )
    if categoria:
        stmt = stmt.join(DimCategoria, DimProduto.categoria_id == DimCategoria.id).where(
            DimCategoria.nome == categoria
        )
    stmt = stmt.group_by(ParametroBaseIm.mes)
    return {
        int(month): Decimal(str(total or 0))
        for month, total in db.execute(stmt)
    }


def _carregar_base_im_em_reais(
    db: Session,
    *,
    scenario_year: int,
    canal: str | None,
    marca: str | None,
    material: str | None,
    categoria: str | None,
    sku: str | None,
) -> dict[int, Decimal]:
    base_stmt = (
        select(
            ParametroBaseIm.produto_id,
            ParametroBaseIm.mes,
            DimCanal.nome,
            func.coalesce(func.sum(ParametroBaseIm.valor), 0),
        )
        .join(DimProduto, ParametroBaseIm.produto_id == DimProduto.id)
        .join(DimCanal, ParametroBaseIm.canal_id == DimCanal.id)
        .where(
            ParametroBaseIm.ano == scenario_year,
            func.upper(DimCanal.nome).in_(_base_im_channel_names(canal)),
        )
    )
    if sku:
        base_stmt = base_stmt.where(DimProduto.codigo_sku == sku)
    if material:
        base_stmt = base_stmt.where(DimProduto.material == material)
    if marca:
        base_stmt = base_stmt.join(DimMarca, DimProduto.marca_id == DimMarca.id).where(
            DimMarca.nome == marca
        )
    if categoria:
        base_stmt = base_stmt.join(
            DimCategoria, DimProduto.categoria_id == DimCategoria.id
        ).where(DimCategoria.nome == categoria)
    base_stmt = base_stmt.group_by(
        ParametroBaseIm.produto_id, ParametroBaseIm.mes, DimCanal.nome
    )

    budget_stmt = (
        select(
            ParametroOrcamento.produto_id,
            ParametroOrcamento.mes,
            DimCanal.nome,
            func.coalesce(func.sum(ParametroOrcamento.sellout_valor_rs), 0),
            func.coalesce(func.sum(ParametroOrcamento.sellout_quantidade), 0),
        )
        .join(DimCanal, ParametroOrcamento.canal_id == DimCanal.id)
        .where(
            ParametroOrcamento.ano == scenario_year,
            ParametroOrcamento.nivel == "detalhado",
        )
    )
    if canal:
        if canal.casefold() == "redes":
            budget_stmt = budget_stmt.where(func.upper(DimCanal.nome) == "REDES")
        else:
            budget_stmt = budget_stmt.where(func.upper(DimCanal.nome) != "REDES")
    budget_stmt = budget_stmt.group_by(
        ParametroOrcamento.produto_id, ParametroOrcamento.mes, DimCanal.nome
    )
    budget_totals: dict[tuple[object, int, str], list[Decimal]] = {}
    for product_id, month, channel, value_rs, quantity in db.execute(budget_stmt):
        channel_group = "REDES" if (channel or "").upper() == "REDES" else "INDEPENDENTE"
        key = (product_id, int(month), channel_group)
        totals = budget_totals.setdefault(key, [Decimal("0"), Decimal("0")])
        totals[0] += Decimal(str(value_rs or 0))
        totals[1] += Decimal(str(quantity or 0))
    prices = {
        key: totals[0] / totals[1]
        for key, totals in budget_totals.items()
        if totals[1] != 0
    }
    values: dict[int, Decimal] = defaultdict(lambda: Decimal("0"))
    for product_id, month, channel, quantity in db.execute(base_stmt):
        channel_group = "REDES" if (channel or "").upper() == "REDES" else "INDEPENDENTE"
        price = prices.get((product_id, int(month), channel_group))
        if price is not None:
            values[int(month)] += Decimal(str(quantity or 0)) * price
    return dict(values)


def _carregar_orcamento_mensal(
    db: Session,
    *,
    scenario_year: int,
    indicador: str,
    tipo_medida: str,
    canal: str | None,
    regional: str | None,
    divisional: str | None,
    uf: str | None,
    rede: str | None,
    marca: str | None,
    material: str | None,
    categoria: str | None,
    sku: str | None,
) -> dict[int, Decimal]:
    column = _orcamento_column(indicador, tipo_medida)
    if column is None:
        return {}
    stmt = (
        select(
            ParametroOrcamento.mes,
            func.coalesce(func.sum(column), 0),
        )
        .where(
            ParametroOrcamento.ano == scenario_year,
            ParametroOrcamento.nivel == "detalhado",
        )
    )
    stmt = _aplicar_filtros_orcamento(
        stmt,
        canal=canal,
        regional=regional,
        divisional=divisional,
        uf=uf,
        rede=rede,
        marca=marca,
        material=material,
        categoria=categoria,
        sku=sku,
    )
    stmt = stmt.group_by(ParametroOrcamento.mes)
    return {
        int(month): Decimal(str(total or 0))
        for month, total in db.execute(stmt)
    }


def _carregar_phase_projection_mensal(
    db: Session,
    *,
    budget_year: int,
    projection_year: int,
    indicador: str,
    tipo_medida: str,
    canal: str | None,
    regional: str | None,
    divisional: str | None,
    uf: str | None,
    rede: str | None,
    marca: str | None,
    material: str | None,
    categoria: str | None,
    sku: str | None,
) -> dict[int, Decimal]:
    column = _orcamento_column(indicador, tipo_medida)
    if column is None:
        return {}
    stmt = (
        select(
            ParametroPhase.mes,
            func.coalesce(func.sum(column * ParametroPhase.percentual), 0),
        )
        .select_from(ParametroOrcamento)
        .join(DimProduto, ParametroOrcamento.produto_id == DimProduto.id)
        .join(DimMarca, DimProduto.marca_id == DimMarca.id)
        .join(
            ParametroPhase,
            and_(
                ParametroPhase.marca_id == DimMarca.id,
                ParametroPhase.ano == projection_year,
            ),
        )
        .where(
            ParametroOrcamento.ano == budget_year,
            ParametroOrcamento.nivel == "detalhado",
        )
    )
    stmt = _aplicar_filtros_orcamento(
        stmt,
        canal=canal,
        regional=regional,
        divisional=divisional,
        uf=uf,
        rede=rede,
        marca=marca,
        material=material,
        categoria=categoria,
        sku=sku,
        product_joined=True,
        brand_joined=True,
    )
    stmt = stmt.group_by(ParametroPhase.mes)
    return {
        int(month): Decimal(str(total or 0))
        for month, total in db.execute(stmt)
    }


def _aplicar_filtros_orcamento(
    stmt,
    *,
    canal: str | None,
    regional: str | None,
    divisional: str | None,
    uf: str | None,
    rede: str | None,
    marca: str | None,
    material: str | None,
    categoria: str | None,
    sku: str | None,
    product_joined: bool = False,
    brand_joined: bool = False,
):
    if canal:
        stmt = stmt.join(
            DimCanal, ParametroOrcamento.canal_id == DimCanal.id
        ).where(DimCanal.nome == canal)
    if divisional or regional:
        stmt = stmt.join(
            DimDivisional, ParametroOrcamento.divisional_id == DimDivisional.id
        )
        if divisional:
            stmt = stmt.where(DimDivisional.nome == divisional)
        if regional:
            stmt = stmt.join(
                DimRegional, DimDivisional.regional_id == DimRegional.id
            ).where(DimRegional.nome == regional)
    if uf:
        stmt = stmt.join(DimUf, ParametroOrcamento.uf_id == DimUf.id).where(
            DimUf.sigla == uf
        )
    if rede:
        stmt = stmt.join(DimRede, ParametroOrcamento.rede_id == DimRede.id).where(
            DimRede.nome == rede
        )
    if sku or marca or material or categoria:
        if not product_joined:
            stmt = stmt.join(
                DimProduto, ParametroOrcamento.produto_id == DimProduto.id
            )
        if sku:
            stmt = stmt.where(DimProduto.codigo_sku == sku)
        if material:
            stmt = stmt.where(DimProduto.material == material)
        if marca:
            if not brand_joined:
                stmt = stmt.join(DimMarca, DimProduto.marca_id == DimMarca.id)
            stmt = stmt.where(DimMarca.nome == marca)
        if categoria:
            stmt = stmt.join(
                DimCategoria, DimProduto.categoria_id == DimCategoria.id
            ).where(DimCategoria.nome == categoria)
    return stmt


def _orcamento_column(indicador: str, tipo_medida: str):
    return {
        ("sellin", "qtde"): ParametroOrcamento.sellin_quantidade,
        ("sellin", "rs"): ParametroOrcamento.sellin_valor_rs,
        ("sellout", "qtde"): ParametroOrcamento.sellout_quantidade,
        ("sellout", "rs"): ParametroOrcamento.sellout_valor_rs,
    }.get((indicador, tipo_medida))


def _carregar_ajuste_rede_aplicavel(
    db: Session,
    cenario_id: UUID,
    *,
    scenario_year: int,
    indicador: str,
    tipo_medida: str,
    canal: str | None,
    divisional: str | None,
    rede: str | None,
    material: str | None,
    sku: str | None,
    prices: dict[tuple[str, int, str, str | None], Decimal] | None = None,
) -> dict[int, Decimal]:
    if canal and canal.casefold() != "redes":
        return {}
    if divisional and divisional.casefold() != "redes":
        return {}

    divs_stmt = select(
        CenarioAjusteDivisional.codigo_sku,
        CenarioAjusteDivisional.mes,
        CenarioAjusteDivisional.canal,
        CenarioAjusteDivisional.observacao,
        CenarioAjusteDivisional.considerar_novo_valor,
    ).where(
        CenarioAjusteDivisional.cenario_id == cenario_id,
        CenarioAjusteDivisional.ano == scenario_year,
        CenarioAjusteDivisional.canal == "Redes",
    )
    if sku:
        divs_stmt = divs_stmt.where(CenarioAjusteDivisional.codigo_sku == sku)
    if material:
        divs_stmt = divs_stmt.where(CenarioAjusteDivisional.material == material)

    applicable_keys = {
        (codigo_sku, int(mes))
        for codigo_sku, mes, div_canal, observacao, considerar in db.execute(divs_stmt)
        if deve_aplicar_ajuste_rede(div_canal, observacao, bool(considerar))
    }
    if not applicable_keys:
        return {}

    stmt_rede = select(CenarioAjusteRede).where(
        CenarioAjusteRede.cenario_id == cenario_id,
        CenarioAjusteRede.ano == scenario_year,
    )
    if rede:
        stmt_rede = stmt_rede.where(CenarioAjusteRede.rede == rede)
    if sku:
        stmt_rede = stmt_rede.where(CenarioAjusteRede.codigo_sku == sku)

    values: dict[int, Decimal] = defaultdict(lambda: Decimal("0"))
    for ajuste in db.scalars(stmt_rede):
        if (ajuste.codigo_sku, int(ajuste.mes)) not in applicable_keys:
            continue
        rede_indicador, rede_medida = _parse_tipo_medida_rede(ajuste.tipo_medida)
        if rede_indicador != indicador:
            continue
        if tipo_medida == "rs" and rede_medida == "qtde" and prices is not None:
            price = _preco_consenso(
                prices,
                codigo_sku=ajuste.codigo_sku,
                month=int(ajuste.mes),
                canal="Redes",
                rede=ajuste.rede,
            )
            if price is not None:
                values[int(ajuste.mes)] += Decimal(str(ajuste.valor or 0)) * price
        elif rede_medida == tipo_medida:
            values[int(ajuste.mes)] += Decimal(str(ajuste.valor or 0))
    return dict(values)


def _preferir_resultados_senao_fatos(
    result_values: dict[int, dict[int, Decimal]],
    fact_values: dict[int, dict[int, Decimal]],
) -> dict[int, dict[int, Decimal]]:
    merged = {year: dict(months) for year, months in fact_values.items()}
    for year, months in result_values.items():
        if any(Decimal(str(value or 0)) != 0 for value in months.values()):
            merged[year] = dict(months)
    return merged


def _prefer_month_values(*sources: dict[int, Decimal] | None) -> dict[int, Decimal]:
    for source in sources:
        if source and any(Decimal(str(value or 0)) != 0 for value in source.values()):
            return dict(source)
    return {}


def _sum_month_values(*sources: dict[int, Decimal] | None) -> dict[int, Decimal]:
    values: dict[int, Decimal] = defaultdict(lambda: Decimal("0"))
    for source in sources:
        if not source:
            continue
        for month, value in source.items():
            values[int(month)] += Decimal(str(value or 0))
    return dict(values)


def _merge_at_cutoff(
    realized: dict[int, Decimal],
    projection: dict[int, Decimal],
    cutoff_month: int,
) -> dict[int, Decimal]:
    return {
        month: (
            Decimal(str(realized.get(month, 0)))
            if month <= cutoff_month
            else Decimal(str(projection.get(month, 0)))
        )
        for month in range(1, 13)
        if month in realized or month in projection
    }


def _sum_year_month_values(
    *sources: dict[int, dict[int, Decimal]] | None,
) -> dict[int, dict[int, Decimal]]:
    values: dict[int, dict[int, Decimal]] = defaultdict(lambda: defaultdict(lambda: Decimal("0")))
    for source in sources:
        if not source:
            continue
        for year, months in source.items():
            for month, value in months.items():
                values[int(year)][int(month)] += Decimal(str(value or 0))
    return {year: dict(months) for year, months in values.items()}


def _fato_model_e_coluna(indicador: str, tipo_medida: str):
    if indicador == "sellin":
        return FatoSellin, FatoSellin.valor_rs if tipo_medida == "rs" else FatoSellin.quantidade
    if indicador == "sellout":
        return FatoSellout, FatoSellout.valor_rs if tipo_medida == "rs" else FatoSellout.quantidade
    if indicador == "estoque":
        return FatoEstoque, FatoEstoque.quantidade
    if indicador == "positivacao":
        return FatoPositivacao, FatoPositivacao.quantidade
    return None, None


def _parse_tipo_medida_rede(tipo_medida: str) -> tuple[str, str]:
    normalized = (tipo_medida or "").casefold()
    indicador = "sellin" if "sellin" in normalized or "sell-in" in normalized else "sellout"
    medida = "rs" if "r$" in normalized or "valor" in normalized or normalized.endswith("_rs") else "qtde"
    return indicador, medida


def _normalizar_medida(medida: str | None, unidade: str | None) -> tuple[str, str]:
    indicador = "sellout"
    tipo_medida = "qtde"
    for raw in (medida, unidade):
        normalized = (raw or "").strip().casefold()
        if not normalized:
            continue
        if "sellin" in normalized or "sell-in" in normalized:
            indicador = "sellin"
        elif "sellout" in normalized or "sell-out" in normalized:
            indicador = "sellout"
        elif "estoque" in normalized:
            indicador = "estoque"
        elif "positiv" in normalized:
            indicador = "positivacao"
        elif "giro" in normalized:
            indicador = "giro"
        elif "dias" in normalized:
            indicador = "dias_estoque"

        if "r$" in normalized or "rs" == normalized or "valor" in normalized:
            tipo_medida = "rs"
        elif "unid" in normalized or "qtde" in normalized or "quant" in normalized:
            tipo_medida = "qtde"
    if indicador == "giro":
        tipo_medida = "indice"
    if indicador == "dias_estoque":
        tipo_medida = "dias"
    return indicador, tipo_medida
