# Conteo de resultados que cumplen (C) y no cumplen (NC). Los N/A y los vacíos no cuentan.

from django.db.models import Count, Func, IntegerField, QuerySet, Sum

from apps.indicators.models import Result

Tally = tuple[int, int]  # resultados que cumplen y total de resultados


class Month(Func):
    """AAAAMM a partir de AAAAMMDD. El 100 va escrito para que SQL Server acepte agrupar por él."""

    template = "(%(expressions)s / 100)"
    output_field = IntegerField()


class ResultRepository:
    def visible(self, scope) -> QuerySet[Result]:
        results = Result.objects.filter(is_current=True, category_id__in=scope.category_ids)
        if scope.plant_ids is not None:
            results = results.filter(plant_id__in=scope.plant_ids)
        return results.annotate(month=Month("date_id"))

    def points(self, scope) -> list[tuple]:
        """Combinaciones de planta, mes, negocio y línea que tienen datos."""
        results = self.visible(scope).filter(score__isnull=False).order_by()
        return list(results.values_list("plant_id", "month", "business_id", "line_id").distinct())

    def tally(self, results: QuerySet[Result], *fields: str) -> dict:
        """Cuántos cumplen y cuántos hay en total por cada valor de los campos."""
        groups = results.filter(score__isnull=False).order_by().values_list(*fields)
        rows = groups.annotate(good=Sum("score"), total=Count("id"))
        return {row[0] if len(fields) == 1 else row[:-2]: (row[-2], row[-1]) for row in rows}

    def samples(self, results: QuerySet[Result]) -> int:
        """Una muestra es una fila del Excel, aunque tenga varios análisis."""
        analysed = results.filter(score__isnull=False)
        return analysed.order_by().values("load_id", "row_number").distinct().count()

    def rejected_samples(self, results: QuerySet[Result]) -> int:
        """Muestras con NC en el dictamen final."""
        return self.samples(results.filter(verdict="NC"))
