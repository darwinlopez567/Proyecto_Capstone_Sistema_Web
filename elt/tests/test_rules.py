import pandas as pd
import pytest

from app.domain.models import RuleConfig, Severity
from app.domain.rules import ROW_NUMBER, Rule, RuleRegistry, UnknownRuleTypeError, registry


def frame(**columns):
    data = pd.DataFrame(columns)
    data[ROW_NUMBER] = range(2, len(data) + 2)
    return data


def test_obligatorio_detecta_celdas_vacias():
    rule = registry.build(RuleConfig("obligatorio", ["PLANTA"]))
    violations = rule.validar(frame(PLANTA=["ABA Puembo", "", " "]))
    assert [v.row for v in violations] == [3, 4]
    assert violations[0].column == "PLANTA"


def test_valor_cumplimiento_acepta_variantes_y_rechaza_otros():
    rule = registry.build(RuleConfig("valor_cumplimiento", ["X C/NC"], severity=Severity.WARNING))
    violations = rule.validar(frame(**{"X C/NC": ["C", "cumple ", "N/A", "quizá"]}))
    assert len(violations) == 1
    assert violations[0].row == 5 and violations[0].severity == Severity.WARNING


def test_el_mensaje_configurado_reemplaza_al_mensaje_por_defecto():
    rule = registry.build(RuleConfig("obligatorio", ["LOTE"], message="Falta el lote"))
    assert rule.validar(frame(LOTE=[""]))[0].reason == "Falta el lote"


def test_tipo_desconocido_lanza_error():
    with pytest.raises(UnknownRuleTypeError):
        registry.build(RuleConfig("no_existe", ["A"]))


def test_registrar_un_tipo_nuevo_no_modifica_los_existentes():
    local = RuleRegistry()

    @local.register
    class AlwaysOk(Rule):
        code = "siempre_ok"
        description = "Prueba"

        def validar(self, data):
            return []

    assert local.available() == {"siempre_ok": "Prueba"}
    assert "obligatorio" in registry.available()


def test_una_regla_sin_codigo_no_se_puede_registrar():
    class NoCode(Rule):
        def validar(self, data):
            return []

    with pytest.raises(ValueError):
        RuleRegistry().register(NoCode)
