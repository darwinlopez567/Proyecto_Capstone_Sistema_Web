# Encabezado con el logo, pie de página con numeración y piezas gráficas del informe.

from reportlab.pdfgen import canvas
from reportlab.platypus import Flowable

from .theme import BORDER, MUTED, PURPLE_SOFT, RED, TEXT, WHITE

SYSTEM = "Sistema de Calidad PRONACA"


def draw_logo(pdf, x: float, y: float, size: float = 26) -> None:
    pdf.setFillColor(RED)
    pdf.roundRect(x, y, size, size, size * 0.25, stroke=0, fill=1)
    pdf.setFillColor(WHITE)
    pdf.setFont("Inter-Bold", size * 0.55)
    pdf.drawCentredString(x + size / 2, y + size * 0.3, "P")
    pdf.setFillColor(TEXT)
    pdf.setFont("Inter-Bold", size * 0.52)
    pdf.drawString(x + size + 8, y + size * 0.46, "PRONACA")
    width = pdf.stringWidth("PRONACA", "Inter-Bold", size * 0.52)
    pdf.setFillColor(RED)
    pdf.drawString(x + size + 8 + width, y + size * 0.46, " · Calidad")
    pdf.setFillColor(MUTED)
    pdf.setFont("Inter", size * 0.3)
    pdf.drawString(x + size + 8, y + size * 0.02, "Gestión, validación y monitoreo de datos de Calidad")


class NumberedCanvas(canvas.Canvas):
    """Dibuja encabezado y pie en cada página cuando ya se conoce el total de páginas."""

    report_title = "Informe"
    generated = ""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._pages = []

    def showPage(self):  # noqa: N802 (nombre definido por reportlab)
        self._pages.append(dict(self.__dict__))
        self._startPage()

    def save(self):
        total = len(self._pages)
        for state in self._pages:
            self.__dict__.update(state)
            self._decorate(total)
            super().showPage()
        super().save()

    def _decorate(self, total: int) -> None:
        width, height = self._pagesize
        margin = 36
        draw_logo(self, margin, height - 58)
        self.setFont("Inter-SemiBold", 10)
        self.setFillColor(TEXT)
        self.drawRightString(width - margin, height - 40, self.report_title)
        self.setFont("Inter", 8)
        self.setFillColor(MUTED)
        self.drawRightString(width - margin, height - 53, self.generated)
        self.setStrokeColor(RED)
        self.setLineWidth(2)
        self.line(margin, height - 68, width - margin, height - 68)
        self.setStrokeColor(BORDER)
        self.setLineWidth(0.6)
        self.line(margin, 40, width - margin, 40)
        self.setFont("Inter", 7.5)
        self.drawString(
            margin,
            28,
            f"{SYSTEM} · Documento generado por el sistema. La bitácora no se puede modificar ni borrar.",
        )
        self.drawRightString(width - margin, 28, f"Página {self._pageNumber} de {total}")


class Bar(Flowable):
    """Barra horizontal proporcional, para las tablas de resumen."""

    def __init__(self, ratio: float, width: float = 110, height: float = 7, color=RED):
        super().__init__()
        self.ratio, self.width, self.height, self.color = max(0.0, min(ratio, 1.0)), width, height, color

    def draw(self):
        self.canv.setFillColor(PURPLE_SOFT)
        self.canv.roundRect(0, 0, self.width, self.height, 3, stroke=0, fill=1)
        if self.ratio:
            self.canv.setFillColor(self.color)
            self.canv.roundRect(0, 0, max(self.width * self.ratio, 6), self.height, 3, stroke=0, fill=1)
