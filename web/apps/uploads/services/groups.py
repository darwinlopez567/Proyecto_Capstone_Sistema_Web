# Las cargas de un mismo archivo (una por planta y rango) se muestran como una sola.

from dataclasses import dataclass
from datetime import date

from apps.uploads.models import Load
from apps.uploads.repositories import LoadRepository
from core.models import Category, FileRecord, Plant


@dataclass(frozen=True)
class UploadGroup:
    file: FileRecord
    loads: list[Load]
    plants: str
    category: str
    plant_names: dict[int, str]

    @property
    def load(self) -> Load:
        return self.loads[0]

    @property
    def load_ids(self) -> str:
        return ", ".join(str(load.pk) for load in self.loads)[:50]

    @property
    def plants_text(self) -> str:
        """Nombres de las plantas, acortados cuando son muchas."""
        names = self.plants.split(", ")
        if len(names) <= 4:
            return self.plants
        return f"{', '.join(names[:3])} y {len(names) - 3} plantas más"

    @property
    def period_text(self) -> str:
        loads = sorted(self.loads, key=lambda load: load.period_start or date.min)
        return ", ".join(dict.fromkeys(load.period_text for load in loads))


def group_uploads(repository: LoadRepository, loads: list[Load], group_class=UploadGroup) -> list:
    """Agrupa las cargas por archivo, en el orden en que llegan, y agrega sus nombres."""
    groups: dict[int, list[Load]] = {}
    for load in loads:
        groups.setdefault(load.original_file_id, []).append(load)
    files = repository.files(set(groups))
    plants = dict(Plant.objects.values_list("pk", "name"))
    categories = dict(Category.objects.values_list("pk", "name"))
    return [
        group_class(
            file=files[file_id],
            loads=items,
            plants=", ".join(sorted({plants[load.plant_id] for load in items})),
            category=categories[items[0].category_id],
            plant_names=plants,
        )
        for file_id, items in groups.items()
    ]
