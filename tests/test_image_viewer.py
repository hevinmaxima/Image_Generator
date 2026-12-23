"""Tests for fitted image display."""

from pathlib import Path

import numpy as np
import pytest
from PySide6.QtCore import QSize
from pytestqt.qtbot import QtBot

from core.models.image_document import ImageDocument
from ui.widgets.image_viewer import ImageViewer, fitted_rect


@pytest.mark.parametrize(
    ("image", "view", "expected"),
    [
        ((4000, 2000), (400, 400), (0, 100, 400, 200)),
        ((2000, 4000), (400, 400), (100, 0, 200, 400)),
        ((100, 50), (400, 400), (150, 175, 100, 50)),
        ((10000, 1), (100, 100), (0, 49, 100, 1)),
    ],
)
def test_fitted_rect(
    image: tuple[int, int], view: tuple[int, int], expected: tuple[int, int, int, int]
) -> None:
    assert fitted_rect(QSize(*image), QSize(*view)).getRect() == expected


@pytest.mark.parametrize("channels", [3, 4])
def test_image_is_painted_undistorted_with_correct_colors(qtbot: QtBot, channels: int) -> None:
    # An odd width catches row-stride mistakes.
    pixels = np.full((200, 401, channels), 255, dtype=np.uint8)
    pixels[:, :200, :3] = (255, 0, 0)
    pixels[:, 200:, :3] = (0, 0, 255)
    viewer = ImageViewer("Empty")
    qtbot.addWidget(viewer)
    viewer.resize(200, 200)
    viewer.set_document(ImageDocument(pixels, Path("a.png"), "PNG"))

    target = viewer.image_rect()
    assert target.width() / target.height() == pytest.approx(401 / 200, rel=0.02)
    shot = viewer.grab().toImage()
    middle = target.center().y()
    assert shot.pixelColor(20, middle).getRgb()[:3] == (255, 0, 0)
    assert shot.pixelColor(180, middle).getRgb()[:3] == (0, 0, 255)
    assert shot.pixelColor(100, 10) not in (
        shot.pixelColor(20, middle),
        shot.pixelColor(180, middle),
    )
