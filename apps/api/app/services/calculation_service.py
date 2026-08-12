from collections import defaultdict
from datetime import date
from decimal import Decimal
from time import perf_counter
from uuid import UUID
import logging

from sqlalchemy import delete, func, select, true
from sqlalchemy.orm import Session

from app.calculation.rules import calcular_valor_aplicado, deve_aplicar_ajuste_rede
from app.models.entities import (
    Cenario,
    CenarioAjusteDivisional,
    CenarioAjusteRede,
    CenarioResultadoAgregado,
    CenarioResultadoMensal,
    DimCanal,
    DimProduto,
    FatoEstoque,
    FatoPositivacao,
    FatoSellin,
    FatoSellout,
    ParametroBaseIm,
)
from app.services.cenarios import CenarioNotFoundError, obter_cenario, utcnow
from app.services.painel_cache import invalidate_panel_cache

MetricKey = tuple[int, int, str, str]
logger = logging.getLogger(__name__)
def calcular_cenario(db: Session, cenario_id: UUID) -> dict[str, object]:
    started_at = perf_counter()
    cenario = obter_cenario(db, cenario_id)
    valores: dict[MetricKey, Decimal] = defaultdict(lambda: Decimal("0"))

    _adicionar_fato(valores, db, FatoSellin, "sellin", "rs", FatoSellin.valor_rs)
    _adicionar_fato(valores, db, FatoSellin, "sellin", "qtde", FatoSellin.quantidade)
    _adicionar_fato(valores, db, FatoSellout, "sellout", "rs", FatoSellout.valor_rs)
    _adicionar_fato(valores, db, FatoSellout, "sellout", "qtde", FatoSellout.quantidade)
    _adicionar_fato(valores, db, FatoEstoque, "estoque", "qtde", FatoEstoque.quantidade)
    _adicionar_fato(valores, db, FatoPositivacao, "positivacao", "qtde", FatoPositivacao.quantidade)

    ajustes_aplicados = _aplicar_ajustes_divisionais(valores, db, cenario_id)
    ajustes_rede_aplicados = _aplicar_ajustes_redes(valores, db, cenario_id)
    _adicionar_derivados(valores)

    db.execute(delete(CenarioResultadoAgregado).where(CenarioResultadoAgregado.cenario_id == cenario_id))
    db.execute(
        delete(CenarioResultadoMensal).where(
            CenarioResultadoMensal.cenario_id == cenario_id,
            CenarioResultadoMensal.bloco == "RealFCT",
        )
    )

    now = utcnow()
    for (ano, mes, indicador, medida), valor in sorted(valores.items()):
        db.add(
            CenarioResultadoMensal(
                cenario_id=cenario_id,
                ano=ano,
                mes=mes,
                tipo_indicador=indicador,
                tipo_medida=medida,
                bloco="RealFCT",
                valor=valor,
                valor_base=valor,
                calculado_em=now,
            )
        )
        db.add(
            CenarioResultadoAgregado(
                cenario_id=cenario_id,
                nivel_agregacao="global",
                chave_agregacao="todos",
                ano=ano,
                mes=mes,
                tipo_indicador=indicador,
                tipo_medida=medida,
                valor=valor,
                calculado_em=now,
            )
        )

    cenario.atualizado_em = now
    db.commit()
    invalidate_panel_cache(cenario_id)
    elapsed_ms = round((perf_counter() - started_at) * 1000, 2)
    logger.info(
        "scenario_full_recalculation",
        extra={"cenario_id": str(cenario_id), "elapsed_ms": elapsed_ms},
    )
    return {
        "cenario_id": str(cenario_id),
        "status": "calculado",
        "indicadores_mensais": len(valores),
        "ajustes_divisionais_aplicados": ajustes_aplicados,
        "ajustes_redes_aplicados": ajustes_rede_aplicados,
        "tempo_ms": elapsed_ms,
    }


