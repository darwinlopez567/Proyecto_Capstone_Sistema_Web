from dataclasses import replace
from datetime import datetime

from app.domain.models import RuleConfig, Severity
from app.domain.rules import registry
from app.domain.validation import ValidationEngine
from app.services.excel_reader import ExcelReader
from app.services.load_processor import LoadProcessor
from app.services.reprocessor import STALE_MESSAGE, Reprocessor
from tests.factories import HEADERS, VALID_ROW, excel_bytes, mycotoxin_config
from tests.fakes import FakeUnitOfWork, MemoryStore

DAY = "F. INGRESO muestreo / solicitud"
MAX_5 = RuleConfig("rango", ["AFLATOXINA (ppb)"], {"maximo": 5}, rule_id=1)
MAX_10 = RuleConfig("rango", ["AFLATOXINA (ppb)"], {"maximo": 10}, rule_id=2)
LINE = RuleConfig("obligatorio", ["LÍNEA"], rule_id=3)


def row(**changes):
    return list((dict(zip(HEADERS, VALID_ROW, strict=True)) | changes).values())


ROWS = [row(), row(**{"AFLATOXINA (ppb)": 7}), row(**{"LÍNEA": None}), row(PLANTA="Otra")]


def loaded(rules, rows=ROWS):
    """Carga ya ejecutada con esas reglas."""
    store = MemoryStore(replace(mycotoxin_config(), rules=rules), excel_bytes(rows))
    store.old_types = {rule.rule_id: rule.rule_type for rule in rules}
    processor = LoadProcessor(lambda: FakeUnitOfWork(store), ExcelReader(), ValidationEngine(registry))
    processor.process(processor.claim(1))
    return store


def compare(store, rules):
    store.config = replace(store.config, rules=rules, rule_version_id=2)
    service = Reprocessor(lambda: FakeUnitOfWork(store), ValidationEngine(registry))
    service.compare(service.claim_comparison(1))
    return service


def test_compara_sin_cambiar_los_datos():
    store = loaded([MAX_5])
    before = (list(store.rows), list(store.records), list(store.violations))
    compare(store, [MAX_10, LINE])
    result = store.compared[10]
    assert store.reprocess_status == "COMPARADO"
    assert (store.rows, store.records, store.violations) == before and store.outcomes == []
    assert (result.rows, result.valid_before, result.valid_after) == (4, 2, 2)
    assert (result.recovered, result.rejected_now) == ([3], [4])
    assert "AFLATOXINA (ppb)" in result.changes[0].reason and "LÍNEA" in result.changes[1].reason
    assert store.problems == {
        ("AFLATOXINA (ppb)", "rango"): (1, 0),
        ("LÍNEA", "obligatorio"): (0, 1),
        ("PLANTA", None): (1, 1),
    }


def test_aplicar_guarda_lo_comparado():
    store = loaded([MAX_5])
    service = compare(store, [MAX_10, LINE])
    service.apply(service.claim_application(1))
    assert store.reprocess_status == "APLICADO"
    assert [(r.number, r.is_valid) for r in store.rows] == [(2, True), (3, True), (4, False), (5, False)]
    assert {r.row for r in store.records} == {2, 3} and store.retired == [4]
    assert {v.row for v in store.violations} == {4, 5}
    load_id, version, error_file = store.outcomes[0]
    assert (load_id, version) == (10, 2) and store.files[error_file][0] == "Errores_Micotoxinas.xlsx"
    assert store.audit[-1] == (
        "terminar_reproceso",
        "Cargas: 1. Filas que pasan a válidas: 1; a rechazadas: 1",
    )


def test_las_mismas_reglas_dan_el_mismo_resultado():
    """Los números y las fechas de Excel se guardan como texto y deben volver a leerse igual."""
    rules = [
        RuleConfig("tipo_dato", [DAY], {"tipo": "FECHA"}, rule_id=1),
        RuleConfig("tipo_dato", ["AFLATOXINA (ppb)"], {"tipo": "NUMERO"}, rule_id=2),
        RuleConfig("sin_caracteres_raros", ["LÍNEA"], rule_id=3, severity=Severity.WARNING),
        RuleConfig("sin_duplicados", ["ID Micotoxinas"], rule_id=4),
        MAX_5,
    ]
    rows = [
        row(**{DAY: datetime(2024, 5, 3), "AFLATOXINA (ppb)": 4.5}),
        row(**{DAY: datetime(2024, 5, 4, 8, 30), "ID Micotoxinas": 2, "AFLATOXINA (ppb)": 5}),
        row(**{"ID Micotoxinas": 2, "LÍNEA": "Pel\u200blet"}),
        row(**{"ID Micotoxinas": 3, "AFLATOXINA C/NC": "C ", "AFLATOXINA (ppb)": "N/A"}),
        row(**{"ID Micotoxinas": 4, DAY: "ayer", "AFLATOXINA (ppb)": "#N/A"}),
    ]
    store = loaded(rules, rows)
    violations = list(store.violations)
    assert violations and any(r.is_valid for r in store.rows)
    service = compare(store, rules)
    result = store.compared[10]
    assert result.changes == [] and result.warnings_before == result.warnings_after > 0
    service.apply(service.claim_application(1))
    assert store.violations == violations
    assert store.outcomes == [(10, 2, None)]


def test_si_los_datos_cambiaron_no_aplica_nada():
    store = loaded([MAX_5])
    service = compare(store, [MAX_10])
    store.rows = store.rows[:-1]
    service.apply(service.claim_application(1))
    assert (store.reprocess_status, store.reprocess_message) == ("FALLIDO", STALE_MESSAGE)
    assert store.outcomes == [] and store.retired == []


def test_un_fallo_al_guardar_no_deja_nada_a_medias():
    store = loaded([MAX_5])
    service = compare(store, [MAX_10])
    before = (list(store.rows), list(store.violations))
    store.fail_on_clean = True
    service.apply(service.claim_application(1))
    assert store.reprocess_status == "FALLIDO" and "simulado" not in store.reprocess_message
    assert (store.rows, store.violations) == before and store.outcomes == []


def test_solo_se_aplica_una_comparacion_terminada_y_una_vez():
    store = loaded([MAX_5])
    service = Reprocessor(lambda: FakeUnitOfWork(store), ValidationEngine(registry))
    assert service.claim_application(1) is None
    service = compare(store, [MAX_10])
    assert service.claim_application(1) and service.claim_application(1) is None
