# Tipos de regla disponibles, para el menú de configuración del administrador.

from fastapi import APIRouter

from app.domain.rules import registry

router = APIRouter(prefix="/reglas", tags=["reglas"])


@router.get("/tipos")
def rule_types() -> dict[str, str]:
    return registry.available()


@router.get("/catalogo")
def rule_catalog() -> list[dict]:
    return registry.catalog()