def recalculate_scenario_scope(
    db: Session,
    cenario_id: UUID,
    scopes: list[dict[str, object]],
) -> dict[str, object]:
    obter_cenario(db, cenario_id)
    started_at = perf_counter()
    normalized_scopes = {
        (
            int(scope["ano"]),
            int(scope["mes"]),
            str(scope["tipo_indicador"]),
            str(scope["tipo_medida"]),
        )
        for scope in scopes
    }
    affected_months = {(ano, mes) for ano, mes, _, _ in normalized_scopes}
    for ano, mes in affected_months:
        normalized_scopes.add((ano, mes, "giro", "indice"))
        normalized_scopes.add((ano, mes, "dias_estoque", "dias"))

    for ano, mes, indicador, medida in sorted(normalized_scopes):
        db.execute(
            delete(CenarioResultadoMensal).where(
                CenarioResultadoMensal.cenario_id == cenario_id,
                CenarioResultadoMensal.ano == ano,
                CenarioResultadoMensal.mes == mes,
                CenarioResultadoMensal.tipo_indicador == indicador,
                CenarioResultadoMensal.tipo_medida == medida,
                CenarioResultadoMensal.bloco == "RealFCT",
            )
        )
        db.execute(
            delete(CenarioResultadoAgregado).where(
                CenarioResultadoAgregado.cenario_id == cenario_id,
                CenarioResultadoAgregado.ano == ano,
                CenarioResultadoAgregado.mes == mes,
                CenarioResultadoAgregado.tipo_indicador == indicador,
                CenarioResultadoAgregado.tipo_medida == medida,
            )
        )

    values: dict[MetricKey, Decimal] = defaultdict(lambda: Decimal("0"))
    base_scopes = {
        scope for scope in normalized_scopes if scope[2] not in {"giro", "dias_estoque"}
    }
    for ano, mes, indicador, medida in base_scopes:
        values[(ano, mes, indicador, medida)] = _base_metric_value(
            db, ano, mes, indicador, medida
        )
    _apply_scoped_adjustments(values, db, cenario_id, base_scopes)
    _adicionar_derivados(values)

    now = utcnow()
    for (ano, mes, indicador, medida), value in sorted(values.items()):
        if (ano, mes, indicador, medida) not in normalized_scopes:
            continue
        db.add(
            CenarioResultadoMensal(
                cenario_id=cenario_id,
                ano=ano,
                mes=mes,
                tipo_indicador=indicador,
                tipo_medida=medida,
                bloco="RealFCT",
                valor=value,
                valor_base=value,
                calculado_em=now,
            )
        )
        db.add(
            CenarioResultadoAgregado(
                cenario_id=cenario_id,
                nivel_agregacao="global",
                chave_agregacao="todos",
                ano=ano,
                mes=mes,
                tipo_indicador=indicador,
                tipo_medida=medida,
                valor=value,
                calculado_em=now,
            )
        )
    cenario = obter_cenario(db, cenario_id)
    cenario.atualizado_em = now
    db.commit()
    invalidate_panel_cache(cenario_id)
    elapsed_ms = round((perf_counter() - started_at) * 1000, 2)
    logger.info(
        "scenario_scope_recalculation",
        extra={
            "cenario_id": str(cenario_id),
            "scope_count": len(base_scopes),
            "elapsed_ms": elapsed_ms,
        },
    )
    return {
        "cenario_id": str(cenario_id),
        "status": "calculado",
        "escopos_recalculados": len(base_scopes),
        "tempo_ms": elapsed_ms,
    }


def _base_metric_value(
    db: Session, ano: int, mes: int, indicador: str, medida: str
) -> Decimal:
    model_column = {
        ("sellin", "rs"): (FatoSellin, FatoSellin.valor_rs),
        ("sellin", "qtde"): (FatoSellin, FatoSellin.quantidade),
        ("sellout", "rs"): (FatoSellout, FatoSellout.valor_rs),
        ("sellout", "qtde"): (FatoSellout, FatoSellout.quantidade),
        ("estoque", "qtde"): (FatoEstoque, FatoEstoque.quantidade),
        ("positivacao", "qtde"): (FatoPositivacao, FatoPositivacao.quantidade),
    }.get((indicador, medida))
    if model_column is None:
        return Decimal("0")
    model, column = model_column
    stmt = select(func.coalesce(func.sum(column), 0)).where(
        model.ano == ano,
        model.mes == mes,
        column.is_not(None),
    )
    value = Decimal(str(db.scalar(stmt) or 0))
    return value


