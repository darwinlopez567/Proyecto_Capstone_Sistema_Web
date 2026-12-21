import pandas as pd
import pytest

from app.domain.models import AnalysisSpec, RuleConfig
from app.domain.rules import ROW_NUMBER, InvalidRuleConfigError, RuleContext, registry


def frame(**columns):
    data = pd.DataFrame(columns)
    data[ROW_NUMBER] = range(2, len(data) + 2)
    return data


def violations(rule_type, columns, data, context=None, **params):
    return registry.build(RuleConfig(rule_type, columns, params), context).validar(data)


def test_condicional_si_nc_entonces_observacion_obligatoria():
    data = frame(DICTAMEN=["NC", "C", "nc", "NC"], OBS=["", "", "Reproceso", None])
    found = violations(
        "condicional",
        ["DICTAMEN", "OBS"],
        data,
        si_condicion="=",
        si_valor="NC",
        entonces_condicion="no_vacio",
    )
    assert [v.row for v in found] == [2, 5]
    assert found[0].column == "OBS"


def test_condicional_con_lista_y_numeros():
    data = frame(CLASE=["MP", "PT", "MP"], HUMEDAD=["12", "20", "15"])
    found = violations(
        "condicional",
        ["CLASE", "HUMEDAD"],
        data,
        si_condicion="en_lista",
        si_valor=["MP"],
        entonces_condicion="<=",
        entonces_valor=14,
    )
    assert [v.row for v in found] == [4]


def test_condicional_vacio():
    data = frame(A=["", "x"], B=["algo", "algo"])
    found = violations("condicional", ["A", "B"], data, si_condicion="vacio", entonces_condicion="vacio")
    assert [v.row for v in found] == [2]


@pytest.mark.parametrize(
    "columns, params",
    [
        (["A"], {"si_condicion": "=", "entonces_condicion": "vacio"}),
        (["A", "B"], {"si_condicion": "parecido", "entonces_condicion": "vacio"}),
        (["A", "B"], {"si_condicion": "="}),
    ],
)
def test_condicional_mal_configurada(columns, params):
    with pytest.raises(InvalidRuleConfigError):
        registry.build(RuleConfig("condicional", columns, params))


def test_comparacion_fecha_analisis_mayor_o_igual_a_muestreo():
    data = frame(ANALISIS=["05/05/2024", "01/05/2024", "", "x"], MUESTREO=["03/05/2024"] * 4)
    found = violations("comparacion", ["ANALISIS", "MUESTREO"], data, operador=">=", tipo="fecha")
    assert [v.row for v in found] == [3]
    assert "mayor o igual que" in found[0].reason


def test_comparacion_numerica():
    data = frame(MIN=["1", "5"], MAX=["3", "2,5"])
    assert [v.row for v in violations("comparacion", ["MIN", "MAX"], data, operador="<", tipo="numero")] == [
        3
    ]


def test_comparacion_de_texto_ignora_mayusculas():
    data = frame(A=["Puembo", "Bucay"], B=["PUEMBO", "Puembo"])
    assert [v.row for v in violations("comparacion", ["A", "B"], data, operador="=", tipo="texto")] == [3]


@pytest.mark.parametrize("params", [{"operador": "~", "tipo": "fecha"}, {"operador": ">", "tipo": "hora"}])
def test_comparacion_mal_configurada(params):
    with pytest.raises(InvalidRuleConfigError):
        registry.build(RuleConfig("comparacion", ["A", "B"], params))


AFLA = AnalysisSpec(1, "AFLATOXINA", "AFLA", "AFLA C/NC")
FUMO = AnalysisSpec(2, "FUMONISINA", "FUMO", "FUMO C/NC")


def test_dictamen_debe_coincidir_con_los_analisis():
    data = frame(
        **{
            "AFLA C/NC": ["C", "NC", "C", "N/A", "C"],
            "FUMO C/NC": ["C", "C", "N/A", "", "NC"],
            "DICTAMEN": ["C", "C", "C", "C", "nc"],
        }
    )
    roles = {"DICTAMEN_FINAL": "DICTAMEN"}
    found = violations("coherencia_dictamen", [], data, RuleContext(analyses=[AFLA, FUMO], roles=roles))
    assert [(v.row, v.correction) for v in found] == [(3, "Escriba NC en el dictamen final")]


def test_dictamen_sin_columna_no_reporta_nada():
    data = frame(**{"AFLA C/NC": ["NC"]})
    assert violations("coherencia_dictamen", [], data, RuleContext(analyses=[AFLA])) == []
