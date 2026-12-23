"""Tests for displaying generated line art."""

import numpy as np
import pytest
from pytestqt.qtbot import QtBot

from core.models.line_art import GenerationMode, LineArtResult, LineSegment, PathData
from ui.widgets.line_art_viewer import LineArtViewer


@pytest.fixture
def viewer(qtbot: QtBot) -> LineArtViewer:
    widget = LineArtViewer("Empty")
    qtbot.addWidget(widget)
    widget.resize(200, 200)
    line = PathData((0, 100), (LineSegment((400, 100)),), False, 8, "test")
    widget.set_result(LineArtResult(400, 200, GenerationMode.MULTI_LINE, "test", (line,)))
    return widget


def _dark_rows(viewer: LineArtViewer) -> list[int]:
    shot = viewer.grab().toImage()
    return [y for y in range(shot.height()) if shot.pixelColor(100, y).lightness() < 60]


def test_paths_are_drawn_on_white_paper(viewer: LineArtViewer) -> None:
    assert viewer.content_rect().getRect() == (0, 50, 200, 100)
    assert _dark_rows(viewer) == [98, 99, 100, 101]
    assert viewer.grab().toImage().pixelColor(100, 70).lightness() == 255


def test_lines_are_redrawn_sharply_when_zoomed(viewer: LineArtViewer) -> None:
    viewer.show_actual_size()
    viewer.zoom_in()
    rows = _dark_rows(viewer)
    np.testing.assert_allclose((min(rows), max(rows)), (95, 104), atol=1)


def test_clear_removes_content(viewer: LineArtViewer) -> None:
    viewer.clear()
    assert viewer.transform is None