def _apply_scoped_adjustments(
    values: dict[MetricKey, Decimal],
    db: Session,
    cenario_id: UUID,
    scopes: set[MetricKey],
) -> None:
    adjustments = db.scalars(
        select(CenarioAjusteDivisional).where(
            CenarioAjusteDivisional.cenario_id == cenario_id
        )
    )
    applicable_network_keys = set()
    for adjustment in adjustments:
        key = (
            adjustment.ano,
            adjustment.mes,
            adjustment.tipo_indicador,
            adjustment.tipo_medida,
        )
        if key not in scopes:
            continue
        base = adjustment.valor_base
        final = calcular_valor_aplicado(
            adjustment.observacao,
            adjustment.considerar_novo_valor,
            adjustment.valor_contribuicao_comercial,
            adjustment.valor_orcamento,
            base,
        )
        adjustment.valor_final_aplicado = final
        if adjustment.considerar_novo_valor:
            values[key] += Decimal(str(final or 0)) - Decimal(str(base or 0))
        if deve_aplicar_ajuste_rede(
            adjustment.canal,
            adjustment.observacao,
            adjustment.considerar_novo_valor,
        ):
            applicable_network_keys.add(
                (adjustment.codigo_sku, adjustment.ano, adjustment.mes)
            )
    networks = db.scalars(
        select(CenarioAjusteRede).where(CenarioAjusteRede.cenario_id == cenario_id)
    )
    for adjustment in networks:
        if (
            adjustment.codigo_sku,
            adjustment.ano,
            adjustment.mes,
        ) not in applicable_network_keys:
            continue
        indicator, measure = _parse_tipo_medida_rede(adjustment.tipo_medida)
        key = (adjustment.ano, adjustment.mes, indicator, measure)
        if key in scopes:
            values[key] += Decimal(str(adjustment.valor or 0))


def montar_dashboard(db: Session, cenario_id: UUID, ano: int | None = None) -> dict[str, object]:
    obter_cenario(db, cenario_id)
    stmt = select(CenarioResultadoMensal).where(CenarioResultadoMensal.cenario_id == cenario_id)
    if ano is not None:
        stmt = stmt.where(CenarioResultadoMensal.ano == ano)
    rows = list(db.scalars(stmt))
    if not rows:
        calcular_cenario(db, cenario_id)
        rows = list(db.scalars(stmt))

    totals: dict[tuple[str, str], Decimal] = defaultdict(lambda: Decimal("0"))
    series: dict[tuple[int, int], dict[str, object]] = {}
    for row in rows:
        key = (row.tipo_indicador, row.tipo_medida)
        value = Decimal(str(row.valor or 0))
        totals[key] += value
        month_key = (row.ano, row.mes)
        series.setdefault(month_key, {"ano": row.ano, "mes": row.mes})
        series[month_key][f"{row.tipo_indicador}_{row.tipo_medida}"] = value

    base_totals = _totais_base(db, cenario_id, ano)
    kpis = []
    for nome, indicador, medida in (
        ("sell_in_rs", "sellin", "rs"),
        ("sell_in_qtde", "sellin", "qtde"),
        ("sell_out_rs", "sellout", "rs"),
        ("sell_out_qtde", "sellout", "qtde"),
        ("estoque", "estoque", "qtde"),
        ("positivacao", "positivacao", "qtde"),
        ("giro", "giro", "indice"),
        ("dias_estoque", "dias_estoque", "dias"),
    ):
        value = totals.get((indicador, medida), Decimal("0"))
        base_value = base_totals.get((indicador, medida))
        variacao = None
        if base_value not in (None, Decimal("0")):
            variacao = (value - base_value) / base_value
        kpis.append({"nome": nome, "valor": value, "variacao_vs_base": variacao})

    current_month = date.today().month
    current_year = date.today().year
    ytg = Decimal("0")
    total_ano = Decimal("0")
    for row in rows:
        if row.tipo_indicador == "sellin" and row.tipo_medida == "rs":
            value = Decimal(str(row.valor or 0))
            total_ano += value
            if row.ano > current_year or (row.ano == current_year and row.mes >= current_month):
                ytg += value
    kpis.append({"nome": "total_ytg", "valor": ytg, "variacao_vs_base": None})
    kpis.append({"nome": "total_ano", "valor": total_ano, "variacao_vs_base": None})

    return {
        "cenario_id": cenario_id,
        "kpis": kpis,
        "serie_mensal": [series[key] for key in sorted(series)],
        "rankings": {"rede": [], "sku": [], "regional": [], "marca": []},
    }


