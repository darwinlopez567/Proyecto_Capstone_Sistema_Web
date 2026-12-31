# Arma las pestañas con sus dependencias reales.

from collections.abc import Mapping

from django.utils import timezone

from apps.indicators.repositories import LoadFactRepository, ResultRepository
from core.audit import get_audit_logger
from core.models import Business, Line
from core.repositories import CatalogRepository
from core.services.settings import SettingsService
from core.system_settings import BASELINE

from .deliveries import DeliveryHistory
from .error_types import ErrorTypes
from .filters import FilterBar, Point
from .impact import ImpactBoard
from .load_history import LoadHistory
from .pathogens import PathogenService
from .process import ProcessBoard
from .result import ResultBoard
from .scope import indicator_scope


def _operation(user, data: Mapping[str, str], with_historic: bool):
    """Lo que comparten Proceso e Impacto: alcance, filtros, cargas y entregas."""
    scope, repository = indicator_scope(user), LoadFactRepository()
    facts = repository.finished(scope)
    deliveries = DeliveryHistory(repository, CatalogRepository()).build(scope, facts, timezone.localdate())
    dated = [*(load for load in facts if with_historic or not load.is_historic), *deliveries]
    filters = FilterBar(data, scope, {Point(item.plant_id, item.month) for item in dated})
    filters.add_dates()
    return scope, repository, filters, LoadHistory(facts), deliveries


def process_board(user, data: Mapping[str, str]) -> ProcessBoard:
    scope, repository, filters, history, deliveries = _operation(user, data, with_historic=True)
    return ProcessBoard(scope, filters, history, deliveries, repository, ErrorTypes())


def impact_board(user, data: Mapping[str, str]) -> ImpactBoard:
    _, _, filters, history, deliveries = _operation(user, data, with_historic=False)
    return ImpactBoard(filters, history, deliveries, BASELINE.current())


def result_board(user, data: Mapping[str, str]) -> ResultBoard:
    scope, repository = indicator_scope(user), ResultRepository()
    filters = FilterBar(data, scope, [Point(*point) for point in repository.points(scope)])
    filters.add_business(dict(Business.objects.values_list("pk", "name")))
    filters.add_line(dict(Line.objects.values_list("pk", "name")))
    filters.add_dates()
    return ResultBoard(scope, filters, repository, data)


def baseline_service() -> SettingsService:
    return SettingsService(BASELINE, get_audit_logger())


def pathogen_service() -> PathogenService:
    return PathogenService(get_audit_logger())
