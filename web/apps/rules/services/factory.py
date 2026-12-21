# Arma los servicios del módulo con sus dependencias reales.

from apps.rules.repositories import RuleRepository
from apps.structures.repositories import StructureRepository
from core.audit import get_audit_logger

from .rules import RuleService


def rule_service() -> RuleService:
    return RuleService(RuleRepository(), StructureRepository(), get_audit_logger())
