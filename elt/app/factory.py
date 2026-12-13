"""Fábrica de la aplicación FastAPI: registra las rutas."""

from fastapi import FastAPI

from app.api.routes import health_router
from app.config import get_settings


def create_app() -> FastAPI:
    app = FastAPI(title=get_settings().app_name)
    app.include_router(health_router)
    return app
