# Arma los servicios del módulo con sus dependencias reales.

from apps.structures.repositories import CatalogAdminRepository, StructureRepository
from core.audit import get_audit_logger

from .catalogs import CatalogService
from .powerbi_service import PowerBIService
from .powerbi_views import PowerBIViews
from .structures import StructureService


def catalog_service() -> CatalogService:
    return CatalogService(CatalogAdminRepository(), get_audit_logger())


def structure_service() -> StructureService:
    return StructureService(StructureRepository(), get_audit_logger(), PowerBIViews())


def powerbi_service() -> PowerBIService:
    return PowerBIService(StructureRepository(), get_audit_logger(), PowerBIViews())
