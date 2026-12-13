import pandas as pd

from app.domain.rules import ROW_NUMBER
from app.domain.transform import to_long_format
from tests.factories import HEADERS, VALID_ROW, mycotoxin_config


def frame(*rows):
    data = pd.DataFrame(list(rows), columns=HEADERS)
    data[ROW_NUMBER] = range(2, len(data) + 2)
    return data


def test_gira_a_formato_largo_y_normaliza_el_cumplimiento():
    records, violations = to_long_format(frame(VALID_ROW), mycotoxin_config())
    assert violations == []
    assert [(r.analysis_id, r.compliance, r.compliance_value) for r in records] == [(1, "C", 1), (2, "C", 1)]
    assert records[1].result_number == 1.2
    assert records[0].sample_date.isoformat() == "2024-05-03"
    assert records[0].line == "Pellet" and records[0].final_verdict == "C"


def test_nc_vale_cero_y_na_sin_resultado_se_omite():
    row = VALID_ROW[:4] + ["30", "NC", "", "N/A", "NC"]
    records, _ = to_long_format(frame(row), mycotoxin_config())
    assert [(r.analysis_id, r.compliance_value) for r in records] == [(1, 0)]


def test_na_con_resultado_queda_con_valor_nulo():
    row = VALID_ROW[:6] + ["0,5", "N/A", "C"]
    records, _ = to_long_format(frame(row), mycotoxin_config())
    assert records[1].compliance == "NA" and records[1].compliance_value is None


def test_fecha_invalida_rechaza_la_fila():
    row = VALID_ROW.copy()
    row[1] = "ayer"
    records, violations = to_long_format(frame(row), mycotoxin_config())
    assert records == []
    assert violations[0].row == 2 and violations[0].column == "F. INGRESO muestreo / solicitud"
