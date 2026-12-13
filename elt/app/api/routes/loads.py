"""Rutas de procesamiento de cargas. El sistema web llama aquí después de guardar el archivo."""

from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Depends, status

from app.dependencies import get_processor
from app.services.load_processor import LoadProcessor

router = APIRouter(prefix="/cargas", tags=["cargas"])


@router.post("/{load_id}/procesar", status_code=status.HTTP_202_ACCEPTED)
def process_load(
    load_id: int,
    background: BackgroundTasks,
    processor: Annotated[LoadProcessor, Depends(get_processor)],
) -> dict:
    """Recibe la orden y procesa en segundo plano; responde de inmediato."""
    background.add_task(processor.process, load_id)
    return {"carga_id": load_id, "estado": "PROCESANDO"}
