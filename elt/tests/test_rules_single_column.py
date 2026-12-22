import pandas as pd
import pytest

from app.domain.models import RuleConfig
from app.domain.rules import ROW_NUMBER, InvalidRuleConfigError, RuleContext, registry


def frame(**columns):
    data = pd.DataFrame(columns)
    data[ROW_NUMBER] = range(2, len(data) + 2)
    return data


def rows(rule_type, columns, data, **params):
    rule = registry.build(RuleConfig(rule_type, columns, params))
    return [v.row for v in rule.validar(data)]


def test_tipo_numero_acepta_coma_decimal_e_ignora_vacios():
    data = frame(R=["1,5", " 2 ", "abc", "", None])
    assert rows("tipo_dato", ["R"], data, tipo="NUMERO") == [4]


def test_tipo_entero_rechaza_decimales():
    assert rows("tipo_dato", ["N"], frame(N=["3", "3.5", 4]), tipo="ENTERO") == [3]


def test_tipo_fecha_acepta_formatos_de_excel():
    data = frame(F=["03/05/2024", "2024-05-03", "31/02/2024", "mañana"])
    assert rows("tipo_dato", ["F"], data, tipo="FECHA") == [4, 5]


def test_tipo_texto_rechaza_solo_numeros():
    assert rows("tipo_dato", ["T"], frame(T=["Maíz", "123"]), tipo="TEXTO") == [3]


def test_tipo_desconocido_no_se_puede_configurar():
    with pytest.raises(InvalidRuleConfigError):
        registry.build(RuleConfig("tipo_dato", ["T"], {"tipo": "COLOR"}))


def test_rango_con_minimo_y_maximo():
    data = frame(H=["10", "15,5", "9.99", "20.01", "x"])
    assert rows("rango", ["H"], data, minimo=10, maximo=20) == [4, 5]


def test_rango_solo_con_maximo_explica_el_limite():
    rule = registry.build(RuleConfig("rango", ["H"], {"maximo": 14}))
    violation = rule.validar(frame(H=["15"]))[0]
    assert violation.correction == "El valor debe estar menor o igual a 14"


@pytest.mark.parametrize("params", [{}, {"minimo": 5, "maximo": 1}])
def test_rango_mal_configurado(params):
    with pytest.raises(InvalidRuleConfigError):
        registry.build(RuleConfig("rango", ["H"], params))


def test_formato_fecha():
    assert rows("formato", ["F"], frame(F=["01/12/2024", "12-2024"]), formato="fecha") == [3]


def test_formato_codigo_sap():
    assert rows("formato", ["C"], frame(C=["1002345", "MP-1", "12"]), formato="codigo_sap") == [3, 4]


def test_formato_patron_propio_con_ejemplo():
    rule = registry.build(
        RuleConfig("formato", ["ID"], {"formato": "patron", "patron": r"PU\d{6}", "ejemplo": "PU000001"})
    )
    violations = rule.validar(frame(ID=["PU000001", "PU1"]))
    assert [v.row for v in violations] == [3]
    assert "PU000001" in violations[0].correction


@pytest.mark.parametrize(
    "params", [{"formato": "patron"}, {"formato": "patron", "patron": "("}, {"formato": "otro"}]
)
def test_formato_mal_configurado(params):
    with pytest.raises(InvalidRuleConfigError):
        registry.build(RuleConfig("formato", ["ID"], params))


def test_lista_permitida_sin_distinguir_mayusculas():
    data = frame(CLASE=["MP", "pt", " MP ", "XX"])
    assert rows("lista_permitida", ["CLASE"], data, valores=["MP", "PT"]) == [5]


def test_lista_permitida_distinguiendo_mayusculas():
    data = frame(CLASE=["MP", "mp"])
    assert rows("lista_permitida", ["CLASE"], data, valores=["MP"], distinguir_mayusculas=True) == [3]


def test_lista_permitida_necesita_valores():
    with pytest.raises(InvalidRuleConfigError):
        registry.build(RuleConfig("lista_permitida", ["CLASE"], {"valores": []}))


def test_sin_caracteres_raros_detecta_invisibles_y_espacios_de_mas():
    data = frame(P=["ABA Puembo", "ABA Puembo", " ABA", "ABA  Puembo", "ABA​Puembo", 5])
    rule = registry.build(RuleConfig("sin_caracteres_raros", ["P"]))
    violations = rule.validar(data)
    assert [v.row for v in violations] == [3, 4, 5, 6]
    assert violations[0].correction == "Escriba 'ABA Puembo'"


def test_sin_duplicados_sobre_combinacion_de_columnas():
    data = frame(ID=["M1", "M2", "m1 ", "M1", ""], LOTE=["L1", "L1", "L1", "L2", ""])
    rule = registry.build(RuleConfig("sin_duplicados", ["ID", "LOTE"]))
    violations = rule.validar(data)
    assert [v.row for v in violations] == [4]
    assert "fila 2" in violations[0].reason


def test_una_regla_necesita_al_menos_una_columna():
    with pytest.raises(InvalidRuleConfigError):
        registry.build(RuleConfig("obligatorio", []))


def test_lista_permitida_usa_el_catalogo_segun_el_rol():
    context = RuleContext(
        roles={"PLANTA": "PLANTA", "NEGOCIO": "NEGOCIO"},
        catalogs={"PLANTA": ["ABA Puembo", "ABA Durán"], "NEGOCIO": ["Avícola"]},
    )
    data = frame(PLANTA=["aba puembo", "ABA Durán", "Otra"], NEGOCIO=["Avícola", "ABA Puembo", "asd"])
    rule = registry.build(RuleConfig("lista_permitida", ["PLANTA", "NEGOCIO"], {}), context)
    found = rule.validar(data)
    assert [(v.row, v.column) for v in found] == [(4, "PLANTA"), (3, "NEGOCIO"), (4, "NEGOCIO")]
    assert "no está en el catálogo" in found[0].reason


def test_lista_permitida_sin_rol_sigue_pidiendo_valores():
    context = RuleContext(roles={"PLANTA": "PLANTA"}, catalogs={"PLANTA": ["ABA Puembo"]})
    with pytest.raises(InvalidRuleConfigError):
        registry.build(RuleConfig("lista_permitida", ["PLANTA", "ANALISTA"], {}), context)
