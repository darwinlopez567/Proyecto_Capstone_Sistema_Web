from types import SimpleNamespace

from apps.rules.forms import RuleForm

COLUMNS = ["ID", "Resultado", "C/NC", "Observación"]


def form(data):
    return RuleForm(data, columns=COLUMNS)


def test_single_column_rule_with_params():
    f = form(
        {
            "rule_type": "rango",
            "columns": ["Resultado"],
            "rango__minimo": "0",
            "rango__maximo": "20.5",
            "severity": "ADVERTENCIA",
            "message": " Revise ",
        }
    )
    assert f.is_valid(), f.errors
    assert f.rule_data == {
        "rule_type": "rango",
        "columns": ["Resultado"],
        "params": {"minimo": 0, "maximo": 20.5},
        "severity": "ADVERTENCIA",
        "message": "Revise",
    }


def test_list_param_is_split_by_lines_and_commas():
    f = form(
        {
            "rule_type": "lista_permitida",
            "columns": ["ID"],
            "lista_permitida__valores": "MP\nPT, SP",
            "severity": "ERROR",
        }
    )
    assert f.is_valid(), f.errors
    assert f.rule_data["params"] == {"valores": ["MP", "PT", "SP"]}


def test_pair_rule_uses_column_a_and_b():
    f = form(
        {
            "rule_type": "condicional",
            "column_a": "C/NC",
            "column_b": "Observación",
            "condicional__si_condicion": "en_lista",
            "condicional__si_valor": "NC, N/C",
            "condicional__entonces_condicion": "no_vacio",
            "severity": "ERROR",
        }
    )
    assert f.is_valid(), f.errors
    assert f.rule_data["columns"] == ["C/NC", "Observación"]
    assert f.rule_data["params"]["si_valor"] == ["NC", "N/C"]


def test_pair_rule_needs_both_columns():
    f = form(
        {
            "rule_type": "comparacion",
            "column_a": "ID",
            "comparacion__operador": ">=",
            "comparacion__tipo": "fecha",
            "severity": "ERROR",
        }
    )
    assert not f.is_valid()
    assert "Elija la columna A y la columna B." in f.non_field_errors()


def test_params_of_other_types_are_ignored():
    f = form({"rule_type": "obligatorio", "columns": ["ID"], "rango__maximo": "4", "severity": "ERROR"})
    assert f.is_valid(), f.errors
    assert f.rule_data["params"] == {}


def test_engine_problems_are_shown_as_form_errors():
    f = form({"rule_type": "rango", "columns": ["ID"], "severity": "ERROR"})
    assert not f.is_valid()
    assert "Indique un mínimo, un máximo o ambos." in f.non_field_errors()


def test_initial_values_come_from_the_rule():
    rule = SimpleNamespace(
        rule_type="condicional",
        columns=["C/NC", "Observación"],
        severity="ERROR",
        message="",
        params={"si_condicion": "en_lista", "si_valor": ["NC", "N/C"], "entonces_condicion": "no_vacio"},
    )
    f = RuleForm(columns=COLUMNS, rule=rule)
    assert f.initial["column_a"] == "C/NC"
    assert f.initial["condicional__si_valor"] == "NC, N/C"
    lista = SimpleNamespace(
        rule_type="lista_permitida",
        columns=["ID"],
        severity="ERROR",
        message="",
        params={"valores": ["MP", "PT"]},
    )
    assert RuleForm(columns=COLUMNS, rule=lista).initial["lista_permitida__valores"] == "MP\nPT"
