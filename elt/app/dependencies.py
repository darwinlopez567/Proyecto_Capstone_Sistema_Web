"""Arma las dependencias del servicio (inyección): motor de BD, reglas y procesador."""

from functools import lru_cache

from app.config import get_settings
from app.domain.rules import registry
from app.domain.validation import ValidationEngine
from app.repositories.sql import SqlUnitOfWork, create_db_engine
from app.services.excel_reader import ExcelReader
from app.services.load_processor import LoadProcessor


@lru_cache
def get_processor() -> LoadProcessor:
    engine = create_db_engine(get_settings())
    return LoadProcessor(lambda: SqlUnitOfWork(engine), ExcelReader(), ValidationEngine(registry))
