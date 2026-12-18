# Informe PDF de la bitácora: datos del informe, resumen e historial detallado.

from dataclasses import dataclass, field
from io import BytesIO
from xml.sax.saxutils import escape

from reportlab.lib.pagesizes import A4, landscape
from reportlab.platypus import KeepTogether, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from .layout import Bar, NumberedCanvas
from .theme import BG, BORDER, PURPLE, RED, STYLES, TONES, register_fonts

PAGE = landscape(A4)
MARGIN = 36


@dataclass
class ReportRow:
    created_at: str
    user: str
    module: str
    action: str
    tone: str
    detail: str
    ip: str


@dataclass
class AuditReport:
    period: str
    filters: list[tuple[str, str]]
    generated_by: str
    generated_at: str
    rows: list[ReportRow]
    stats: list[tuple[str, str]]
    by_module: list[tuple[str, int]] = field(default_factory=list)
    by_action: list[tuple[str, int]] = field(default_factory=list)
    by_user: list[tuple[str, int]] = field(default_factory=list)
    truncated: int = 0


def _p(text, style="cell") -> Paragraph:
    return Paragraph(escape(str(text)).replace("\n", "<br/>"), STYLES[style])


def _info(report: AuditReport) -> Table:
    items = [("Periodo", report.period), *report.filters, ("Generado por", report.generated_by)]
    cells = [[_p(label, "label"), _p(value, "value")] for label, value in items]
    rows = [sum(cells[i : i + 3], []) for i in range(0, len(cells), 3)]
    rows[-1] += [""] * (6 - len(rows[-1]))
    table = Table(rows, colWidths=[70, 170] * 3)
    table.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("BOTTOMPADDING", (0, 0), (-1, -1), 6)]))
    return table


def _stats(report: AuditReport) -> Table:
    cells = [[_p(value, "stat"), _p(label, "stat_label")] for label, value in report.stats]
    width = (PAGE[0] - 2 * MARGIN - 12 * (len(cells) - 1)) / len(cells)
    boxes = []
    for cell in cells:
        box = Table([[cell[0]], [cell[1]]], colWidths=[width])
        box.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, -1), BG),
                    ("LINEBEFORE", (0, 0), (0, -1), 3, RED),
                    ("LEFTPADDING", (0, 0), (-1, -1), 12),
                    ("TOPPADDING", (0, 0), (-1, 0), 10),
                    ("BOTTOMPADDING", (0, -1), (-1, -1), 10),
                ]
            )
        )
        boxes.append(box)
    table = Table([boxes], colWidths=[width + 12] * len(boxes))
    table.setStyle(TableStyle([("LEFTPADDING", (0, 0), (-1, -1), 0), ("RIGHTPADDING", (0, 0), (-1, -1), 12)]))
    return table


def _ranking(title: str, items: list[tuple[str, int]], width: float, color=RED) -> Table:
    top = max((count for _, count in items), default=0)
    rows = [[_p(title, "head"), "", ""]]
    rows += [
        [_p(name), Bar(count / top if top else 0, 80, color=color), _p(count, "cell_bold")]
        for name, count in items
    ]
    if not items:
        rows.append([_p("Sin datos", "cell_muted"), "", ""])
    table = Table(rows, colWidths=[width - 120, 90, 30])
    table.setStyle(
        TableStyle(
            [
                ("SPAN", (0, 0), (-1, 0)),
                ("BACKGROUND", (0, 0), (-1, 0), PURPLE),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("LINEBELOW", (0, 1), (-1, -1), 0.4, BORDER),
                ("ALIGN", (2, 1), (2, -1), "RIGHT"),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    return table


def _summary(report: AuditReport) -> Table:
    width = (PAGE[0] - 2 * MARGIN - 24) / 3
    tables = [
        _ranking("Acciones por módulo", report.by_module, width),
        _ranking("Acciones más frecuentes", report.by_action, width, PURPLE),
        _ranking("Usuarios con más actividad", report.by_user, width),
    ]
    table = Table([tables], colWidths=[width + 12] * 3)
    table.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 0),
                ("RIGHTPADDING", (0, 0), (-1, -1), 12),
            ]
        )
    )
    return table


def _detail(report: AuditReport) -> Table:
    header = [
        _p(text, "head") for text in ("#", "Fecha y hora", "Usuario", "Módulo", "Acción", "Detalle", "IP")
    ]
    rows, styles = [header], []
    for index, row in enumerate(report.rows, start=1):
        background, color = TONES.get(row.tone, TONES["purple"])
        rows.append(
            [
                _p(index, "cell_muted"),
                _p(row.created_at),
                _p(row.user),
                _p(row.module),
                _p(row.action, "cell_bold"),
                _p(row.detail),
                _p(row.ip, "cell_muted"),
            ]
        )
        styles += [
            ("BACKGROUND", (4, index), (4, index), background),
            ("TEXTCOLOR", (4, index), (4, index), color),
        ]
        if index % 2 == 0:
            styles.append(("BACKGROUND", (0, index), (3, index), BG))
            styles.append(("BACKGROUND", (5, index), (6, index), BG))
    table = Table(rows, colWidths=[28, 70, 130, 95, 110, 250, 60], repeatRows=1)
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), RED),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LINEBELOW", (0, 1), (-1, -1), 0.4, BORDER),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                *styles,
            ]
        )
    )
    return table


def build_audit_pdf(report: AuditReport) -> bytes:
    register_fonts()
    buffer = BytesIO()
    document = SimpleDocTemplate(
        buffer,
        pagesize=PAGE,
        leftMargin=MARGIN,
        rightMargin=MARGIN,
        topMargin=84,
        bottomMargin=52,
        title="Informe de bitácora de auditoría",
        author="Sistema de Calidad PRONACA",
    )
    story = [
        Paragraph("Informe de bitácora de auditoría", STYLES["title"]),
        Paragraph(
            "Registro de las acciones realizadas en el sistema por usuario, módulo y fecha.",
            STYLES["subtitle"],
        ),
        Spacer(1, 12),
        _info(report),
        Spacer(1, 10),
        _stats(report),
        Paragraph("Resumen", STYLES["section"]),
        _summary(report),
        Paragraph("Detalle de acciones", STYLES["section"]),
    ]
    if report.rows:
        story.append(_detail(report))
    else:
        story.append(Paragraph("No hay acciones registradas con los filtros seleccionados.", STYLES["note"]))
    if report.truncated:
        note = (
            f"El informe muestra las {len(report.rows)} acciones más recientes; otras {report.truncated} "
            "quedaron fuera. Acote el periodo para verlas."
        )
        story.append(KeepTogether([Spacer(1, 8), Paragraph(note, STYLES["note"])]))

    canvas_class = type(
        "ReportCanvas",
        (NumberedCanvas,),
        {"report_title": "Bitácora de auditoría", "generated": report.generated_at},
    )
    document.build(story, canvasmaker=canvas_class)
    return buffer.getvalue()


__all__ = ["AuditReport", "ReportRow", "build_audit_pdf"]
