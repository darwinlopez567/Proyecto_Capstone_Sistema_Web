# Cómo se toma y se restaura la instantánea de cada tipo de elemento.

from django.db import transaction


class RevertError(Exception):
    """No se puede revertir; el mensaje se muestra al administrador."""


def _yes_no(value) -> str:
    return "Sí" if value else "No"


def _names(model, ids) -> str:
    names = model.objects.filter(pk__in=ids or []).order_by("name").values_list("name", flat=True)
    return ", ".join(names) or "Ninguna"


class Kind:
    label = ""

    def capture(self, pk) -> dict | None:
        """Estado actual; None si el elemento ya no existe."""
        raise NotImplementedError

    def restore(self, pk, data: dict) -> None:
        raise NotImplementedError

    def undo_create(self, pk) -> None:
        """Lo que se hace al revertir una creación: desactivar, nunca borrar."""
        raise RevertError("Este elemento no se puede retirar.")

    def describe(self, data: dict | None) -> dict:
        raise NotImplementedError

    def title(self, pk) -> str:
        return f"{self.label} #{pk}"


class UserKind(Kind):
    label = "Usuario"

    def _model(self):
        from django.contrib.auth import get_user_model

        return get_user_model()

    def capture(self, pk):
        user = self._model().objects.filter(pk=pk).first()
        if user is None:
            return None
        permissions = {row.module: sorted(row.actions()) for row in user.module_permissions.all()}
        return {
            "first_name": user.first_name,
            "last_name": user.last_name,
            "email": user.email,
            "role": user.role,
            "is_active": user.is_active,
            "plants": sorted(user.plants.values_list("pk", flat=True)),
            "categories": sorted(user.categories.values_list("pk", flat=True)),
            "permissions": dict(sorted(permissions.items())),
        }

    def _check_admins(self, user, role: str, active: bool) -> None:
        from core.permissions import Role

        if user.role != Role.ADMIN or (role == Role.ADMIN and active):
            return
        others = self._model().objects.filter(role=Role.ADMIN, is_active=True).exclude(pk=user.pk)
        if not others.exists():
            raise RevertError("Debe quedar al menos un administrador activo en el sistema.")

    @transaction.atomic
    def restore(self, pk, data):
        from apps.users.repositories import UserRepository

        user = self._model().objects.get(pk=pk)
        self._check_admins(user, data["role"], data["is_active"])
        if (
            data["email"] != user.email
            and self._model().objects.filter(email=data["email"]).exclude(pk=pk).exists()
        ):
            raise RevertError(f"El correo {data['email']} ya lo usa otro usuario.")
        for field in ("first_name", "last_name", "email", "role", "is_active"):
            setattr(user, field, data[field])
        user.save(update_fields=["first_name", "last_name", "email", "role", "is_active"])
        repository = UserRepository()
        repository.set_scope(user, data["plants"], data["categories"])
        repository.set_permissions(user, {m: set(a) for m, a in data["permissions"].items()})

    def undo_create(self, pk):
        user = self._model().objects.get(pk=pk)
        self._check_admins(user, user.role, False)
        user.is_active = False
        user.save(update_fields=["is_active"])

    def describe(self, data):
        if data is None:
            return {"Usuario": "No existía"}
        from core.models import Category, Plant
        from core.module_permissions import describe as describe_permissions
        from core.permissions import Role

        text = {
            "Nombres": data["first_name"],
            "Apellidos": data["last_name"],
            "Correo": data["email"],
            "Rol": Role(data["role"]).label if data["role"] in Role.values else data["role"],
            "Activo": _yes_no(data["is_active"]),
            "Plantas": _names(Plant, data["plants"]),
            "Categorías": _names(Category, data["categories"]),
        }
        if data["permissions"]:
            text |= describe_permissions({m: set(a) for m, a in data["permissions"].items()})
        else:
            text["Permisos"] = "Los del rol"
        return text

    def title(self, pk):
        user = self._model().objects.filter(pk=pk).first()
        return f"Usuario {user.email}" if user else super().title(pk)


class CatalogKind(Kind):
    def __init__(self, model_name: str, label: str):
        self.model_name = model_name
        self.label = label

    def _model(self):
        from core import models

        return getattr(models, self.model_name)

    def _fields(self) -> list[str]:
        fields = ["name", "is_active"]
        if self.model_name == "Category":
            fields += ["kind", "frequency", "deadline_day"]
        return fields

    def capture(self, pk):
        item = self._model().objects.filter(pk=pk).first()
        if item is None:
            return None
        data = {field: getattr(item, field) for field in self._fields()}
        if self.model_name == "Plant":
            from core.models import PlantCategory

            ids = PlantCategory.objects.filter(plant=item).values_list("category_id", flat=True)
            data["categories"] = sorted(ids)
        return data

    @transaction.atomic
    def restore(self, pk, data):
        model = self._model()
        if model.objects.filter(name=data["name"]).exclude(pk=pk).exists():
            raise RevertError(f"Ya existe otro elemento llamado «{data['name']}».")
        item = model.objects.get(pk=pk)
        for field in self._fields():
            setattr(item, field, data[field])
        item.save(update_fields=self._fields())
        if self.model_name == "Plant":
            from core.repositories import CatalogRepository

            CatalogRepository().set_plant_categories(item, data.get("categories", []))

    def undo_create(self, pk):
        item = self._model().objects.get(pk=pk)
        item.is_active = False
        item.save(update_fields=["is_active"])

    def describe(self, data):
        if data is None:
            return {self.label: "No existía"}
        text = {"Nombre": data["name"], "Activo": _yes_no(data["is_active"])}
        if self.model_name == "Category":
            from core.models import Category

            text["Tipo"] = Category.Kind(data["kind"]).label if data["kind"] else "—"
            text["Frecuencia"] = Category.Frequency(data["frequency"]).label if data["frequency"] else "—"
            day = data["deadline_day"]
            text["Día límite"] = Category.Weekday(day).label if day else "Sin día fijo"
        if self.model_name == "Plant":
            from core.models import Category

            text["Categorías"] = _names(Category, data.get("categories"))
        return text

    def title(self, pk):
        item = self._model().objects.filter(pk=pk).first()
        return f"{self.label} {item.name}" if item else super().title(pk)


