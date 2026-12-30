import json

from sqlalchemy import text
from sqlalchemy.engine import Connection

from app.domain.models import (
    AnalysisSpec,
    CategoryConfig,
    ColumnSpec,
    DataType,
    RuleConfig,
    Severity,
    StructureNotReadyError,
)
from app.repositories.interfaces import ConfigRepository


class SqlConfigRepository(ConfigRepository):
    """Lee la configuración vigente de una categoría desde el esquema config."""

    def __init__(self, connection: Connection):
        self._db = connection

    def category_config(self, category_id: int) -> CategoryConfig:
        structure = self._current("config.estructura_version", "estructura_version_id", category_id)
        if structure is None:
            name = self._category(category_id)[0]
            raise StructureNotReadyError(f"{name} no tiene una estructura vigente.")
        rules = self._current("config.regla_version", "regla_version_id", category_id)
        return self._build(category_id, structure, rules, "WHERE activo = 1")

    def reprocess_config(
        self, category_id: int, structure_version_id: int, rule_version_id: int
    ) -> CategoryConfig:
        return self._build(category_id, structure_version_id, rule_version_id)

    def rule_types(self, category_id: int) -> dict[int, str]:
        rows = self._db.execute(
            text("""
            SELECT r.regla_id, r.tipo FROM config.regla r
            JOIN config.regla_version v ON v.regla_version_id = r.regla_version_id
            WHERE v.categoria_id = :id"""),
            {"id": category_id},
        )
        return {ident: kind for ident, kind in rows}

    def _build(
        self, category_id: int, structure_id: int, rule_version_id: int | None, catalog_filter: str = ""
    ) -> CategoryConfig:
        name, kind = self._category(category_id)
        sheet_name, header_row = self._db.execute(
            text("""
            SELECT nombre_hoja, fila_encabezado FROM config.estructura_version
            WHERE estructura_version_id = :id"""),
            {"id": structure_id},
        ).one()
        return CategoryConfig(
            category_id=category_id,
            name=name,
            structure_version_id=structure_id,
            columns=self._columns(structure_id),
            analyses=self._analyses(category_id),
            rules=self._rules(rule_version_id) if rule_version_id else [],
            rule_version_id=rule_version_id,
            sheet_name=sheet_name,
            header_row=header_row,
            catalogs=self._catalogs(catalog_filter),
            is_indicator=kind == "INDICADOR",
        )

    def _category(self, category_id: int) -> tuple[str, str]:
        return self._db.execute(
            text("SELECT nombre, tipo FROM config.categoria WHERE categoria_id = :id"), {"id": category_id}
        ).one()

    def _current(self, table: str, key: str, category_id: int) -> int | None:
        return self._db.execute(
            text(f"SELECT {key} FROM {table} WHERE categoria_id = :id AND vigente = 1"), {"id": category_id}
        ).scalar_one_or_none()

    def _columns(self, version_id: int) -> list[ColumnSpec]:
        rows = self._db.execute(
            text("""
            SELECT nombre, orden, tipo_dato, obligatoria, rol FROM config.estructura_columna
            WHERE estructura_version_id = :id ORDER BY orden"""),
            {"id": version_id},
        )
        return [ColumnSpec(r[0], r[1], DataType(r[2]), bool(r[3]), r[4]) for r in rows]

    def _analyses(self, category_id: int) -> list[AnalysisSpec]:
        rows = self._db.execute(
            text("""
            SELECT analisis_id, nombre, columna_resultado, columna_cumplimiento FROM config.analisis
            WHERE categoria_id = :id AND activo = 1 ORDER BY analisis_id"""),
            {"id": category_id},
        )
        return [AnalysisSpec(*r) for r in rows]

    def _rules(self, version_id: int) -> list[RuleConfig]:
        rows = self._db.execute(
            text("""
            SELECT regla_id, tipo, columnas, parametros, severidad, mensaje FROM config.regla
            WHERE regla_version_id = :id AND activa = 1 ORDER BY regla_id"""),
            {"id": version_id},
        )
        return [
            RuleConfig(r[1], json.loads(r[2]), json.loads(r[3]), Severity(r[4]), r[5], r[0]) for r in rows
        ]

    def _catalogs(self, where: str) -> dict[str, list[str]]:
        tables = {
            "NEGOCIO": "config.negocio",
            "PLANTA": "config.planta",
            "LINEA": "config.linea",
            "CLASE_MUESTRA": "config.clase_muestra",
        }
        return {
            role: [
                r[0] for r in self._db.execute(text(f"SELECT nombre FROM {table} {where} ORDER BY nombre"))
            ]
            for role, table in tables.items()
        }
