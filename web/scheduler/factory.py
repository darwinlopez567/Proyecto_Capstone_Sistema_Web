"""Construye el planificador y registra las tareas."""

import logging

from apscheduler.schedulers.blocking import BlockingScheduler

logger = logging.getLogger(__name__)


def heartbeat() -> None:
    """Tarea mínima que confirma que el servicio sigue vivo."""
    logger.info("Servicio de tareas programadas activo")


def build_scheduler() -> BlockingScheduler:
    logging.basicConfig(level=logging.INFO)
    scheduler = BlockingScheduler(timezone="America/Guayaquil")
    scheduler.add_job(heartbeat, "interval", minutes=5, id="heartbeat")
    return scheduler
