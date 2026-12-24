import pandas as pd

from app.domain.models import RuleConfig, Severity
from app.domain.rules import ROW_NUMBER, registry
from app.domain.validation import ValidationEngine, clean_compliance, structure_rules
from tests.factories import HEADERS, VALID_ROW, mycotoxin_config


def frame(*rows):
    data = pd.DataFrame(list(rows), columns=HEADERS)
    data[ROW_NUMBER] = range(2, len(data) + 2)
    return data


def test_la_estructura_genera_reglas_de_obligatorio_y_cumplimiento():
    codes = [rule.rule_type for rule in structure_rules(mycotoxin_config())]
    assert codes == ["sin_errores_formula", "obligatorio", "valor_cumplimiento"]


def test_una_advertencia_no_rechaza_la_fila():
    warning = RuleConfig("obligatorio", ["LÍNEA"], severity=Severity.WARNING, message="Sin línea")
    row = VALID_ROW.copy()
    row[3] = ""
    report = ValidationEngine(registry).validate(frame(row), mycotoxin_config([warning]))
    assert report.rows_with_errors() == set()
    assert report.rows_with_warnings() == {2}


def test_los_cnc_con_espacios_se_limpian_con_advertencia():
    row = VALID_ROW.copy()
    row[5] = " C "
    data = frame(row)
    cleaned, warnings = clean_compliance(data, mycotoxin_config())
    assert cleaned.loc[0, "AFLATOXINA C/NC"] == "C"
    assert data.loc[0, "AFLATOXINA C/NC"] == " C "
    assert [(w.row, w.column, w.severity) for w in warnings] == [(2, "AFLATOXINA C/NC", Severity.WARNING)]
    assert "se tomó como C" in warnings[0].reason


def test_un_valor_invalido_no_se_limpia_ni_advierte():
    row = VALID_ROW.copy()
    row[5] = " X "
    cleaned, warnings = clean_compliance(frame(row), mycotoxin_config())
    assert cleaned.loc[0, "AFLATOXINA C/NC"] == " X "
    assert all(w.column != "AFLATOXINA C/NC" for w in warnings)


def test_el_dictamen_se_revisa_con_los_cnc_ya_limpios():
    # En el Excel "NC " no cuenta como NC y el dictamen sale C; el sistema lo detecta.
    rule = RuleConfig("coherencia_dictamen", [])
    row = VALID_ROW.copy()
    row[7] = "NC "
    report = ValidationEngine(registry).validate(frame(row), mycotoxin_config([rule]))
    errors = [v for v in report.violations if v.severity == Severity.ERROR]
    assert [(v.column, v.correction) for v in errors] == [
        ("Dictamen Final C/NC", "Escriba NC en el dictamen final")
    ]
    assert report.rows_with_warnings() == {2}


def test_un_error_de_formula_rechaza_la_fila():
    row = VALID_ROW.copy()
    row[4] = "#DIV/0!"
    row[3] = "#N/D"
    report = ValidationEngine(registry).validate(frame(row), mycotoxin_config())
    errors = [(v.column, v.reason) for v in report.violations if v.severity == Severity.ERROR]
    assert errors == [
        ("LÍNEA", "La celda tiene un error de fórmula de Excel (#N/D)"),
        ("AFLATOXINA (ppb)", "La celda tiene un error de fórmula de Excel (#DIV/0!)"),
    ]
    assert report.rows_with_errors() == {2}


def test_se_saltan_las_reglas_de_columnas_que_el_excel_no_trae():
    rules = [
        RuleConfig("rango", ["AFLATOXINA (ppb)", "FUMONISINA (ppm)"], {"minimo": 0}),
        RuleConfig("comparacion", ["AFLATOXINA (ppb)", "FUMONISINA (ppm)"], {"operador": "<"}),
        RuleConfig("obligatorio", ["FUMONISINA C/NC"]),
    ]
    row = VALID_ROW.copy()
    row[4] = "-3"
    data = frame(row).drop(columns=["FUMONISINA (ppm)", "FUMONISINA C/NC"])
    report = ValidationEngine(registry).validate(data, mycotoxin_config(rules))
    assert [(v.column, v.severity) for v in report.violations] == [("AFLATOXINA (ppb)", "ERROR")]


def test_obligatoria_solo_exige_dato_en_la_fecha_y_la_planta():
    config = mycotoxin_config()
    required = next(rule for rule in structure_rules(config) if rule.rule_type == "obligatorio")
    roles = {c.name: c.role for c in config.columns}
    assert required.columns
    assert all(roles[name] in ("FECHA_MUESTREO", "PLANTA") for name in required.columns)


def test_una_obligatoria_vacia_o_con_na_no_rechaza_la_fila():
    row = ["", *VALID_ROW[1:4], "N/A", "N/A", *VALID_ROW[6:]]
    report = ValidationEngine(registry).validate(frame(row), mycotoxin_config())
    assert report.rows_with_errors() == set()


def test_la_planta_vacia_rechaza_la_fila_sin_mostrar_nan():
    row = [*VALID_ROW[:2], float("nan"), *VALID_ROW[3:]]
    report = ValidationEngine(registry).validate(frame(row), mycotoxin_config())
    errors = [v for v in report.violations if v.column == "PLANTA"]
    assert errors and errors[0].value is None
