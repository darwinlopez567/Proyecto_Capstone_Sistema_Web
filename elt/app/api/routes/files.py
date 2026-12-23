# Verificación y ejecución del archivo de una carga. El sistema web llama aquí.

from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, status

from app.dependencies import get_file_checker, get_processor
from app.domain.models import StructureNotReadyError
from app.services.file_checker import FileCheck, FileChecker, Notice, PendingFileNotFoundError
from app.services.load_processor import LoadProcessor

router = APIRouter(prefix="/archivos", tags=["archivos"])


@router.get("/{file_id}/verificacion")
def check_file(file_id: int, checker: Annotated[FileChecker, Depends(get_file_checker)]) -> dict:
    """Compara el archivo con la estructura y cuenta las filas que se cargarían; no guarda nada."""
    try:
        return _to_json(checker.check(file_id))
    except PendingFileNotFoundError as error:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "El archivo no tiene cargas pendientes") from error
    except StructureNotReadyError as error:
        return _to_json(FileCheck(errors=[Notice("La categoría no está lista", str(error))]))


@router.post("/{file_id}/procesar", status_code=status.HTTP_202_ACCEPTED)
def process_file(
    file_id: int,
    background: BackgroundTasks,
    processor: Annotated[LoadProcessor, Depends(get_processor)],
) -> dict:
    """Ejecuta en segundo plano las cargas del archivo; responde de inmediato."""
    loads = processor.claim(file_id)
    if not loads:
        raise HTTPException(status.HTTP_409_CONFLICT, "El archivo no tiene cargas por ejecutar")
    background.add_task(processor.process, loads)
    return {"archivo_id": file_id, "cargas": [load.load_id for load in loads]}


def _to_json(check: FileCheck) -> dict:
    return {
        "puede_ejecutar": check.can_run,
        "errores": [_notice(notice) for notice in check.errors],
        "avisos": [_notice(notice) for notice in check.warnings],
        "filas_archivo": check.total_rows,
        "filas_a_cargar": check.selected_rows,
        "filas_fuera_de_fechas": check.out_of_range_rows,
        "filas_otras_plantas": check.other_plant_rows,
        "fecha_inicial": check.first_date,
        "fecha_final": check.last_date,
        "cargas": [
            {
                "carga_id": load.load_id,
                "planta": load.plant,
                "inicio": load.start,
                "fin": load.end,
                "filas": load.rows,
            }
            for load in check.loads
        ],
        "vista_previa": {
            "columnas": check.preview_columns,
            "filas": [
                {"numero": row.number, "revisar": row.review, "valores": row.values} for row in check.preview
            ],
        },
    }


def _notice(notice: Notice) -> dict:
    return {"titulo": notice.title, "detalle": notice.detail, "elementos": notice.items}
