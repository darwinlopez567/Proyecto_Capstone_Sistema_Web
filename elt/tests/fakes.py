from app.repositories.interfaces import (
    AuditRepository,
    CleanRepository,
    ConfigRepository,
    FileRepository,
    LoadInfo,
    LoadRepository,
    RawRepository,
    UnitOfWork,
)


class MemoryStore:
    def __init__(self, config, file_content: bytes):
        self.config = config
        self.files = {1: ("Micotoxinas.xlsx", file_content)}
        self.loads = {10: LoadInfo(10, plant_id=22, category_id=4, file_id=1, user_id=7)}
        self.status, self.result, self.rows, self.violations = {}, {}, [], []
        self.valid_rows, self.records, self.audit = set(), [], []
        self.fail_on_clean = False


class FakeLoads(LoadRepository):
    def __init__(self, store):
        self.s = store

    def get(self, load_id):
        return self.s.loads[load_id]

    def pending_by_file(self, file_id):
        return [load for load in self.s.loads.values() if load.file_id == file_id]

    def set_status(self, load_id, status, message=None):
        self.s.status[load_id] = (status, message)

    def finish(self, load_id, result):
        self.s.status[load_id] = (result.status, result.message)
        self.s.result[load_id] = result


class FakeFiles(FileRepository):
    def __init__(self, store):
        self.s = store

    def get(self, file_id):
        return self.s.files[file_id]

    def save(self, name, content, content_type):
        new_id = max(self.s.files) + 1
        self.s.files[new_id] = (name, content)
        return new_id


class FakeConfig(ConfigRepository):
    def __init__(self, store):
        self.s = store

    def category_config(self, category_id):
        return self.s.config


class FakeRaw(RawRepository):
    def __init__(self, store):
        self.s = store

    def save_rows(self, load_id, rows):
        self.s.rows.extend(rows)

    def mark_valid_rows(self, load_id, valid_rows):
        self.s.valid_rows = set(valid_rows)

    def save_violations(self, load_id, violations):
        self.s.violations.extend(violations)


class FakeClean(CleanRepository):
    def __init__(self, store):
        self.s = store

    def save_records(self, load, records):
        if self.s.fail_on_clean:
            raise RuntimeError("fallo simulado al escribir en depurado")
        self.s.records.extend(records)


class FakeAudit(AuditRepository):
    def __init__(self, store):
        self.s = store

    def log(self, user_id, action, entity_id, new_value):
        self.s.audit.append((action, new_value))


class FakeUnitOfWork(UnitOfWork):
    """Simula la transacción: si hay error, descarta lo escrito en crudo y depurado."""

    def __init__(self, store):
        self.store = store
        self.loads, self.files, self.config = FakeLoads(store), FakeFiles(store), FakeConfig(store)
        self.raw, self.clean, self.audit = FakeRaw(store), FakeClean(store), FakeAudit(store)

    def __enter__(self):
        self._snapshot = (list(self.store.rows), list(self.store.violations), list(self.store.records))
        return self

    def __exit__(self, exc_type, exc, tb):
        if exc_type is not None:
            self.store.rows, self.store.violations, self.store.records = self._snapshot
