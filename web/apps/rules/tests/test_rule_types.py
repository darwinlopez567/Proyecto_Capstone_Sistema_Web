import pytest

from apps.rules.rule_types import RULE_TYPES, describe_condition, get_type, validate_rule

COLUMNS = ["A", "B", "C"]


def test_catalog_has_the_engine_types():
    codes = {t.code for t in RULE_TYPES}
    assert codes == {
        "obligatorio",
        "tipo_dato",
        "rango",
        "formato",
        "lista_permitida",
        "valor_cumplimiento",
        "sin_caracteres_raros",
        "sin_duplicados",
        "condicional",
        "comparacion",
        "cumplimiento_completo",
        "coherencia_dictamen",
    }
    assert not get_type("valor_cumplimiento").selectable
    assert get_type("condicional").is_cross
    assert not get_type("rango").is_cross


@pytest.mark.parametrize(
    "code, columns, params, error",
    [
        ("desconocido", ["A"], {}, "desconocido"),
        ("obligatorio", [], {}, "al menos una columna"),
        ("obligatorio", ["Z"], {}, "no están en la estructura"),
        ("tipo_dato", ["A"], {}, "Tipo esperado"),
        ("rango", ["A"], {}, "mínimo, un máximo"),
        ("rango", ["A"], {"minimo": 5, "maximo": 1}, "no puede ser mayor"),
        ("formato", ["A"], {"formato": "patron"}, "Escriba el patrón"),
        ("formato", ["A"], {"formato": "patron", "patron": "("}, "no es una expresión"),
        ("comparacion", ["A", "A"], {"operador": ">=", "tipo": "fecha"}, "dos columnas distintas"),
        ("condicional", ["A", "B"], {"si_condicion": "=", "entonces_condicion": "no_vacio"}, "valor"),
    ],
)
def test_validate_rule_reports_problems(code, columns, params, error):
    errors = validate_rule(code, columns, params, COLUMNS)
    assert any(error in e for e in errors), errors


def test_validate_rule_accepts_good_rules():
    assert validate_rule("rango", ["A"], {"maximo": 20}, COLUMNS) == []
    assert validate_rule("coherencia_dictamen", [], {}, COLUMNS) == []
    params = {"si_condicion": "=", "si_valor": "NC", "entonces_condicion": "no_vacio"}
    assert validate_rule("condicional", ["A", "B"], params, COLUMNS) == []


def test_describe_condition_in_plain_spanish():
    assert describe_condition("rango", ["A"], {"minimo": 0, "maximo": 500}) == "Entre 0 y 500"
    assert describe_condition("rango", ["A"], {"maximo": 14}) == "Máximo 14"
    assert describe_condition("tipo_dato", ["A"], {"tipo": "NUMERO"}) == "Debe ser número"
    assert describe_condition("lista_permitida", ["A"], {"valores": ["MP", "PT"]}) == "Uno de: MP, PT"
    conditional = {"si_condicion": "=", "si_valor": "NC", "entonces_condicion": "no_vacio"}
    assert (
        describe_condition("condicional", ["A", "B"], conditional) == "Si «A» es igual a NC, «B» tiene valor"
    )
    assert describe_condition("comparacion", ["A", "B"], {"operador": ">="}) == "«A» mayor o igual que «B»"
    assert describe_condition("sin_duplicados", ["A", "B"], {}) == "Sin filas repetidas en A + B"
    assert describe_condition("formato", ["A"], {"formato": "patron", "patron": "X\\d"}) == "Patrón X\\d"
    assert describe_condition("otro", [], {}) == "otro"


def test_allowed_values_use_the_catalog_for_catalog_columns():
    catalogs = {"A": {"label": "Plantas", "values": ["ABA Puembo"]}}
    assert validate_rule("lista_permitida", ["A"], {}, COLUMNS, catalogs) == []
    errors = validate_rule("lista_permitida", ["A", "B"], {}, COLUMNS, catalogs)
    assert errors == ["Escriba los valores permitidos de: B."]
    assert describe_condition("lista_permitida", ["A"], {}) == "Según el catálogo"
