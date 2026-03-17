"""Tests for cloudeck/renderer/charts.py — all 6 chart factory functions.

Each test verifies that the factory function adds a chart to a blank slide
without raising and that the return value has a `.chart` attribute accessible
via the GraphicFrame returned by python-pptx.
"""
from __future__ import annotations

import pytest
from pptx import Presentation
from pptx.util import Inches

from cloudeck.renderer.charts import (
    add_bar_chart,
    add_column_chart,
    add_donut_chart,
    add_line_chart,
    add_pie_chart,
    add_stacked_column_chart,
)


@pytest.fixture()
def blank_slide():
    """Return a fresh blank slide from a new Presentation."""
    prs = Presentation()
    blank_layout = prs.slide_layouts[6]  # index 6 = Blank layout
    return prs.slides.add_slide(blank_layout)


# Shared geometry (1 inch × 1 inch at top-left)
_X = Inches(0)
_Y = Inches(0)
_CX = Inches(4)
_CY = Inches(3)

_CATS = ["A", "B", "C"]
_VALS = [10.0, 20.0, 30.0]
_SERIES = [("Series 1", [10.0, 20.0, 30.0])]


class TestAddDonutChart:
    def test_returns_chart_object(self, blank_slide):
        chart = add_donut_chart(blank_slide, _X, _Y, _CX, _CY, _CATS, _VALS)
        assert chart is not None
        assert hasattr(chart, "chart_type")

    def test_with_explicit_colors(self, blank_slide):
        from pptx.dml.color import RGBColor
        colors = [RGBColor(0xFF, 0x00, 0x00), RGBColor(0x00, 0xFF, 0x00), RGBColor(0x00, 0x00, 0xFF)]
        chart = add_donut_chart(blank_slide, _X, _Y, _CX, _CY, _CATS, _VALS, colors=colors)
        assert chart is not None


class TestAddBarChart:
    def test_returns_chart_object(self, blank_slide):
        chart = add_bar_chart(blank_slide, _X, _Y, _CX, _CY, _CATS, _SERIES)
        assert chart is not None
        assert hasattr(chart, "chart_type")

    def test_multiple_series(self, blank_slide):
        series = [("S1", [1.0, 2.0, 3.0]), ("S2", [4.0, 5.0, 6.0])]
        chart = add_bar_chart(blank_slide, _X, _Y, _CX, _CY, _CATS, series)
        assert chart is not None


class TestAddColumnChart:
    def test_returns_chart_object(self, blank_slide):
        chart = add_column_chart(blank_slide, _X, _Y, _CX, _CY, _CATS, _SERIES)
        assert chart is not None
        assert hasattr(chart, "chart_type")


class TestAddStackedColumnChart:
    def test_returns_chart_object(self, blank_slide):
        chart = add_stacked_column_chart(blank_slide, _X, _Y, _CX, _CY, _CATS, _SERIES)
        assert chart is not None
        assert hasattr(chart, "chart_type")


class TestAddLineChart:
    def test_returns_chart_object(self, blank_slide):
        chart = add_line_chart(blank_slide, _X, _Y, _CX, _CY, _CATS, _SERIES)
        assert chart is not None
        assert hasattr(chart, "chart_type")


class TestAddPieChart:
    def test_returns_chart_object(self, blank_slide):
        chart = add_pie_chart(blank_slide, _X, _Y, _CX, _CY, _CATS, _VALS)
        assert chart is not None
        assert hasattr(chart, "chart_type")

    def test_with_explicit_colors(self, blank_slide):
        from pptx.dml.color import RGBColor
        colors = [RGBColor(0xFF, 0x00, 0x00), RGBColor(0x00, 0xFF, 0x00), RGBColor(0x00, 0x00, 0xFF)]
        chart = add_pie_chart(blank_slide, _X, _Y, _CX, _CY, _CATS, _VALS, colors=colors)
        assert chart is not None
