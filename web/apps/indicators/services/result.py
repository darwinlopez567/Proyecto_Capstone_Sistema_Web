# Pestaña Resultado: cuánto cumplen los análisis de laboratorio. Cumplimiento = C / (C + NC).

from collections.abc import Mapping
from dataclasses import dataclass

from apps.indicators.repositories.results import ResultRepository
from apps.structures.models import Analysis
from core.models import Business

from .charts import Card, Chart, compliance_bars, compliance_line, goal_card, number
from .filters import Filter, FilterBar
from .scope import Scope


@dataclass
class ResultBoardData:
    cards: list[Card]
    charts: list[Chart]
    analysis_filters: list[Filter]
    analysis_charts: list[Chart]


def add(tallies) -> tuple[int, int]:
    tallies = list(tallies)
    return sum(good for good, _ in tallies), sum(total for _, total in tallies)


def choose(data: Mapping[str, str], name: str, options: list[tuple[int, str]]) -> int | None:
    return next((pk for pk, _ in options if str(pk) == data.get(name, "")), None)


class ResultBoard:
    def __init__(
        self, scope: Scope, filters: FilterBar, repository: ResultRepository, data: Mapping[str, str]
    ):
        self.scope = scope
        self.filters = filters
        self.repository = repository
        self.data = data
        self.continuous = filters.month is None
        self.results = self._filtered()

    def _filtered(self):
        filters = self.filters
        results = self.repository.visible(self.scope)
        for field in ("plant_id", "business_id", "line_id"):
            if (value := getattr(filters, field)) is not None:
                results = results.filter(**{field: value})
        if filters.year is None and filters.month is None:
            return results
        return results.filter(month__in=filters.months)

    def build(self) -> ResultBoardData:
        by_analysis = self.repository.tally(self.results, "category_id", "analysis_id")
        analyses = {item.pk: item for item in Analysis.objects.filter(pk__in={pk for _, pk in by_analysis})}
        total = add(by_analysis.values())
        cards = [goal_card("Cumplimiento general", total), *self._count_cards(total[1])]
        by_category = {
            category: add(tally for (pk, _), tally in by_analysis.items() if pk == category)
            for category in {pk for pk, _ in by_analysis}
        }
        pathogens = [
            (analyses[pk].name, tally)
            for (_, pk), tally in by_analysis.items()
            if pk in analyses and analyses[pk].is_pathogen
        ]
        charts = [
            compliance_line(
                "Evolución del cumplimiento por año y mes",
                self.repository.tally(self.results, "month"),
                continuous=self.continuous,
            ),
            compliance_bars(
                "Cumplimiento por categoría",
                [(self.scope.categories[pk], tally) for pk, tally in by_category.items()],
            ),
            compliance_bars("Cumplimiento de patógenos", pathogens),
        ]
        names = {pk: item.name for pk, item in analyses.items()}
        return ResultBoardData(cards, charts, *self._analysis_section(by_analysis, names))

    def _count_cards(self, total: int) -> list[Card]:
        titles = ("Muestras analizadas", "Total de datos", "Muestras no conformes")
        if not total:
            return [Card(title) for title in titles]
        samples = self.repository.samples(self.results)
        rejected = self.repository.rejected_samples(self.results)
        notes = ("Filas de los Excel con C o NC", "Resultados C y NC", "Con NC en el dictamen final")
        values = (samples, total, rejected)
        return [Card(*card) for card in zip(titles, map(number, values), notes, strict=True)]

    def _analysis_section(self, by_analysis: dict, names: dict[int, str]) -> tuple[list[Filter], list[Chart]]:
        """Sus dos filtros cambian solo estos gráficos."""
        present = {pk for pk, _ in by_analysis}
        categories = sorted(((pk, self.scope.categories[pk]) for pk in present), key=lambda option: option[1])
        if not categories:
            return [], []
        category_id = choose(self.data, "category", categories) or categories[0][0]
        tallies = {pk: tally for (category, pk), tally in by_analysis.items() if category == category_id}
        options = sorted(((pk, names.get(pk, "Sin nombre")) for pk in tallies), key=lambda option: option[1])
        analysis_id = choose(self.data, "analysis", options)
        category = self.scope.categories[category_id]
        chosen = names[analysis_id] if analysis_id else ""
        results = self.results.filter(category_id=category_id)
        if analysis_id:
            results = results.filter(analysis_id=analysis_id)
        about = chosen or category
        charts = [
            compliance_bars(
                f"Todos los análisis de {category}",
                [(names.get(pk, "Sin nombre"), tally) for pk, tally in tallies.items()],
                highlighted=chosen,
            ),
            compliance_line(
                f"Evolución por año y mes: {about}",
                self.repository.tally(results, "month"),
                continuous=self.continuous,
            ),
        ]
        businesses = dict(Business.objects.values_list("pk", "name")) | {None: "Sin negocio"}
        for field, title, labels in (
            ("business_id", "Por negocio", businesses),
            ("plant_id", "Por planta", self.scope.plants),
        ):
            groups = self.repository.tally(results, field)
            if len(groups) > 1:
                rows = [(labels[pk], tally) for pk, tally in groups.items()]
                charts.append(compliance_bars(f"{title}: {about}", rows))
        filters = [
            Filter("category", "Categoría", categories, category_id, all_label=""),
            Filter("analysis", "Análisis", options, analysis_id),
        ]
        return filters, charts
