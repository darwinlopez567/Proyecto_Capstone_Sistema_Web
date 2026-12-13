import hashlib

from sqlalchemy import text
from sqlalchemy.engine import Connection

from app.repositories.interfaces import FileRepository


class SqlFileRepository(FileRepository):
    """Los archivos se guardan en la base de datos (crudo.archivo), no en disco."""

    def __init__(self, connection: Connection):
        self._db = connection

    def get(self, file_id: int) -> tuple[str, bytes]:
        name, content = self._db.execute(
            text("SELECT nombre, contenido FROM crudo.archivo WHERE archivo_id = :id"), {"id": file_id}
        ).one()
        return name, bytes(content)

    def save(self, name: str, content: bytes, content_type: str) -> int:
        return self._db.execute(
            text("""
            INSERT INTO crudo.archivo (nombre, tipo_contenido, tamano_bytes, hash_sha256, contenido)
            OUTPUT INSERTED.archivo_id
            VALUES (:name, :type, :size, :hash, :content)"""),
            {
                "name": name[:255],
                "type": content_type,
                "size": len(content),
                "hash": hashlib.sha256(content).hexdigest(),
                "content": content,
            },
        ).scalar_one()
