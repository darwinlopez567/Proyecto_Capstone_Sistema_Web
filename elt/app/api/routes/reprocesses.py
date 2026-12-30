# Reproceso de los datos guardados con otra versión de reglas. El sistema web llama aquí.

from collections.abc import Callable
from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, status

from app.dependencies import get_reprocessor
from app.repositories.interfaces import ReprocessInfo
from app.services.reprocessor import Reprocessor

router = APIRouter(prefix="/reprocesos", tags=["reprocesos"])
Service = Annotated[Reprocessor, Depends(get_reprocessor)]


@router.post("/{reprocess_id}/comparar", status_code=status.HTTP_202_ACCEPTED)
def compare(reprocess_id: int, background: BackgroundTasks, service: Service) -> dict:
    """Compara en segundo plano el resultado guardado con el de las reglas elegidas; no cambia datos."""
    return _start(service.claim_comparison(reprocess_id), service.compare, background)


@router.post("/{reprocess_id}/aplicar", status_code=status.HTTP_202_ACCEPTED)
def apply(reprocess_id: int, background: BackgroundTasks, service: Service) -> dict:
    """Guarda en segundo plano el resultado que ya se comparó."""
    return _start(service.claim_application(reprocess_id), service.apply, background)


def _start(info: ReprocessInfo | None, task: Callable, background: BackgroundTasks) -> dict:
    if info is None:
        raise HTTPException(status.HTTP_409_CONFLICT, "El reproceso no está listo para este paso")
    background.add_task(task, info)
    return {"reproceso_id": info.reprocess_id}
