"""Tests for image display, zoom, and pan."""

from pathlib import Path

import numpy as np
import pytest
from PySide6.QtCore import QPoint, QPointF, Qt
from PySide6.QtGui import QImage, QWheelEvent
from PySide6.QtWidgets import QApplication
from pytestqt.qtbot import QtBot

from core.models.image_document import ImageDocument
from ui.widgets.image_viewer import ImageViewer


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

    target = viewer.content_rect()
    assert target.width() / target.height() == pytest.approx(401 / 200, rel=0.02)
    shot = viewer.grab().toImage()
    middle = round(target.center().y())
    assert shot.pixelColor(20, middle).getRgb()[:3] == (255, 0, 0)
    assert shot.pixelColor(180, middle).getRgb()[:3] == (0, 0, 255)
    assert shot.pixelColor(100, 10) not in (
        shot.pixelColor(20, middle),
        shot.pixelColor(180, middle),
    )


def _viewer(qtbot: QtBot, pixels: np.ndarray, size: tuple[int, int] = (200, 200)) -> ImageViewer:
    viewer = ImageViewer("Empty")
    qtbot.addWidget(viewer)
    viewer.resize(*size)
    viewer.show()
    viewer.set_document(ImageDocument(pixels, Path("a.png"), "PNG"))
    return viewer


def _grab(viewer: ImageViewer) -> np.ndarray:
    shot = viewer.grab().toImage().convertToFormat(QImage.Format.Format_RGBA8888)
    data = np.frombuffer(shot.constBits(), dtype=np.uint8)
    return data.reshape(shot.height(), shot.width(), 4)[:, :, :3].copy()


def _wheel(viewer: ImageViewer, position: tuple[int, int], delta: int) -> None:
    point = QPointF(*position)
    event = QWheelEvent(
        point,
        viewer.mapToGlobal(point),
        QPoint(),
        QPoint(0, delta),
        Qt.MouseButton.NoButton,
        Qt.KeyboardModifier.NoModifier,
        Qt.ScrollPhase.NoScrollPhase,
        False,
    )
    QApplication.sendEvent(viewer, event)


def _noise(width: int, height: int) -> np.ndarray:
    return np.random.default_rng(0).integers(0, 256, (height, width, 3), dtype=np.uint8)


def test_actual_size_shows_exact_pixels_after_dragging(qtbot: QtBot) -> None:
    pixels = _noise(401, 301)
    viewer = _viewer(qtbot, pixels)
    viewer.show_actual_size()
    before = viewer.content_rect().topLeft().toPoint()

    qtbot.mousePress(viewer, Qt.MouseButton.LeftButton, pos=QPoint(100, 100))
    qtbot.mouseMove(viewer, QPoint(70, 85))
    qtbot.mouseRelease(viewer, Qt.MouseButton.LeftButton, pos=QPoint(70, 85))

    corner = viewer.content_rect().topLeft().toPoint()
    assert corner - before == QPoint(-30, -15)
    left, top = -corner.x(), -corner.y()
    np.testing.assert_array_equal(_grab(viewer), pixels[top : top + 200, left : left + 200])


def test_wheel_zooms_around_cursor(qtbot: QtBot) -> None:
    viewer = _viewer(qtbot, _noise(400, 400))
    before = viewer.transform.to_image(50, 150)
    _wheel(viewer, (50, 150), 120)
    assert viewer.transform.scale == pytest.approx(0.5 * 1.25)
    assert viewer.transform.to_image(50, 150) == pytest.approx(before)
    _wheel(viewer, (50, 150), -120)
    assert viewer.transform.is_fitted


def test_smooth_rendering_stays_aligned_when_zoomed(qtbot: QtBot) -> None:
    y, x = np.mgrid[0:800, 0:800]
    pixels = np.stack([x * 255 // 799, y * 255 // 799, x * 0], axis=2).astype(np.uint8)
    viewer = _viewer(qtbot, pixels)
    _wheel(viewer, (30, 170), 240)
    fast = _grab(viewer).astype(int)
    qtbot.wait(250)
    smooth = _grab(viewer).astype(int)
    assert not np.array_equal(fast, smooth)
    assert np.abs(fast - smooth).max() <= 2


def test_new_image_and_resize_restore_or_keep_fit(qtbot: QtBot) -> None:
    viewer = _viewer(qtbot, _noise(400, 400))
    viewer.show_actual_size()
    viewer.set_document(ImageDocument(_noise(800, 400), Path("b.png"), "PNG"))
    assert viewer.content_rect().getRect() == (0, 50, 200, 100)
    viewer.resize(400, 400)
    assert viewer.content_rect().getRect() == (0, 100, 400, 200)


def test_navigation_without_image_is_ignored(qtbot: QtBot) -> None:
    viewer = ImageViewer("Empty")
    qtbot.addWidget(viewer)
    viewer.zoom_in()
    viewer.show_actual_size()
    viewer.reset_view()
    _wheel(viewer, (5, 5), 120)
    assert viewer.transform is None


def test_strongly_reduced_image_is_averaged(qtbot: QtBot) -> None:
    # Fine noise reduced 10 times must look nearly uniform, not like scattered pixels.
    viewer = _viewer(qtbot, _noise(2000, 2000))
    shot = _grab(viewer).astype(float)
    assert shot.mean() == pytest.approx(127.5, abs=3)
    assert shot.std() < 35  # single samples would give about 74
