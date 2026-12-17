# Arma los servicios del módulo con sus dependencias reales.

from apps.structures.repositories import CatalogAdminRepository, StructureRepository
from core.audit import get_audit_logger

from .catalogs import CatalogService
from .structures import StructureService


def catalog_service() -> CatalogService:
    return CatalogService(CatalogAdminRepository(), get_audit_logger())


def structure_service() -> StructureService:
    return StructureService(StructureRepository(), get_audit_logger())
