# Arma los servicios del módulo con sus dependencias reales.

from apps.rules.repositories import LimitRepository, RuleRepository
from apps.structures.repositories import StructureRepository
from core.audit import get_audit_logger

from .limits import LimitService
from .rules import RuleService


def rule_service() -> RuleService:
    return RuleService(RuleRepository(), StructureRepository(), LimitRepository(), get_audit_logger())


def limit_service() -> LimitService:
    return LimitService(LimitRepository(), get_audit_logger())
