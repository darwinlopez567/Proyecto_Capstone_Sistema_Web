import json

import pytest

from apps.audit.models import AuditLog
from apps.rules.models import Rule, RuleVersion
from apps.uploads.models import Load

pytestmark = pytest.mark.django_db


def open_draft(client, category):
    client.post(f"/reglas/{category.pk}/editar/")
    return RuleVersion.objects.get(category=category, published_at__isnull=True)


def add_rule(client, category, **data):
    data.setdefault("severity", "ERROR")
    return client.post(f"/reglas/{category.pk}/borrador/nueva/", data)


def test_list_shows_categories(client, admin, category, structure):
    client.force_login(admin)
    content = client.get("/reglas/").content.decode()
    assert "Micotoxinas" in content
    assert "Sin reglas" in content


def test_plant_user_cannot_see_rules(client, user, category):
    client.force_login(user)
    assert client.get("/reglas/").status_code == 403


def test_rules_need_a_current_structure(client, admin, category):
    client.force_login(admin)
    response = client.post(f"/reglas/{category.pk}/editar/", follow=True)
    assert "Publique primero la estructura" in response.content.decode()
    assert not RuleVersion.objects.exists()


def test_full_flow_create_publish_and_history(client, admin, category, structure):
    client.force_login(admin)
    draft = open_draft(client, category)
    assert draft.number == 1
    response = client.get(f"/reglas/{category.pk}/borrador/nueva/")
    assert "AFLATOXINA (ppb)" in response.content.decode()

    add_rule(
        client,
        category,
        rule_type="rango",
        columns=["AFLATOXINA (ppb)"],
        rango__minimo="0",
        rango__maximo="500",
    )
    add_rule(
        client,
        category,
        rule_type="comparacion",
        column_a="F. ANÁLISIS",
        column_b="F. INGRESO muestreo / solicitud",
        comparacion__operador=">=",
        comparacion__tipo="fecha",
        severity="ADVERTENCIA",
        message="La fecha de análisis es anterior al muestreo",
    )
    rules = list(Rule.objects.filter(version=draft))
    assert [r.rule_type for r in rules] == ["rango", "comparacion"]
    assert rules[1].columns == ["F. ANÁLISIS", "F. INGRESO muestreo / solicitud"]
    assert rules[1].severity == "ADVERTENCIA"

    content = client.get(f"/reglas/{category.pk}/borrador/").content.decode()
    assert "Entre 0 y 500" in content
    assert "Las reglas están listas para publicarse." in content

    client.post(f"/reglas/{category.pk}/borrador/publicar/", {"notes": "Primeras reglas"})
    draft.refresh_from_db()
    assert draft.is_current and draft.published_at
    assert draft.notes == "Primeras reglas"
    log = AuditLog.objects.get(action="publicar_reglas")
    assert json.loads(log.new_value)["De advertencia"] == 1

    content = client.get(f"/reglas/{category.pk}/").content.decode()
    assert "Historial de versiones" in content
    assert "«F. ANÁLISIS» mayor o igual que «F. INGRESO muestreo / solicitud»" in content


def test_invalid_rule_is_not_saved(client, admin, category, structure):
    client.force_login(admin)
    open_draft(client, category)
    response = add_rule(client, category, rule_type="rango", columns=["AFLATOXINA (ppb)"])
    assert "Indique un mínimo, un máximo o ambos." in response.content.decode()
    assert not Rule.objects.exists()


def test_edit_toggle_and_delete_in_draft(client, admin, category, structure):
    client.force_login(admin)
    open_draft(client, category)
    add_rule(client, category, rule_type="obligatorio", columns=["Observación"])
    rule = Rule.objects.get()
    response = client.get(f"/reglas/regla/{rule.pk}/editar/")
    assert response.status_code == 200
    client.post(
        f"/reglas/regla/{rule.pk}/editar/",
        {"rule_type": "obligatorio", "columns": ["CÓDIGO SAP"], "severity": "ADVERTENCIA"},
    )
    rule.refresh_from_db()
    assert rule.columns == ["CÓDIGO SAP"] and rule.severity == "ADVERTENCIA"
    client.post(f"/reglas/regla/{rule.pk}/estado/")
    rule.refresh_from_db()
    assert not rule.is_active
    client.post(f"/reglas/regla/{rule.pk}/quitar/")
    assert not Rule.objects.exists()
    actions = set(AuditLog.objects.values_list("action", flat=True))
    assert {"crear_regla", "editar_regla", "desactivar_regla", "eliminar_regla"} <= actions