def comparar_cenarios(db: Session, cenario_a: UUID, cenario_b: UUID) -> dict[str, object]:
    for cenario_id in (cenario_a, cenario_b):
        try:
            obter_cenario(db, cenario_id)
        except CenarioNotFoundError:
            raise

    totais_a = _totais_resultado(db, cenario_a)
    totais_b = _totais_resultado(db, cenario_b)
    if not totais_a:
        calcular_cenario(db, cenario_a)
        totais_a = _totais_resultado(db, cenario_a)
    if not totais_b:
        calcular_cenario(db, cenario_b)
        totais_b = _totais_resultado(db, cenario_b)

    indicadores = []
    for key in sorted(set(totais_a) | set(totais_b)):
        valor_a = totais_a.get(key, Decimal("0"))
        valor_b = totais_b.get(key, Decimal("0"))
        delta = valor_b - valor_a
        delta_pct = None if valor_a == 0 else delta / valor_a
        indicadores.append(
            {
                "tipo_indicador": key[0],
                "tipo_medida": key[1],
                "valor_a": valor_a,
                "valor_b": valor_b,
                "delta": delta,
                "delta_pct": delta_pct,
            }
        )
    return {"cenario_a": cenario_a, "cenario_b": cenario_b, "indicadores": indicadores}


def _adicionar_fato(
    valores: dict[MetricKey, Decimal],
    db: Session,
    model,
    indicador: str,
    medida: str,
    column,
    *,
    canal: str | None = None,
) -> None:
    stmt = (
        select(model.ano, model.mes, func.coalesce(func.sum(column), 0))
        .where(column.is_not(None))
    )
    if canal:
        stmt = stmt.join(DimCanal, model.canal_id == DimCanal.id).where(DimCanal.nome == canal)
    stmt = stmt.group_by(model.ano, model.mes)
    for ano, mes, total in db.execute(stmt):
        valores[(int(ano), int(mes), indicador, medida)] += Decimal(str(total or 0))


def _aplicar_ajustes_divisionais(valores: dict[MetricKey, Decimal], db: Session, cenario_id: UUID) -> int:
    total = 0
    ajustes = db.scalars(
        select(CenarioAjusteDivisional).where(CenarioAjusteDivisional.cenario_id == cenario_id)
    )
    for ajuste in ajustes:
        valor_base = ajuste.valor_base
        final = calcular_valor_aplicado(
            ajuste.observacao,
            ajuste.considerar_novo_valor,
            ajuste.valor_contribuicao_comercial,
            ajuste.valor_orcamento,
            valor_base,
        )
        ajuste.valor_final_aplicado = final
        if ajuste.considerar_novo_valor:
            base = Decimal(str(valor_base or 0))
            delta = Decimal(str(final or 0)) - base
            valores[(ajuste.ano, ajuste.mes, ajuste.tipo_indicador, ajuste.tipo_medida)] += delta
            total += 1
    return total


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


