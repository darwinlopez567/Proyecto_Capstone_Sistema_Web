# Resultado de la verificación previa del ELT, listo para mostrarse en pantalla.

from dataclasses import dataclass
from datetime import date

from core.infrastructure import EltClient


@dataclass(frozen=True)
class Notice:
    title: str
    detail: str
    items: list[str]


@dataclass(frozen=True)
class LoadCount:
    load_id: int
    plant: str
    start: date | None
    end: date | None
    rows: int


@dataclass(frozen=True)
class PreviewRow:
    number: int
    review: bool
    values: list[str]


@dataclass(frozen=True)
class Verification:
    can_run: bool
    errors: list[Notice]
    warnings: list[Notice]
    total_rows: int
    selected_rows: int
    out_of_range_rows: int
    other_plant_rows: int
    first_date: date | None
    last_date: date | None
    loads: list[LoadCount]
    columns: list[str]
    preview: list[PreviewRow]

    @classmethod
    def from_json(cls, data: dict) -> "Verification":
        return cls(
            can_run=data["puede_ejecutar"],
            errors=[_notice(item) for item in data["errores"]],
            warnings=[_notice(item) for item in data["avisos"]],
            total_rows=data["filas_archivo"],
            selected_rows=data["filas_a_cargar"],
            out_of_range_rows=data["filas_fuera_de_fechas"],
            other_plant_rows=data["filas_otras_plantas"],
            first_date=_date(data["fecha_inicial"]),
            last_date=_date(data["fecha_final"]),
            loads=[
                LoadCount(
                    item["carga_id"], item["planta"], _date(item["inicio"]), _date(item["fin"]), item["filas"]
                )
                for item in data["cargas"]
            ],
            columns=data["vista_previa"]["columnas"],
            preview=[
                PreviewRow(item["numero"], item["revisar"], item["valores"])
                for item in data["vista_previa"]["filas"]
            ],
        )


class VerificationService:
    def __init__(self, elt: EltClient):
        self._elt = elt

    def verify(self, file_id: int) -> Verification:
        return Verification.from_json(self._elt.check_file(file_id))


def _notice(item: dict) -> Notice:
    return Notice(item["titulo"], item["detalle"], item["elementos"])


def _date(value: str | None) -> date | None:
    return date.fromisoformat(value) if value else None
