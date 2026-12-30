from dataclasses import replace

from app.repositories.interfaces import (
    AuditRepository,
    CleanRepository,
    ConfigRepository,
    FileRepository,
    LoadInfo,
    LoadRepository,
    RawRepository,
    ReprocessInfo,
    ReprocessRepository,
    StoredLoad,
    StoredRow,
    UnitOfWork,
)

WRITTEN = ("rows", "violations", "records", "replaced", "audit", "retired", "outcomes")


class MemoryStore:
    def __init__(self, config, file_content: bytes):
        self.config = config
        self.files = {1: ("Micotoxinas.xlsx", file_content)}
        self.loads = {
            10: LoadInfo(10, plant_id=22, category_id=4, file_id=1, user_id=7, plant_name="ABA Puembo")
        }
        self.status, self.result, self.rows, self.violations = {}, {}, [], []
        self.records, self.audit, self.progress, self.replaced = [], [], [], []
        self.fail_on_clean = False
        self.retired, self.outcomes = [], []
        self.reprocess_status, self.compared, self.problems, self.old_types = "PENDIENTE", {}, {}, {}


class FakeLoads(LoadRepository):
    def __init__(self, store):
        self.s = store

    def pending_by_file(self, file_id):
        return [load for load in self.s.loads.values() if load.file_id == file_id]

    def claim(self, file_id):
        return [load for load in self.pending_by_file(file_id) if load.load_id not in self.s.status]

    def set_progress(self, load_ids, percent, message):
        self.s.progress.append((tuple(load_ids), percent))

    def fail_processing(self, message):
        self.s.status.update({key: ("FALLIDA", message) for key, value in self.s.status.items() if not value})

    def wait_turn(self):
        pass

    def replace_previous(self, load, start, end):
        self.s.replaced.append((load.load_id, start, end))
        return 5

    def finish(self, load_id, result):
        self.s.status[load_id] = (result.status, result.message)
        self.s.result[load_id] = result

    def update_outcome(self, load_id, rule_version_id, error_file_id):
        self.s.outcomes.append((load_id, rule_version_id, error_file_id))

    def set_rule_version(self, load_ids, rule_version_id):
        self.s.outcomes.extend((load_id, rule_version_id, None) for load_id in load_ids)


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

    def reprocess_config(self, category_id, structure_version_id, rule_version_id):
        return self.s.config

    def rule_types(self, category_id):
        return self.s.old_types


class FakeRaw(RawRepository):
    def __init__(self, store):
        self.s = store

    def save_rows(self, load_id, rows):
        self.s.rows.extend(rows)

    def save_violations(self, load_id, violations):
        self.s.violations.extend(violations)

    def rows(self, load_id):
        return [StoredRow(r.number, r.data, r.is_valid, True) for r in self.s.rows]

    def current_rows(self, load_id):
        return {r.number: r.is_valid for r in self.s.rows}

    def violations(self, load_id):
        return list(self.s.violations)

    def replace_violations(self, load_id, violations):
        self.s.violations = list(violations)

    def set_valid(self, load_id, rows, is_valid):
        self.s.rows = [replace(r, is_valid=is_valid) if r.number in rows else r for r in self.s.rows]


class FakeClean(CleanRepository):
    def __init__(self, store):
        self.s = store

    def save(self, load, data):
        if self.s.fail_on_clean:
            raise RuntimeError("fallo simulado al escribir en depurado")
        self.s.records.extend(data.results or data.indexes)

    def retire(self, load_id, rows):
        self.s.retired.extend(rows)
        self.s.records = [r for r in self.s.records if r.row not in rows]


class FakeReprocess(ReprocessRepository):
    def __init__(self, store):
        self.s = store

    def claim(self, reprocess_id, status, next_status):
        if self.s.reprocess_status != status:
            return None
        self.s.reprocess_status = next_status
        return ReprocessInfo(reprocess_id, 4, 2, 7)

    def current_loads(self, category_id):
        return [StoredLoad(load, 1, "Micotoxinas.xlsx") for load in self.s.loads.values()]

    def compared_loads(self, reprocess_id):
        return self.current_loads(4)

    def save_load(self, reprocess_id, load_id, result):
        self.s.compared[load_id] = result

    def save_problems(self, reprocess_id, problems):
        self.s.problems = problems

    def row_count(self, reprocess_id, load_id):
        return self.s.compared[load_id].rows

    def changes(self, reprocess_id, load_id):
        return self.s.compared[load_id].changes

    def set_progress(self, reprocess_id, percent, message):
        self.s.progress.append((reprocess_id, percent))

    def finish(self, reprocess_id, status, message=None):
        self.s.reprocess_status, self.s.reprocess_message = status, message

    def fail_running(self, message):
        self.s.reprocess_status = "FALLIDO"


class FakeAudit(AuditRepository):
    def __init__(self, store):
        self.s = store

    def log(self, user_id, action, entity_id, new_value, module="carga", entity="carga"):
        self.s.audit.append((action, new_value))


class FakeUnitOfWork(UnitOfWork):
    """Simula la transacción: si hay error, descarta lo escrito en crudo y depurado."""

    def __init__(self, store):
        self.store = store
        self.loads, self.files, self.config = FakeLoads(store), FakeFiles(store), FakeConfig(store)
        self.raw, self.clean, self.audit = FakeRaw(store), FakeClean(store), FakeAudit(store)
        self.reprocess = FakeReprocess(store)

    def __enter__(self):
        self._snapshot = [list(getattr(self.store, name)) for name in WRITTEN]
        return self

    def __exit__(self, exc_type, exc, tb):
        if exc_type is not None:
            for name, value in zip(WRITTEN, self._snapshot, strict=True):
                setattr(self.store, name, value)
