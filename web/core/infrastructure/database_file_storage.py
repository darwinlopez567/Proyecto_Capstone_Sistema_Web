# Guarda los archivos en crudo.archivo, la misma tabla que lee el servicio ELT.

import hashlib

from core.interfaces import FileStorage, StoredFile
from core.models import FileRecord


class DatabaseFileStorage(FileStorage):
    def save(self, name: str, content: bytes, content_type: str) -> int:
        record = FileRecord.objects.create(
            name=name[-255:],
            content_type=content_type,
            size=len(content),
            sha256=hashlib.sha256(content).hexdigest(),
            content=content,
        )
        return record.pk

    def get(self, file_id: int) -> StoredFile:
        record = FileRecord.objects.get(pk=file_id)
        return StoredFile(record.pk, record.name, bytes(record.content), record.content_type)

    def delete(self, file_id: int) -> None:
        FileRecord.objects.filter(pk=file_id).delete()
