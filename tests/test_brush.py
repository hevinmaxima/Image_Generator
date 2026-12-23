"""Tests for line styles and brush strokes."""

import re
from dataclasses import replace

import cv2
import numpy as np
import pytest
from PySide6.QtCore import QByteArray
from PySide6.QtGui import QImage, QPainter
from PySide6.QtSvg import QSvgRenderer

from core.exporters.png_renderer import render_image
from core.exporters.svg_document import find_single_line_document_errors, to_svg_document
from core.geometry.brush import make_brush_stroke, outline, uses_brush
from core.models.line_art import (
    CubicSegment,
    GenerationMode,
    LineArtResult,
    LineSegment,
    PathData,
)
from core.models.line_style import LineStyle

STRONG = LineStyle(brush=100)

STRAIGHT = PathData((40, 100), (LineSegment((360, 100)),), False, 6, "test")
CURVE = PathData(
    (50, 250),
    (CubicSegment((120, 120), (200, 380), (260, 200)), LineSegment((350, 280))),
    False,
    5,
    "test",
)
CIRCLE = PathData(
    (300, 60),
    (
        CubicSegment((300, 87.6), (277.6, 110), (250, 110)),
        CubicSegment((222.4, 110), (200, 87.6), (200, 60)),
        CubicSegment((200, 32.4), (222.4, 10), (250, 10)),
        CubicSegment((277.6, 10), (300, 32.4), (300, 60)),
    ),
    True,
    4,
    "test",
)


def _result(*paths: PathData, mode: GenerationMode = GenerationMode.MULTI_LINE) -> LineArtResult:
    return LineArtResult(400, 300, mode, "test", paths)


def test_open_line_tapers_at_both_ends() -> None:
    stroke = make_brush_stroke(STRAIGHT, STRONG)
    widths = stroke.widths
    assert max(widths[0], widths[-1]) < 0.2 * 6
    assert widths.max() > 0.9 * 6
    assert widths.max() < 1.4 * 6
    np.testing.assert_allclose(stroke.points[[0, -1]], [(40, 100), (360, 100)])
    np.testing.assert_allclose(stroke.points[:, 1], 100)


def test_effect_grows_with_the_setting_and_zero_is_even() -> None:
    tips = [make_brush_stroke(CURVE, LineStyle(brush=level)).widths[0] for level in (0, 40, 100)]
    assert tips[0] == pytest.approx(5)
    assert tips[0] > tips[1] > tips[2]
    np.testing.assert_allclose(make_brush_stroke(CURVE, LineStyle()).widths, 5)


def test_closed_line_has_no_tips_and_no_seam() -> None:
    stroke = make_brush_stroke(CIRCLE, STRONG)
    assert stroke.widths.min() > 0.6 * 4
    assert stroke.widths[0] == pytest.approx(stroke.widths[-1])
    outer, inner = (np.hypot(*(ring - (250, 60)).T) for ring in outline(stroke))
    assert abs(outer.mean() - inner.mean()) == pytest.approx(4, abs=0.6)


def test_strokes_are_repeatable_and_individual() -> None:
    first, again = (make_brush_stroke(STRAIGHT, STRONG) for _ in range(2))
    np.testing.assert_array_equal(first.widths, again.widths)
    moved = replace(STRAIGHT, start=(40, 101), segments=(LineSegment((360, 101)),))
    assert not np.allclose(first.widths, make_brush_stroke(moved, STRONG).widths)


def test_open_ends_are_round() -> None:
    (ring,) = outline(make_brush_stroke(STRAIGHT, LineStyle(brush=1)))
    assert ring[:, 0].min() == pytest.approx(40 - 3, abs=0.15)
    assert ring[:, 0].max() == pytest.approx(360 + 3, abs=0.15)


@pytest.mark.parametrize("length", [0.01, 0.5, 3])
def test_tiny_lines_are_supported(length: float) -> None:
    path = replace(STRAIGHT, segments=(LineSegment((40 + length, 100)),))
    stroke = make_brush_stroke(path, STRONG)
    assert np.isfinite(stroke.points).all()
    assert (stroke.widths > 0).all()
    assert np.isfinite(np.vstack(outline(stroke))).all()


@pytest.mark.parametrize("style", [STRONG, LineStyle(200, "#cc2200", 60)])
def test_png_and_svg_show_the_same_brush_strokes(style: LineStyle) -> None:
    # Without sharp corners, which are pointed in the SVG and round in the PNG.
    result = _result(STRAIGHT, replace(CURVE, segments=CURVE.segments[:1]), CIRCLE)
    ours = np.asarray(render_image(result, 1200, False, style).convert("RGB")).astype(float)
    document = to_svg_document(result, style=style)
    renderer = QSvgRenderer(QByteArray(document.encode()))
    picture = QImage(4800, 3600, QImage.Format.Format_RGB888)
    picture.fill(0xFFFFFFFF)
    painter = QPainter(picture)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    renderer.render(painter)
    painter.end()
    pixels = np.frombuffer(picture.constBits(), np.uint8).reshape(3600, -1)[:, : 4800 * 3]
    theirs = cv2.resize(pixels.reshape(3600, 4800, 3), (1200, 900), interpolation=cv2.INTER_AREA)
    assert (255 - ours).sum() == pytest.approx((255.0 - theirs).sum(), rel=0.05)
    difference = cv2.GaussianBlur(ours, (0, 0), 2) - cv2.GaussianBlur(theirs * 1.0, (0, 0), 2)
    assert np.abs(difference).max() < 60


def test_plain_style_applies_thickness_and_color() -> None:
    document = to_svg_document(_result(STRAIGHT), style=LineStyle(150, "#123456"))
    assert 'stroke="#123456"' in document
    assert 'stroke-width="9.000"' in document
    image = render_image(_result(STRAIGHT), 400, False, LineStyle(150, "#123456"))
    assert image.getpixel((200, 100)) == (0x12, 0x34, 0x56)
    clear = render_image(_result(STRAIGHT), 400, True, LineStyle(150, "#123456"))
    assert clear.getpixel((200, 100)) == (0x12, 0x34, 0x56, 255)
    assert clear.getpixel((200, 200))[3] == 0


def test_single_line_stays_one_even_stroke() -> None:
    path = replace(CURVE, layer="single_line")
    result = _result(path, mode=GenerationMode.SINGLE_LINE)
    assert not uses_brush(result, STRONG)
    document = to_svg_document(result, style=LineStyle(200, "#aa0000", 100))
    assert find_single_line_document_errors(document) == []
    assert re.findall('stroke-width="([^"]+)"', document) == ["10.000"]


@pytest.mark.parametrize(
    "settings",
    [{"thickness": 0}, {"brush": 101}, {"color": "red"}, {"color": '#000000"/><script>'}],
)
def test_invalid_styles_are_rejected(settings: dict[str, object]) -> None:
    with pytest.raises(ValueError, match="must"):
        LineStyle(**settings)
