from io import BytesIO

from openpyxl import Workbook

from app.domain.models import AnalysisSpec, CategoryConfig, ColumnSpec, DataType

HEADERS = [
    "ID Micotoxinas",
    "F. INGRESO muestreo / solicitud",
    "PLANTA",
    "LÍNEA",
    "AFLATOXINA (ppb)",
    "AFLATOXINA C/NC",
    "FUMONISINA (ppm)",
    "FUMONISINA C/NC",
    "Dictamen Final C/NC",
]


def mycotoxin_config(rules=None) -> CategoryConfig:
    columns = [
        ColumnSpec("ID Micotoxinas", 1, DataType.TEXT, True, "ID_MUESTRA"),
        ColumnSpec("F. INGRESO muestreo / solicitud", 2, DataType.DATE, True, "FECHA_MUESTREO"),
        ColumnSpec("PLANTA", 3, DataType.TEXT, True, "PLANTA"),
        ColumnSpec("LÍNEA", 4, DataType.TEXT, False, "LINEA"),
        ColumnSpec("AFLATOXINA (ppb)", 5, DataType.NUMBER),
        ColumnSpec("AFLATOXINA C/NC", 6, DataType.COMPLIANCE),
        ColumnSpec("FUMONISINA (ppm)", 7, DataType.NUMBER),
        ColumnSpec("FUMONISINA C/NC", 8, DataType.COMPLIANCE),
        ColumnSpec("Dictamen Final C/NC", 9, DataType.COMPLIANCE, True, "DICTAMEN_FINAL"),
    ]
    analyses = [
        AnalysisSpec(1, "AFLATOXINA", "AFLATOXINA (ppb)", "AFLATOXINA C/NC"),
        AnalysisSpec(2, "FUMONISINA", "FUMONISINA (ppm)", "FUMONISINA C/NC"),
    ]
    return CategoryConfig(4, "Micotoxinas", 1, columns, analyses, rules or [], rule_version_id=None)


def excel_bytes(rows: list[list], headers: list[str] = HEADERS) -> bytes:
    workbook = Workbook()
    sheet = workbook.active
    sheet.append(headers)
    for row in rows:
        sheet.append(row)
    buffer = BytesIO()
    workbook.save(buffer)
    return buffer.getvalue()


VALID_ROW = ["MT-1", "03/05/2024", "ABA Puembo", "Pellet", "4", "C", "1,2", "cumple", "C"]


def quality_index_config() -> CategoryConfig:
    columns = [
        ColumnSpec("Fecha", 1, DataType.DATE, True, "FECHA_MUESTREO"),
        ColumnSpec("Semana", 2, DataType.NUMBER),
        ColumnSpec("Planta", 3, DataType.TEXT, True, "PLANTA"),
        ColumnSpec("Linea", 4, DataType.TEXT, False, "LINEA"),
        ColumnSpec("API HSD", 5, DataType.NUMBER),
        ColumnSpec("Comentarios", 6, DataType.TEXT),
        ColumnSpec("ICO proceso", 7, DataType.NUMBER),
    ]
    return CategoryConfig(8, "Índices de calidad", 1, columns, [], is_indicator=True)
