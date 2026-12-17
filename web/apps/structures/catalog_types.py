# Catálogos que administra el módulo (HU-41): cada tipo indica su modelo,
# su nombre visible y la entidad con la que se guarda en la bitácora.

from dataclasses import dataclass

from core.models import Business, Category, Line, Plant


@dataclass(frozen=True)
class CatalogType:
    slug: str
    model: type
    label: str
    singular: str
    entity: str
    feminine: bool = True

    @property
    def article(self) -> str:
        return "la" if self.feminine else "el"

    @property
    def indefinite(self) -> str:
        return "una" if self.feminine else "un"

    @property
    def new_label(self) -> str:
        return f"{'Nueva' if self.feminine else 'Nuevo'} {self.singular}"


CATALOGS = {
    "plantas": CatalogType("plantas", Plant, "Plantas", "planta", "planta"),
    "negocios": CatalogType("negocios", Business, "Negocios", "negocio", "negocio", feminine=False),
    "categorias": CatalogType("categorias", Category, "Categorías", "categoría", "categoria"),
    "lineas": CatalogType("lineas", Line, "Líneas de producción", "línea", "linea"),
}


def get_catalog(slug: str) -> CatalogType | None:
    return CATALOGS.get(slug)
