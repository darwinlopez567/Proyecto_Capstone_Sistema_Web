from datetime import date

from apps.history.models import ReopeningRequest


class OpenWindowRepository:
    def current(self, today: date) -> list[tuple[int, int, date, date, date]]:
        """Reaperturas aprobadas que todavía reciben datos: planta, categoría, inicio, fin y último día."""
        requests = ReopeningRequest.objects.filter(
            status=ReopeningRequest.Status.APPROVED, open_until__gte=today
        )
        fields = ("plant_id", "category_id", "period_start", "period_end", "open_until")
        return list(requests.order_by("period_start").values_list(*fields))
