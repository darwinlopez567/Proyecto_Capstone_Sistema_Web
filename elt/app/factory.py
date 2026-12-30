# Fábrica de la aplicación FastAPI: registra las rutas.

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from sqlalchemy.exc import SQLAlchemyError

from app.api.routes import files_router, health_router, reprocesses_router, rules_router
from app.config import get_settings
from app.dependencies import get_processor, get_reprocessor

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_: FastAPI):
    try:
        get_processor().recover_interrupted()
        get_reprocessor().recover_interrupted()
    except SQLAlchemyError:
        logger.exception("No se pudo revisar si quedaron procesos interrumpidos")
    yield


def create_app() -> FastAPI:
    app = FastAPI(title=get_settings().app_name, lifespan=lifespan)
    for router in (files_router, health_router, reprocesses_router, rules_router):
        app.include_router(router)
    return app