def test_published_rules_cannot_be_edited(client, admin, category, structure):
    client.force_login(admin)
    open_draft(client, category)
    add_rule(client, category, rule_type="obligatorio", columns=["Observación"])
    client.post(f"/reglas/{category.pk}/borrador/publicar/")
    rule = Rule.objects.get()
    client.post(f"/reglas/regla/{rule.pk}/quitar/")
    client.post(f"/reglas/regla/{rule.pk}/estado/")
    rule.refresh_from_db()
    assert rule.is_active


def test_new_draft_copies_current_rules_and_can_be_discarded(client, admin, category, structure):
    client.force_login(admin)
    open_draft(client, category)
    add_rule(client, category, rule_type="obligatorio", columns=["Observación"])
    client.post(f"/reglas/{category.pk}/borrador/publicar/")
    draft = open_draft(client, category)
    assert draft.number == 2 and draft.rules.count() == 1
    client.post(f"/reglas/{category.pk}/borrador/descartar/")
    assert RuleVersion.objects.count() == 1
    assert RuleVersion.objects.get().is_current


def test_rule_with_removed_column_blocks_publishing(client, admin, category, structure):
    client.force_login(admin)
    open_draft(client, category)
    add_rule(client, category, rule_type="obligatorio", columns=["Observación"])
    structure.columns.filter(name="Observación").delete()
    content = client.get(f"/reglas/{category.pk}/borrador/").content.decode()
    assert "usa columnas que ya no existen: Observación" in content
    client.post(f"/reglas/{category.pk}/borrador/publicar/")
    assert not RuleVersion.objects.filter(published_at__isnull=False).exists()


def test_versions_activate_and_copy(client, admin, category, structure):
    client.force_login(admin)
    for column in ("Observación", "CÓDIGO SAP"):
        open_draft(client, category)
        RuleVersion.objects.get(published_at__isnull=True).rules.all().delete()
        add_rule(client, category, rule_type="obligatorio", columns=[column])
        client.post(f"/reglas/{category.pk}/borrador/publicar/")
    first = RuleVersion.objects.get(number=1)
    Load.objects.create(
        plant_id=1,
        category_id=category.pk,
        period_start="2024-05-01",
        period_end="2024-05-07",
        user_id=admin.pk,
        status="VALIDADA",
        rule_version_id=first.pk,
        created_at="2024-05-08T10:00:00Z",
    )
    content = client.get(f"/reglas/{category.pk}/versiones/1/").content.decode()
    assert "Volver a esta versión" in content
    client.post(f"/reglas/{category.pk}/versiones/1/activar/")
    first.refresh_from_db()
    assert first.is_current
    assert not RuleVersion.objects.get(number=2).is_current
    client.post(f"/reglas/{category.pk}/versiones/2/copiar/")
    draft = RuleVersion.objects.get(published_at__isnull=True)
    assert draft.number == 3 and draft.rules.get().columns == ["CÓDIGO SAP"]
    history = client.get(f"/reglas/{category.pk}/").content.decode()
    assert "v3" in history


def test_limits_tab_and_coherence_rule_removed(client, admin, category, structure):
    client.force_login(admin)
    open_draft(client, category)
    content = client.get(f"/reglas/{category.pk}/borrador/").content.decode()
    assert "Tabla de límites" not in content
    form = client.get(f"/reglas/{category.pk}/borrador/nueva/").content.decode()
    assert "coherencia_cumplimiento" not in form
    assert client.get(f"/reglas/{category.pk}/limites/").status_code == 404


def test_new_rule_form_hides_retired_options_and_offers_new_rule(client, admin, category, structure):
    client.force_login(admin)
    open_draft(client, category)
    form = client.get(f"/reglas/{category.pk}/borrador/nueva/").content.decode()
    assert 'value="valor_cumplimiento"' not in form
    assert 'value="cumplimiento_completo"' in form
    assert 'value="fecha">Fecha dd/mm/aaaa' not in form


def test_allowed_values_show_the_plant_catalog(client, admin, category, structure):
    from apps.structures.models import StructureColumn
    from core.models import Plant

    StructureColumn.objects.create(
        version=structure, name="PLANTA", order=20, data_type="TEXTO", role="PLANTA"
    )
    Plant.objects.create(name="ABA Puembo")
    Plant.objects.create(name="Planta cerrada", is_active=False)
    client.force_login(admin)
    open_draft(client, category)
    form = client.get(f"/reglas/{category.pk}/borrador/nueva/").content.decode()
    assert 'data-catalog-column="PLANTA"' in form
    assert "ABA Puembo" in form and "Planta cerrada" not in form
    add_rule(client, category, rule_type="lista_permitida", columns=["PLANTA"])
    rule = Rule.objects.get(version__category=category)
    assert rule.rule_type == "lista_permitida" and rule.params == {}
