# Construye el planificador y registra las tareas.

import logging

from apscheduler.schedulers.blocking import BlockingScheduler
from django.conf import settings

from core.parameters import get_int_parameter
from scheduler.jobs import clean_original_files, queue_error_files, send_pending_emails


def build_scheduler() -> BlockingScheduler:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    scheduler = BlockingScheduler(timezone=settings.TIME_ZONE)
    scheduler.add_job(
        send_pending_emails,
        "interval",
        seconds=get_int_parameter("intervalo_envio_correos_segundos", 30),
        id="enviar_correos",
        max_instances=1,
        coalesce=True,
    )
    scheduler.add_job(
        queue_error_files,
        "interval",
        minutes=get_int_parameter("minutos_revision_errores", 10),
        id="enviar_archivos_errores",
        max_instances=1,
        coalesce=True,
    )
    scheduler.add_job(
        clean_original_files,
        "interval",
        minutes=get_int_parameter("minutos_limpieza_archivos", 10),
        id="limpiar_originales",
        max_instances=1,
        coalesce=True,
    )
    return scheduler
