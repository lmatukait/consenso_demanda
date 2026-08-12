from collections.abc import Iterable
from decimal import Decimal


def somar_valores(valores: Iterable[Decimal | int | float | None]) -> Decimal:
    total = Decimal("0")
    for valor in valores:
        if valor is not None:
            total += Decimal(str(valor))
    return total


def agregar_resultados(
    linhas: Iterable[dict],
    chaves: tuple[str, ...],
    campo_valor: str = "valor",
) -> list[dict]:
    acumulado: dict[tuple, Decimal] = {}
    for linha in linhas:
        chave = tuple(linha.get(campo) for campo in chaves)
        valor = linha.get(campo_valor)
        acumulado[chave] = acumulado.get(chave, Decimal("0")) + (
            Decimal(str(valor)) if valor is not None else Decimal("0")
        )

    return [
        {**dict(zip(chaves, chave, strict=True)), campo_valor: valor}
        for chave, valor in acumulado.items()
    ]
