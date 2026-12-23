import pandas as pd

from app.domain.rules import ROW_NUMBER
from app.domain.transform import to_long_format
from tests.factories import HEADERS, VALID_ROW, mycotoxin_config, quality_index_config


def frame(*rows):
    data = pd.DataFrame(list(rows), columns=HEADERS)
    data[ROW_NUMBER] = range(2, len(data) + 2)
    return data


def test_gira_a_formato_largo_y_normaliza_el_cumplimiento():
    clean, violations = to_long_format(frame(VALID_ROW), mycotoxin_config())
    records = clean.results
    assert violations == []
    assert [(r.analysis_id, r.compliance, r.compliance_value) for r in records] == [(1, "C", 1), (2, "C", 1)]
    assert records[1].result_number == 1.2
    assert records[0].sample_date.isoformat() == "2024-05-03"
    assert records[0].line == "Pellet" and records[0].final_verdict == "C"


def test_nc_vale_cero_y_na_sin_resultado_se_omite():
    row = VALID_ROW[:4] + ["30", "NC", "", "N/A", "NC"]
    clean, _ = to_long_format(frame(row), mycotoxin_config())
    records = clean.results
    assert [(r.analysis_id, r.compliance_value) for r in records] == [(1, 0)]


def test_na_con_resultado_queda_con_valor_nulo():
    row = VALID_ROW[:6] + ["0,5", "N/A", "C"]
    clean, _ = to_long_format(frame(row), mycotoxin_config())
    records = clean.results
    assert records[1].compliance == "NA" and records[1].compliance_value is None


def test_fecha_invalida_rechaza_la_fila():
    row = VALID_ROW.copy()
    row[1] = "ayer"
    clean, violations = to_long_format(frame(row), mycotoxin_config())
    records = clean.results
    assert records == []
    assert violations[0].row == 2 and violations[0].column == "F. INGRESO muestreo / solicitud"


def index_frame(*rows):
    names = [c.name for c in quality_index_config().columns]
    data = pd.DataFrame(list(rows), columns=names)
    data[ROW_NUMBER] = range(2, len(data) + 2)
    return data


def test_los_indices_son_las_columnas_numericas_sin_año_mes_ni_semana():
    clean, violations = to_long_format(
        index_frame(["21/12/2026", 52, "ABA Puembo", "Mascotas", 0.95, "Sin novedad", "0,8"]),
        quality_index_config(),
    )
    assert violations == [] and clean.results == []
    assert [(r.column, r.value, r.line) for r in clean.indexes] == [
        ("API HSD", 0.95, "Mascotas"),
        ("ICO proceso", 0.8, "Mascotas"),
    ]


def test_indice_vacio_se_omite_y_uno_que_no_es_numero_rechaza_la_fila():
    clean, violations = to_long_format(
        index_frame(
            ["21/12/2026", 52, "ABA Puembo", None, None, None, 0],
            ["21/12/2026", 52, "ABA Puembo", None, "alto", None, 0.7],
        ),
        quality_index_config(),
    )
    assert [(r.row, r.column, r.value) for r in clean.indexes] == [(2, "ICO proceso", 0)]
    assert [(v.row, v.column) for v in violations] == [(3, "API HSD")]