def _aplicar_ajustes_redes(valores: dict[MetricKey, Decimal], db: Session, cenario_id: UUID) -> int:
    total = 0
    stmt_divs = select(
        CenarioAjusteDivisional.codigo_sku,
        CenarioAjusteDivisional.ano,
        CenarioAjusteDivisional.mes,
        CenarioAjusteDivisional.canal,
        CenarioAjusteDivisional.observacao,
        CenarioAjusteDivisional.considerar_novo_valor,
    ).where(
        CenarioAjusteDivisional.cenario_id == cenario_id,
        CenarioAjusteDivisional.canal == "Redes",
        CenarioAjusteDivisional.considerar_novo_valor == true(),
    )
    divs_cache = {}
    for sku, ano, mes, canal, obs, considerar in db.execute(stmt_divs):
        divs_cache[(sku, ano, mes)] = (canal, obs, considerar)

    ajustes = db.scalars(select(CenarioAjusteRede).where(CenarioAjusteRede.cenario_id == cenario_id))
    for ajuste in ajustes:
        divisional_info = divs_cache.get((ajuste.codigo_sku, ajuste.ano, ajuste.mes))
        if divisional_info:
            canal, obs, considerar = divisional_info
            if deve_aplicar_ajuste_rede(canal, obs, considerar):
                indicador, medida = _parse_tipo_medida_rede(ajuste.tipo_medida)
                valores[(ajuste.ano, ajuste.mes, indicador, medida)] += Decimal(str(ajuste.valor or 0))
                total += 1
    return total


def _adicionar_derivados(valores: dict[MetricKey, Decimal]) -> None:
    meses = {(ano, mes) for ano, mes, _, _ in valores}
    for ano, mes in meses:
        sellout_qtde = valores.get((ano, mes, "sellout", "qtde"), Decimal("0"))
        estoque = valores.get((ano, mes, "estoque", "qtde"), Decimal("0"))
        if estoque:
            valores[(ano, mes, "giro", "indice")] = sellout_qtde / estoque
        if sellout_qtde:
            valores[(ano, mes, "dias_estoque", "dias")] = (estoque / sellout_qtde) * Decimal("30")


def _parse_tipo_medida_rede(tipo_medida: str) -> tuple[str, str]:
    normalized = tipo_medida.casefold()
    indicador = "sellin" if "sellin" in normalized or "sell-in" in normalized else "sellout"
    medida = "rs" if "r$" in normalized or "valor" in normalized else "qtde"
    return indicador, medida


def _totais_resultado(db: Session, cenario_id: UUID) -> dict[tuple[str, str], Decimal]:
    stmt = (
        select(
            CenarioResultadoMensal.tipo_indicador,
            CenarioResultadoMensal.tipo_medida,
            func.coalesce(func.sum(CenarioResultadoMensal.valor), 0),
        )
        .where(CenarioResultadoMensal.cenario_id == cenario_id)
        .group_by(CenarioResultadoMensal.tipo_indicador, CenarioResultadoMensal.tipo_medida)
    )
    return {(indicador, medida): Decimal(str(total or 0)) for indicador, medida, total in db.execute(stmt)}


def _totais_base(db: Session, cenario_id: UUID, ano: int | None) -> dict[tuple[str, str], Decimal]:
    cenario = db.get(Cenario, cenario_id)
    if not cenario or not cenario.cenario_base_id:
        return {}
    stmt = (
        select(
            CenarioResultadoMensal.tipo_indicador,
            CenarioResultadoMensal.tipo_medida,
            func.coalesce(func.sum(CenarioResultadoMensal.valor), 0),
        )
        .where(CenarioResultadoMensal.cenario_id == cenario.cenario_base_id)
        .group_by(CenarioResultadoMensal.tipo_indicador, CenarioResultadoMensal.tipo_medida)
    )
    if ano is not None:
        stmt = stmt.where(CenarioResultadoMensal.ano == ano)
    return {(indicador, medida): Decimal(str(total or 0)) for indicador, medida, total in db.execute(stmt)}
