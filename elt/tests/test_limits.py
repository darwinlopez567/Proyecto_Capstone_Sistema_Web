from datetime import date

from app.domain.limits import Limit, LimitTable


def test_limite_describe_su_valor():
    assert Limit(1, minimum=1, maximum=2).describe() == "entre 1 y 2"
    assert Limit(1, minimum=1).describe() == "mínimo 1"
    assert Limit(1, text="Ausencia").describe() == "'Ausencia'"


def test_resultado_no_numerico_no_se_evalua():
    assert Limit(1, maximum=5).expected("<0,5 ND") is None


def test_sin_fecha_solo_aplica_el_limite_abierto():
    table = LimitTable([Limit(1, maximum=1, valid_to=date(2020, 1, 1)), Limit(1, maximum=9)])
    assert table.find(1, None, None).maximum == 9
    assert table.find(1, None, date(2019, 5, 1)).maximum == 1
    assert table.find(2, None, None) is None
