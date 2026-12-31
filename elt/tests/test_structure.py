from app.domain.models import CategoryConfig, ColumnSpec, DataType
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


def config_with(*names):
    columns = [ColumnSpec(name, order, DataType.TEXT) for order, name in enumerate(names, start=1)]
    return CategoryConfig(1, "Físico Químico", 1, columns, [], [], rule_version_id=None)


def test_se_asocian_los_nombres_escritos_distinto():
    config = config_with(
        "Grasa", "Densidad (g/cm3)", "F. INGRESO muestreo / solicitud", "Grasa C/NC", "LÍNEA"
    )
    headers = ["grasa", "DENSIDAD g/cm3", "F INGRESO MUESTREO SOLICITUD", "Grasa_C_NC", "Linea"]
    result = check_structure(headers, config)
    assert result.ok and not result.unexpected and not result.missing_optional
    assert canonical_headers(headers, config) == dict(
        zip(
            headers,
            ["Grasa", "Densidad (g/cm3)", "F. INGRESO muestreo / solicitud", "Grasa C/NC", "LÍNEA"],
            strict=True,
        )
    )


def test_columnas_distintas_no_se_mezclan():
    config = config_with("Vacio", "Vacio 37°", "Vacio 55°", "Manchas De Sangre Menor (3 mm)")
    result = check_structure(["VACIO", "vacio 55", "Manchas de sangre mayor (3 mm)"], config)
    assert canonical_headers(["VACIO", "vacio 55"], config) == {"VACIO": "Vacio", "vacio 55": "Vacio 55°"}
    assert "Vacio 37°" in result.missing_optional
    assert "Manchas De Sangre Menor (3 mm)" in result.missing_optional
    assert result.unexpected == ["Manchas de sangre mayor (3 mm)"]


def test_un_nombre_solo_parecido_se_avisa_y_no_se_asocia():
    config = config_with("Densidad (g/cm3)")
    result = check_structure(["Densidad"], config)
    assert result.suggestions == {"Densidad (g/cm3)": "Densidad"}
    assert canonical_headers(["Densidad"], config) == {}


def test_no_sugiere_columnas_que_cambian_una_palabra_entera():
    config = config_with("Manchas De Sangre Menor (3 mm)", "Vacio 37°", "PLANTA")
    result = check_structure(["Manchas de sangre mayor (3 mm)", "Vacio 55°", "PLANTAA"], config)
    assert result.suggestions == {"PLANTA": "PLANTAA"}
