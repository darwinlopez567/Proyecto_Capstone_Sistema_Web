# Pestañas de indicadores: Proceso, Resultado e Impacto (HU-31).

from django.shortcuts import render

from apps.indicators.services.factory import impact_board, process_board, result_board
from core.decorators import module_permission_required
from core.modules import Module

TABS = (("process", "Proceso"), ("result", "Resultado"), ("impact", "Impacto"))
SHARED_FILTERS = ("plant", "year", "month")


def _render(request, tab: str, board, result, **extra):
    query = request.GET.copy()
    for name in set(query) - set(SHARED_FILTERS):
        del query[name]
    context = {
        "tab": tab,
        "tabs": TABS,
        "shared_query": query.urlencode(),
        "filters": board.filters.filters,
        "cards": result.cards,
        "charts": result.charts,
        "is_empty": not board.filters.months,
    }
    return render(request, "indicators/board.html", context | extra)


@module_permission_required(Module.INDICATORS)
def process(request):
    board = process_board(request.user, request.GET)
    return _render(request, "process", board, board.build())


@module_permission_required(Module.INDICATORS)
def result(request):
    board = result_board(request.user, request.GET)
    data = board.build()
    return _render(
        request,
        "result",
        board,
        data,
        analysis_filters=data.analysis_filters,
        analysis_charts=data.analysis_charts,
    )


@module_permission_required(Module.INDICATORS)
def impact(request):
    board = impact_board(request.user, request.GET)
    return _render(request, "impact", board, board.build())