class VersionKind(Kind):
    """Versión vigente de la estructura o de las reglas de una categoría (pk = categoría)."""

    def __init__(self, which: str):
        self.which = which
        self.label = "Estructura" if which == "estructura" else "Reglas"

    def _repository(self):
        if self.which == "estructura":
            from apps.structures.repositories import StructureRepository

            return StructureRepository()
        from apps.rules.repositories import RuleRepository

        return RuleRepository()

    def _version_model(self):
        if self.which == "estructura":
            from apps.structures.models import StructureVersion

            return StructureVersion
        from apps.rules.models import RuleVersion

        return RuleVersion

    def capture(self, pk):
        current = self._repository().current_version(pk)
        return {"vigente": current.pk if current else None}

    @transaction.atomic
    def restore(self, pk, data):
        repository = self._repository()
        if data["vigente"] is None:
            repository.deactivate(pk)
        else:
            version = self._version_model().objects.filter(pk=data["vigente"], category_id=pk).first()
            if version is None:
                raise RevertError("La versión anterior ya no existe.")
            repository.activate(version)
        if self.which == "estructura":
            from apps.structures.services.powerbi_views import PowerBIViews
            from core.models import Category

            PowerBIViews().refresh(Category.objects.get(pk=pk))

    def describe(self, data):
        version = None
        if data and data["vigente"]:
            version = self._version_model().objects.filter(pk=data["vigente"]).first()
        if version is None:
            return {"Versión vigente": "Ninguna"}
        return {"Versión vigente": f"v{version.number}"}

    def title(self, pk):
        from core.models import Category

        category = Category.objects.filter(pk=pk).first()
        return f"{self.label} de {category.name}" if category else super().title(pk)


class ScheduleKind(Kind):
    """Calendario de entregas de una categoría: regla general y plantas (pk = categoría)."""

    label = "Calendario de entregas"

    def _repository(self):
        from apps.monitoring.repositories import ScheduleRepository

        return ScheduleRepository()

    def capture(self, pk):
        schedule = self._repository().get(pk)
        if schedule is None:
            return None
        plants = {str(plant_id): rule and rule.fields() for plant_id, rule in schedule.plants.items()}
        return {"general": schedule.general.fields(), "plants": plants}

    def restore(self, pk, data):
        self._repository().save(pk, self._schedule(data))

    def _schedule(self, data):
        from apps.monitoring.repositories import Schedule
        from core.delivery_rules import DeliveryRule

        plants = {int(pk): rule and DeliveryRule.load(rule) for pk, rule in data["plants"].items()}
        return Schedule(DeliveryRule.load(data["general"]), plants)

    def describe(self, data):
        from core.models import Plant

        return self._schedule(data).describe(dict(Plant.objects.values_list("id", "name")))

    def title(self, pk):
        from core.models import Category

        category = Category.objects.filter(pk=pk).first()
        return f"{self.label} de {category.name}" if category else super().title(pk)


class SettingsKind(Kind):
    """Parámetros de una pantalla de configuración (pk = grupo)."""

    label = "Configuración"

    def _group(self, pk):
        from core.system_settings import GROUPS

        return GROUPS[pk]

    def capture(self, pk):
        return self._group(pk).current()

    def restore(self, pk, data):
        from core.parameters import save_parameters

        save_parameters(data)

    def describe(self, data):
        from core.system_settings import GROUPS

        group = next(group for group in GROUPS.values() if group.settings.keys() >= data.keys())
        return group.describe(data)

    def title(self, pk):
        return self._group(pk).title


class PathogensKind(Kind):
    """Análisis marcados como patógenos."""

    label = "Análisis de patógenos"

    def _model(self):
        from apps.structures.models import Analysis

        return Analysis

    def capture(self, pk):
        marked = self._model().objects.filter(is_pathogen=True)
        return {"analisis": sorted(marked.values_list("pk", flat=True))}

    @transaction.atomic
    def restore(self, pk, data):
        analyses = self._model().objects
        analyses.exclude(pk__in=data["analisis"]).filter(is_pathogen=True).update(is_pathogen=False)
        analyses.filter(pk__in=data["analisis"]).update(is_pathogen=True)

    def describe(self, data):
        return {self.label: _names(self._model(), data["analisis"])}

    def title(self, pk):
        return self.label


KINDS: dict[str, Kind] = {
    "usuario": UserKind(),
    "planta": CatalogKind("Plant", "Planta"),
    "negocio": CatalogKind("Business", "Negocio"),
    "categoria": CatalogKind("Category", "Categoría"),
    "linea": CatalogKind("Line", "Línea"),
    "estructura": VersionKind("estructura"),
    "reglas": VersionKind("reglas"),
    "entregas": ScheduleKind(),
    "configuracion": SettingsKind(),
    "patogenos": PathogensKind(),
}
