from sqlalchemy import create_engine
from sqlalchemy.engine import Connection, Engine

from app.config import Settings
from app.repositories.interfaces import UnitOfWork
from app.repositories.sql.audit import SqlAuditRepository
from app.repositories.sql.clean import SqlCleanRepository
from app.repositories.sql.config import SqlConfigRepository
from app.repositories.sql.files import SqlFileRepository
from app.repositories.sql.loads import SqlLoadRepository
from app.repositories.sql.raw import SqlRawRepository
from app.repositories.sql.reprocess import SqlReprocessRepository


def create_db_engine(settings: Settings) -> Engine:
    # fast_executemany acelera la inserción masiva de filas (RNF-04).
    return create_engine(settings.database_url, fast_executemany=True, pool_pre_ping=True)


class SqlUnitOfWork(UnitOfWork):
    """Abre una transacción; al salir confirma o, si hubo error, revierte todo."""

    def __init__(self, engine: Engine):
        self._engine = engine
        self._connection: Connection | None = None

    def __enter__(self) -> "SqlUnitOfWork":
        self._connection = self._engine.connect()
        self._transaction = self._connection.begin()
        db = self._connection
        self.loads, self.files, self.config = (
            SqlLoadRepository(db),
            SqlFileRepository(db),
            SqlConfigRepository(db),
        )
        self.raw, self.clean, self.audit = (
            SqlRawRepository(db),
            SqlCleanRepository(db),
            SqlAuditRepository(db),
        )
        self.reprocess = SqlReprocessRepository(db)
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        try:
            if exc_type is None:
                self._transaction.commit()
            else:
                self._transaction.rollback()
        finally:
            self._connection.close()
