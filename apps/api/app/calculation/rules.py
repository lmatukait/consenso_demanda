from decimal import Decimal
from typing import TypeAlias
from unicodedata import normalize

NumberLike: TypeAlias = Decimal | int | float | str | None


def _normalize_text(value: str | None) -> str:
    text = (value or "").strip()
    try:
        text = text.encode("latin1").decode("utf-8")
    except UnicodeError:
        pass
    decomposed = normalize("NFKD", text.casefold())
    return decomposed.encode("ascii", "ignore").decode("ascii")


def _to_decimal(value: NumberLike) -> Decimal | None:
    if value is None or value == "":
        return None
    if isinstance(value, Decimal):
        dec = value
    else:
        dec = Decimal(str(value))
    return dec.quantize(Decimal("1.0000"))


def observacao_usa_orcamento(observacao: str | None) -> bool:
    return _normalize_text(observacao) == "orcamento"


def calcular_valor_aplicado(
    observacao: str | None,
    considerar_novo_valor: bool,
    valor_contribuicao: NumberLike,
    valor_orcamento: NumberLike,
    valor_base: NumberLike,
) -> Decimal | None:
    if not considerar_novo_valor:
        return _to_decimal(valor_base)

    if observacao_usa_orcamento(observacao):
        return _to_decimal(valor_orcamento)

    return _to_decimal(valor_contribuicao)


def deve_aplicar_ajuste_rede(
    canal: str | None,
    observacao: str | None,
    considerar_novo_valor: bool,
) -> bool:
    return (
        considerar_novo_valor
        and _normalize_text(canal) == "redes"
        and not observacao_usa_orcamento(observacao)
    )


def aplicar_ajuste_divisional(
    observacao: str | None,
    considerar_novo_valor: bool,
    valor_contribuicao: NumberLike,
    valor_orcamento: NumberLike,
    valor_base: NumberLike,
) -> Decimal | None:
    return calcular_valor_aplicado(
        observacao=observacao,
        considerar_novo_valor=considerar_novo_valor,
        valor_contribuicao=valor_contribuicao,
        valor_orcamento=valor_orcamento,
        valor_base=valor_base,
    )


def aplicar_ajuste_rede(
    canal: str | None,
    observacao: str | None,
    considerar_novo_valor: bool,
    valor_ajuste_rede: NumberLike,
    peso_representatividade: NumberLike,
    valor_base: NumberLike,
) -> Decimal | None:
    if not deve_aplicar_ajuste_rede(canal, observacao, considerar_novo_valor):
        return _to_decimal(valor_base)

    ajuste = _to_decimal(valor_ajuste_rede) or Decimal("0")
    peso = _to_decimal(peso_representatividade) or Decimal("0")
    return ajuste * peso
