# Arma los servicios del módulo con sus dependencias reales.

from apps.structures.repositories import CatalogAdminRepository
from core.audit import get_audit_logger

from .catalogs import CatalogService


def catalog_service() -> CatalogService:
    return CatalogService(CatalogAdminRepository(), get_audit_logger())
