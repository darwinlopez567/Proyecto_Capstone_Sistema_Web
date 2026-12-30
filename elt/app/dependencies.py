# Arma las dependencias del servicio (inyección): motor de BD, reglas y procesador.

from functools import lru_cache

from sqlalchemy.engine import Engine

from app.config import get_settings
from app.domain.rules import registry
from app.domain.validation import ValidationEngine
from app.repositories.sql import SqlUnitOfWork, create_db_engine
from app.services.excel_reader import ExcelReader
from app.services.file_checker import FileChecker
from app.services.load_processor import LoadProcessor
from app.services.reprocessor import Reprocessor


@lru_cache
def get_engine() -> Engine:
    return create_db_engine(get_settings())


@lru_cache
def get_processor() -> LoadProcessor:
    return LoadProcessor(lambda: SqlUnitOfWork(get_engine()), ExcelReader(), ValidationEngine(registry))


@lru_cache
def get_reprocessor() -> Reprocessor:
    return Reprocessor(lambda: SqlUnitOfWork(get_engine()), ValidationEngine(registry))


@lru_cache
def get_file_checker() -> FileChecker:
    return FileChecker(lambda: SqlUnitOfWork(get_engine()), ExcelReader())
