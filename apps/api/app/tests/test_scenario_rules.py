import pytest
from decimal import Decimal

from app.calculation.scenario import CenarioBloqueadoError, duplicar_nome_cenario, validar_cenario_editavel
from app.services.cenarios import (
    _chave_distribuicao_im,
    _distribuir_valor_im,
    _peso_distribuicao_im,
)


def test_cenario_congelado_bloqueia_edicao() -> None:
    with pytest.raises(CenarioBloqueadoError):
        validar_cenario_editavel(status="congelado", bloqueado=False)


def test_cenario_bloqueado_bloqueia_edicao() -> None:
    with pytest.raises(CenarioBloqueadoError):
        validar_cenario_editavel(status="rascunho", bloqueado=True)


def test_duplicar_nome_cenario() -> None:
    assert duplicar_nome_cenario("Cenario Conservador") == "Cenario Conservador - copia"


def test_distribuicao_im_agrupa_canais_independentes() -> None:
    chave_ed = _chave_distribuicao_im("sellout", "qtde", "ED", "50008", 2026, 5)
    chave_opl = _chave_distribuicao_im("sellout", "qtde", "OPL", "50008", 2026, 5)
    chave_redes = _chave_distribuicao_im("sellout", "qtde", "REDES", "50008", 2026, 5)

    assert chave_ed == chave_opl
    assert chave_redes != chave_ed


def test_distribuicao_im_preserva_total() -> None:
    total = Decimal("100")
    pesos = [Decimal("20"), Decimal("30"), Decimal("50")]
    distribuidos = [
        _distribuir_valor_im(total, peso, sum(pesos), len(pesos))
        for peso in pesos
    ]

    assert sum(distribuidos) == total
    assert _peso_distribuicao_im(Decimal("-20"), Decimal("5")) == Decimal("20")
    assert _peso_distribuicao_im(None, Decimal("-5")) == Decimal("5")
