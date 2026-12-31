from datetime import date

from sqlalchemy import bindparam, text
from sqlalchemy.engine import Connection

from app.repositories.interfaces import LoadInfo, LoadRepository, LoadResult
from app.repositories.sql.bulk import run_many

SELECT_LOAD = """
    SELECT c.carga_id, c.planta_id, c.categoria_id, c.archivo_original_id, c.usuario_id, p.nombre,
        c.periodo_inicio, c.periodo_fin
    FROM crudo.carga c JOIN config.planta p ON p.planta_id = c.planta_id"""
# Cargas vigentes de la misma planta y categoría que una carga nueva puede reemplazar.
PREVIOUS = """c.planta_id = :plant AND c.categoria_id = :category AND c.vigente = 1
    AND c.carga_id <> :load AND c.estado IN ('VALIDADA', 'CON_ERRORES')"""


class SqlLoadRepository(LoadRepository):
    def __init__(self, connection: Connection):
        self._db = connection

    def pending_by_file(self, file_id: int) -> list[LoadInfo]:
        return self._by_file(file_id, "PENDIENTE")

    def claim(self, file_id: int) -> list[LoadInfo]:
        # El UPDATE decide quién ejecuta: un segundo clic no encuentra cargas por tomar.
        claimed = self._db.execute(
            text("""
            UPDATE crudo.carga SET estado = 'PROCESANDO', avance = 0, mensaje = 'En espera',
                iniciado_en = SYSUTCDATETIME()
            OUTPUT INSERTED.carga_id
            WHERE archivo_original_id = :file AND estado IN ('PENDIENTE', 'FALLIDA')"""),
            {"file": file_id},
        ).scalars()
        ids = set(claimed)
        return [load for load in self._by_file(file_id, "PROCESANDO") if load.load_id in ids]

    def _by_file(self, file_id: int, status: str) -> list[LoadInfo]:
        rows = self._db.execute(
            text(
                f"{SELECT_LOAD} WHERE c.archivo_original_id = :file AND c.estado = :status "
                "ORDER BY c.carga_id"
            ),
            {"file": file_id, "status": status},
        )
        return [LoadInfo(*row) for row in rows]

    def set_progress(self, load_ids: list[int], percent: int, message: str) -> None:
        self._db.execute(
            text(
                "UPDATE crudo.carga SET avance = :percent, mensaje = :message WHERE carga_id IN :ids"
            ).bindparams(bindparam("ids", expanding=True)),
            {"percent": percent, "message": message, "ids": load_ids},
        )

    def fail_processing(self, message: str) -> None:
        self._db.execute(
            text("UPDATE crudo.carga SET estado = 'FALLIDA', mensaje = :message WHERE estado = 'PROCESANDO'"),
            {"message": message},
        )

    def wait_turn(self) -> None:
        self._db.execute(
            text("""
            EXEC sp_getapplock @Resource = 'guardar_carga', @LockMode = 'Exclusive',
                @LockOwner = 'Transaction'""")
        )

    def replace_previous(self, load: LoadInfo, start: date, end: date) -> int | None:
        params = {
            "plant": load.plant_id,
            "category": load.category_id,
            "load": load.load_id,
            "start": start,
            "end": end,
        }
        replaced = self._db.execute(
            text(f"""
            SELECT MAX(c.carga_id) FROM crudo.carga c JOIN crudo.fila f ON f.carga_id = c.carga_id
            WHERE {PREVIOUS} AND f.vigente = 1 AND f.es_valida = 1
                AND f.fecha_muestreo BETWEEN :start AND :end"""),
            params,
        ).scalar_one()
        # Las filas rechazadas de esas fechas también se retiran: un reproceso podría recuperarlas.
        for facts in ("depurado.hecho_resultado", "depurado.hecho_indicador"):
            self._db.execute(
                text(f"""
                UPDATE r SET vigente = 0
                FROM {facts} r JOIN crudo.fila f
                    ON f.carga_id = r.carga_id AND f.numero_fila = r.numero_fila
                JOIN crudo.carga c ON c.carga_id = f.carga_id
                WHERE {PREVIOUS} AND r.vigente = 1 AND f.fecha_muestreo BETWEEN :start AND :end"""),
                params,
            )
        self._db.execute(
            text(f"""
            UPDATE f SET vigente = 0 FROM crudo.fila f JOIN crudo.carga c ON c.carga_id = f.carga_id
            WHERE {PREVIOUS} AND f.fecha_muestreo BETWEEN :start AND :end"""),
            params,
        )
        self._db.execute(
            text(f"""
            UPDATE c SET vigente = 0 FROM crudo.carga c
            WHERE {PREVIOUS} AND NOT EXISTS (
                SELECT 1 FROM crudo.fila f
                WHERE f.carga_id = c.carga_id AND f.vigente = 1 AND (f.es_valida = 1
                    OR (c.reprocesado_en IS NOT NULL AND f.fecha_muestreo IS NOT NULL)))"""),
            params,
        )
        return replaced

    def finish(self, load_id: int, result: LoadResult) -> None:
        self._db.execute(
            text("""
            UPDATE crudo.carga SET estado = :status, mensaje = :message, avance = 100, vigente = :current,
                total_filas = :total, filas_validas = :valid, filas_rechazadas = :rejected,
                filas_con_advertencia = :warnings, archivo_errores_id = :error_file,
                estructura_version_id = :structure, regla_version_id = :rules,
                reemplaza_carga_id = :replaced, periodo_inicio = COALESCE(:start, periodo_inicio),
                periodo_fin = COALESCE(:end, periodo_fin), procesado_en = SYSUTCDATETIME()
            WHERE carga_id = :id"""),
            {
                "status": result.status,
                "message": result.message,
                "current": result.is_current,
                "total": result.total_rows,
                "valid": result.valid_rows,
                "rejected": result.rejected_rows,
                "warnings": result.warning_rows,
                "error_file": result.error_file_id,
                "structure": result.structure_version_id,
                "rules": result.rule_version_id,
                "replaced": result.replaced_load_id,
                "start": result.period_start,
                "end": result.period_end,
                "id": load_id,
            },
        )

    def update_outcome(self, load_id: int, rule_version_id: int, error_file_id: int | None) -> None:
        # La carga sigue vigente aunque se quede sin filas válidas, para poder reprocesarla otra vez.
        self._db.execute(
            text("""
            UPDATE c SET estado = CASE WHEN n.rechazadas > 0 THEN 'CON_ERRORES' ELSE 'VALIDADA' END,
                filas_validas = n.validas, filas_rechazadas = n.rechazadas,
                filas_con_advertencia = (
                    SELECT COUNT(DISTINCT e.numero_fila) FROM crudo.error_validacion e
                    JOIN crudo.fila f ON f.carga_id = e.carga_id AND f.numero_fila = e.numero_fila
                    WHERE e.carga_id = c.carga_id AND e.severidad = 'ADVERTENCIA' AND f.es_valida = 1),
                archivo_errores_id = :error_file, regla_version_id = :rules,
                reprocesado_en = SYSUTCDATETIME()
            FROM crudo.carga c CROSS APPLY (
                SELECT SUM(CASE WHEN es_valida = 1 THEN 1 ELSE 0 END) AS validas,
                    SUM(CASE WHEN es_valida = 1 THEN 0 ELSE 1 END) AS rechazadas
                FROM crudo.fila WHERE carga_id = c.carga_id) n
            WHERE c.carga_id = :id"""),
            {"error_file": error_file_id, "rules": rule_version_id, "id": load_id},
        )

    def set_rule_version(self, load_ids: list[int], rule_version_id: int) -> None:
        run_many(
            self._db,
            "UPDATE crudo.carga SET regla_version_id = :rules WHERE carga_id = :id",
            ({"rules": rule_version_id, "id": load_id} for load_id in load_ids),
        )
