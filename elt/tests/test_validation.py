import pandas as pd

from app.domain.models import RuleConfig, Severity
from app.domain.rules import ROW_NUMBER, registry
from app.domain.validation import ValidationEngine, structure_rules
from tests.factories import HEADERS, VALID_ROW, mycotoxin_config


def frame(*rows):
    data = pd.DataFrame(list(rows), columns=HEADERS)
    data[ROW_NUMBER] = range(2, len(data) + 2)
    return data


def test_la_estructura_genera_reglas_de_obligatorio_y_cumplimiento():
    codes = [rule.rule_type for rule in structure_rules(mycotoxin_config())]
    assert codes == ["obligatorio", "valor_cumplimiento"]


def test_una_advertencia_no_rechaza_la_fila():
    warning = RuleConfig("obligatorio", ["LÍNEA"], severity=Severity.WARNING, message="Sin línea")
    row = VALID_ROW.copy()
    row[3] = ""
    report = ValidationEngine(registry).validate(frame(row), mycotoxin_config([warning]))
    assert report.rows_with_errors() == set()
    assert report.rows_with_warnings() == {2}
