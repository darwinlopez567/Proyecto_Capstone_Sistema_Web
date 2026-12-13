import pytest

from app.domain.values import clean_text, normalize_compliance, to_number


@pytest.mark.parametrize(
    "value, expected",
    [
        ("C", "C"),
        ("cumple ", "C"),
        ("CUMPLE", "C"),
        ("nc", "NC"),
        ("No cumple", "NC"),
        ("N/A", "NA"),
        ("", "NA"),
        (None, "NA"),
        ("talvez", None),
    ],
)
def test_normaliza_el_cumplimiento(value, expected):
    assert normalize_compliance(value) == expected


def test_quita_espacios_invisibles():
    assert clean_text("  ABA​  Puembo ") == "ABA Puembo"


def test_convierte_numeros_con_coma():
    assert to_number("1,5") == 1.5
    assert to_number("<0,5") is None
