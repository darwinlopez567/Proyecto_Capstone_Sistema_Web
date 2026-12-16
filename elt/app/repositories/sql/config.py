import json

from sqlalchemy import text
from sqlalchemy.engine import Connection

from app.domain.limits import Limit, LimitTable
from app.domain.models import (
    AnalysisSpec,
    CategoryConfig,
    ColumnSpec,
    DataType,
    RuleConfig,
    Severity,
)
from app.repositories.interfaces import ConfigRepository


class SqlConfigRepository(ConfigRepository):
    """Lee la configuración vigente de una categoría desde el esquema config."""

    def __init__(self, connection: Connection):
        self._db = connection

    def category_config(self, category_id: int) -> CategoryConfig:
        name = self._db.execute(
            text("SELECT nombre FROM config.categoria WHERE categoria_id = :id"), {"id": category_id}
        ).scalar_one()
        version = self._db.execute(
            text("""
            SELECT estructura_version_id, nombre_hoja, fila_encabezado FROM config.estructura_version
            WHERE categoria_id = :id AND vigente = 1"""),
            {"id": category_id},
        ).one_or_none()
        if version is None:
            raise ValueError(f"La categoría {name} no tiene una estructura vigente")
        rule_version_id, rules = self._rules(category_id)
        return CategoryConfig(
            category_id=category_id,
            name=name,
            structure_version_id=version[0],
            columns=self._columns(version[0]),
            analyses=self._analyses(category_id),
            rules=rules,
            rule_version_id=rule_version_id,
            sheet_name=version[1],
            header_row=version[2],
            limits=self._limits(category_id),
        )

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

    def _rules(self, category_id: int) -> tuple[int | None, list[RuleConfig]]:
        version_id = self._db.execute(
            text("""
            SELECT regla_version_id FROM config.regla_version
            WHERE categoria_id = :id AND vigente = 1"""),
            {"id": category_id},
        ).scalar_one_or_none()
        if version_id is None:
            return None, []
        rows = self._db.execute(
            text("""
            SELECT regla_id, tipo, columnas, parametros, severidad, mensaje FROM config.regla
            WHERE regla_version_id = :id AND activa = 1 ORDER BY regla_id"""),
            {"id": version_id},
        )
        rules = [
            RuleConfig(r[1], json.loads(r[2]), json.loads(r[3]), Severity(r[4]), r[5], r[0]) for r in rows
        ]
        return version_id, rules

    def _limits(self, category_id: int) -> LimitTable:
        rows = self._db.execute(
            text("""
            SELECT l.analisis_id, p.codigo_sap, l.valor_minimo, l.valor_maximo, l.valor_texto,
                   l.vigente_desde, l.vigente_hasta
            FROM config.limite l
            JOIN config.analisis a ON a.analisis_id = l.analisis_id
            LEFT JOIN config.producto p ON p.producto_id = l.producto_id
            WHERE a.categoria_id = :id"""),
            {"id": category_id},
        )
        return LimitTable([Limit(r[0], r[1], _number(r[2]), _number(r[3]), r[4], r[5], r[6]) for r in rows])


def _number(value) -> float | None:
    return None if value is None else float(value)
