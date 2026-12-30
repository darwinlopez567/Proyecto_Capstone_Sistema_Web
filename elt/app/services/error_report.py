# Genera el archivo de errores que se devuelve a la planta.

from io import BytesIO

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill

from app.domain.models import Violation

XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
HEADERS = ["Fila", "Columna", "Valor recibido", "Severidad", "Motivo", "Cómo corregirlo"]
HEADER_FILL = PatternFill("solid", fgColor="D63B3B")


def build_error_report(violations: list[Violation]) -> bytes:
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "Errores"
    sheet.append(HEADERS)
    for cell in sheet[1]:
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = HEADER_FILL
    ordered = sorted(violations, key=lambda v: (v.row or 0, v.column or ""))
    for v in ordered:
        sheet.append([v.row, v.column, v.value, v.severity.value, v.reason, v.correction])
    for column, width in zip("ABCDEF", (8, 35, 25, 14, 55, 35), strict=True):
        sheet.column_dimensions[column].width = width
    buffer = BytesIO()
    workbook.save(buffer)
    return buffer.getvalue()
