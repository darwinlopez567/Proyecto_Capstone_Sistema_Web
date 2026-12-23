from app.domain.structure import canonical_headers, check_structure
from tests.factories import HEADERS, mycotoxin_config


def test_estructura_correcta_ignora_mayusculas_y_espacios():
    headers = [h.upper() + "  " for h in HEADERS]
    result = check_structure(headers, mycotoxin_config())
    assert result.ok
    assert canonical_headers(headers, mycotoxin_config())[headers[0]] == "ID Micotoxinas"


def test_columna_faltante_sugiere_el_nombre_parecido():
    headers = [h if h != "AFLATOXINA C/NC" else "AFLATOXlNA C/NC" for h in HEADERS]
    result = check_structure(headers, mycotoxin_config())
    assert result.ok
    assert result.missing_optional == ["AFLATOXINA C/NC"]
    assert result.suggestions == {"AFLATOXINA C/NC": "AFLATOXlNA C/NC"}
    assert result.unexpected == ["AFLATOXlNA C/NC"]
