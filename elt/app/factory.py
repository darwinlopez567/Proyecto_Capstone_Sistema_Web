# Fábrica de la aplicación FastAPI: registra las rutas.

from fastapi import FastAPI

from app.api.routes import files_router, health_router, loads_router, rules_router
from app.config import get_settings


def create_app() -> FastAPI:
    app = FastAPI(title=get_settings().app_name)
    for router in (files_router, health_router, loads_router, rules_router):
        app.include_router(router)
    return app
