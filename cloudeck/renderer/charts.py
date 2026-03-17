"""Chart factory functions for all six chart types used in CloudDeck reports."""
from __future__ import annotations

from pptx.chart.data import CategoryChartData, ChartData
from pptx.enum.chart import XL_CHART_TYPE
from pptx.util import Emu

from cloudeck.renderer.theme import CHART_PALETTE, PRIMARY, NEUTRAL


def _apply_series_colors(chart) -> None:  # type: ignore[no-untyped-def]
    """Apply palette colors to chart series."""
    for idx, series in enumerate(chart.series):
        color = CHART_PALETTE[idx % len(CHART_PALETTE)]
        series.format.fill.solid()
        series.format.fill.fore_color.rgb = color


def add_donut_chart(slide, x: int, y: int, cx: int, cy: int,
                    categories: list[str], values: list[float],
                    colors: list | None = None):
    """Add a donut chart to slide."""
    chart_data = CategoryChartData()
    chart_data.categories = categories
    chart_data.add_series("", values)
    chart = slide.shapes.add_chart(
        XL_CHART_TYPE.DOUGHNUT, x, y, cx, cy, chart_data
    ).chart
    if colors:
        for idx, point in enumerate(chart.plots[0].series[0].points):
            c = colors[idx % len(colors)]
            point.format.fill.solid()
            point.format.fill.fore_color.rgb = c
    return chart


def add_bar_chart(slide, x: int, y: int, cx: int, cy: int,
                  categories: list[str],
                  series_data: list[tuple[str, list[float]]]):
    """Add a horizontal bar chart."""
    chart_data = CategoryChartData()
    chart_data.categories = categories
    for name, vals in series_data:
        chart_data.add_series(name, vals)
    chart = slide.shapes.add_chart(
        XL_CHART_TYPE.BAR_CLUSTERED, x, y, cx, cy, chart_data
    ).chart
    _apply_series_colors(chart)
    return chart


def add_column_chart(slide, x: int, y: int, cx: int, cy: int,
                     categories: list[str],
                     series_data: list[tuple[str, list[float]]]):
    """Add a vertical clustered column chart."""
    chart_data = CategoryChartData()
    chart_data.categories = categories
    for name, vals in series_data:
        chart_data.add_series(name, vals)
    chart = slide.shapes.add_chart(
        XL_CHART_TYPE.COLUMN_CLUSTERED, x, y, cx, cy, chart_data
    ).chart
    _apply_series_colors(chart)
    return chart


def add_stacked_column_chart(slide, x: int, y: int, cx: int, cy: int,
                              categories: list[str],
                              series_data: list[tuple[str, list[float]]]):
    """Add a stacked column chart."""
    chart_data = CategoryChartData()
    chart_data.categories = categories
    for name, vals in series_data:
        chart_data.add_series(name, vals)
    chart = slide.shapes.add_chart(
        XL_CHART_TYPE.COLUMN_STACKED, x, y, cx, cy, chart_data
    ).chart
    _apply_series_colors(chart)
    return chart


def add_line_chart(slide, x: int, y: int, cx: int, cy: int,
                   categories: list[str],
                   series_data: list[tuple[str, list[float]]]):
    """Add a line chart."""
    chart_data = CategoryChartData()
    chart_data.categories = categories
    for name, vals in series_data:
        chart_data.add_series(name, vals)
    chart = slide.shapes.add_chart(
        XL_CHART_TYPE.LINE, x, y, cx, cy, chart_data
    ).chart
    _apply_series_colors(chart)
    return chart


def add_pie_chart(slide, x: int, y: int, cx: int, cy: int,
                  categories: list[str], values: list[float],
                  colors: list | None = None):
    """Add a pie chart."""
    chart_data = CategoryChartData()
    chart_data.categories = categories
    chart_data.add_series("", values)
    chart = slide.shapes.add_chart(
        XL_CHART_TYPE.PIE, x, y, cx, cy, chart_data
    ).chart
    if colors:
        for idx, point in enumerate(chart.plots[0].series[0].points):
            c = colors[idx % len(colors)]
            point.format.fill.solid()
            point.format.fill.fore_color.rgb = c
    return chart
