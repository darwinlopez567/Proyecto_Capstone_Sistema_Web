# Colores, fuentes y estilos del informe PDF, con la identidad visual del sistema.

from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont

FONTS = Path(__file__).parent / "fonts"

RED = colors.HexColor("#D63B3B")
RED_SOFT = colors.HexColor("#FDEEEE")
PURPLE = colors.HexColor("#8A3A6E")
PURPLE_SOFT = colors.HexColor("#F5EEF3")
TEXT = colors.HexColor("#2B2530")
MUTED = colors.HexColor("#6B6573")
BORDER = colors.HexColor("#E5E2EA")
BG = colors.HexColor("#F5F4F8")
WHITE = colors.white

TONES = {
    "green": (colors.HexColor("#E7F4EC"), colors.HexColor("#1F7A45")),
    "red": (RED_SOFT, colors.HexColor("#B92F2F")),
    "amber": (colors.HexColor("#FDF3DA"), colors.HexColor("#8A5A00")),
    "blue": (colors.HexColor("#EAF1FB"), colors.HexColor("#2F5E9E")),
    "purple": (PURPLE_SOFT, colors.HexColor("#6A2453")),
}


def register_fonts() -> None:
    if "Inter" in pdfmetrics.getRegisteredFontNames():
        return
    for name, file in (
        ("Inter", "Inter-Regular"),
        ("Inter-SemiBold", "Inter-SemiBold"),
        ("Inter-Bold", "Inter-Bold"),
    ):
        pdfmetrics.registerFont(TTFont(name, FONTS / f"{file}.ttf"))


def style(
    name: str, size: float = 9, font: str = "Inter", color=TEXT, leading=None, **extra
) -> ParagraphStyle:
    return ParagraphStyle(
        name, fontName=font, fontSize=size, textColor=color, leading=leading or size * 1.35, **extra
    )


STYLES = {
    "title": style("title", 20, "Inter-Bold", leading=24),
    "subtitle": style("subtitle", 10, color=MUTED),
    "section": style("section", 12, "Inter-Bold", spaceBefore=14, spaceAfter=8),
    "label": style("label", 7.5, "Inter-SemiBold", MUTED),
    "value": style("value", 9.5, "Inter-SemiBold"),
    "cell": style("cell", 8),
    "cell_muted": style("cell_muted", 8, color=MUTED),
    "cell_bold": style("cell_bold", 8, "Inter-SemiBold"),
    "head": style("head", 8, "Inter-SemiBold", WHITE),
    "stat": style("stat", 18, "Inter-Bold", leading=22),
    "stat_label": style("stat_label", 8, color=MUTED),
    "note": style("note", 8, color=MUTED),
}
