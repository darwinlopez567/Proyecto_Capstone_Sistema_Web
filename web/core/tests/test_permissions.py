from core.permissions import Role, can_access_plant


def test_admin_accede_a_cualquier_planta():
    assert can_access_plant(Role.ADMIN, set(), plant_id=5)


def test_gerente_general_accede_a_cualquier_planta():
    assert can_access_plant(Role.GENERAL_MANAGER, set(), plant_id=5)


def test_usuario_de_planta_solo_accede_a_su_planta():
    assert can_access_plant(Role.PLANT_USER, {1}, plant_id=1)
    assert not can_access_plant(Role.PLANT_USER, {1}, plant_id=2)


def test_gerente_de_planta_no_accede_a_otra_planta():
    assert not can_access_plant(Role.PLANT_MANAGER, {3}, plant_id=4)
