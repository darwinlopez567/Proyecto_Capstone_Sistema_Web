# Inserción masiva por bloques, para que un archivo grande no ocupe toda la memoria.

from collections.abc import Iterable
from itertools import islice

from sqlalchemy import text
from sqlalchemy.engine import Connection

BLOCK = 2000


def insert_many(db: Connection, sql: str, rows: Iterable[dict]) -> None:
    statement, pending = text(sql), iter(rows)
    while block := list(islice(pending, BLOCK)):
        db.execute(statement, block)
