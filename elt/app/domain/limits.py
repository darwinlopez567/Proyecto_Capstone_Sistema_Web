# Tabla de límites por análisis (y opcionalmente por producto) para decidir si un resultado cumple.

from dataclasses import dataclass, field
from datetime import date

from app.domain.values import clean_text, to_number


@dataclass(frozen=True)
class Limit:
    analysis_id: int
    product_code: str | None = None
    minimum: float | None = None
    maximum: float | None = None
    text: str | None = None
    valid_from: date | None = None
    valid_to: date | None = None

    def applies_on(self, day: date | None) -> bool:
        if day is None:
            return self.valid_to is None
        if self.valid_from and day < self.valid_from:
            return False
        return not (self.valid_to and day > self.valid_to)

    def expected(self, result) -> str | None:
        """'C' o 'NC' según el resultado; None si el resultado no se puede evaluar."""
        if self.text is not None:
            return "C" if clean_text(result).casefold() == clean_text(self.text).casefold() else "NC"
        number = to_number(result)
        if number is None:
            return None
        if self.minimum is not None and number < self.minimum:
            return "NC"
        if self.maximum is not None and number > self.maximum:
            return "NC"
        return "C"

    def describe(self) -> str:
        if self.text is not None:
            return f"'{self.text}'"
        if self.minimum is not None and self.maximum is not None:
            return f"entre {self.minimum:g} y {self.maximum:g}"
        if self.maximum is not None:
            return f"máximo {self.maximum:g}"
        return f"mínimo {self.minimum:g}"


@dataclass(frozen=True)
class LimitTable:
    limits: list[Limit] = field(default_factory=list)

    def find(self, analysis_id: int, product_code: str | None, day: date | None) -> Limit | None:
        """Prefiere el límite del producto; si no hay, usa el general del análisis."""
        candidates = [x for x in self.limits if x.analysis_id == analysis_id and x.applies_on(day)]
        product = clean_text(product_code).casefold()
        for limit in candidates:
            if limit.product_code and clean_text(limit.product_code).casefold() == product:
                return limit
        return next((x for x in candidates if not x.product_code), None)
