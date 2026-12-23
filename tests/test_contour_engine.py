"""Tests for the contour engine and its output structure."""

import math
import re
from dataclasses import replace
from pathlib import Path

import cv2
import numpy as np
import pytest
from PySide6.QtCore import QByteArray
from PySide6.QtGui import QImage, QPainter
from PySide6.QtSvg import QSvgRenderer

from core.engines.multi_line.contour_engine import generate_contours
from core.exporters.svg_path import to_svg_path_data
from core.geometry.validation import find_problems
from core.models.contour_config import ContourConfig
from core.models.image_document import ImageDocument
from core.models.line_art import CubicSegment, LineSegment, PathData


def _document(gray: np.ndarray) -> ImageDocument:
    return ImageDocument(cv2.cvtColor(gray, cv2.COLOR_GRAY2RGB), Path("a.png"), "PNG")


def _canvas(height: int = 300, width: int = 400) -> np.ndarray:
    return np.full((height, width), 230, dtype=np.uint8)


def _ends(path: PathData) -> np.ndarray:
    return np.array([segment.end for segment in path.segments])


def test_rectangle_becomes_one_closed_outline() -> None:
    image = _canvas()
    image[80:220, 100:300] = 40
    result = generate_contours(_document(image), ContourConfig())
    (path,) = result.paths
    assert path.closed
    assert len(path.segments) <= 8
    np.testing.assert_allclose(_ends(path).min(axis=0), (100, 80), atol=2)
    np.testing.assert_allclose(_ends(path).max(axis=0), (300, 220), atol=2)


def test_circle_becomes_one_closed_smooth_outline() -> None:
    image = _canvas()
    cv2.circle(image, (200, 150), 90, 40, -1)
    (path,) = generate_contours(_document(image), ContourConfig()).paths
    assert path.closed
    assert any(isinstance(segment, CubicSegment) for segment in path.segments)
    assert len(path.segments) <= 12
    np.testing.assert_allclose(np.hypot(*(_ends(path) - (200.5, 150.5)).T), 90, atol=2)


def test_large_source_is_mapped_back_to_its_own_coordinates() -> None:
    image = _canvas(3000, 4000)
    image[800:2200, 1000:3000] = 40
    result = generate_contours(_document(image), ContourConfig())
    assert (result.width, result.height) == (4000, 3000)
    (path,) = result.paths
    np.testing.assert_allclose(_ends(path).min(axis=0), (1000, 800), atol=10)
    np.testing.assert_allclose(_ends(path).max(axis=0), (3000, 2200), atol=10)
    assert path.stroke_width == pytest.approx(6)


def test_minimum_length_removes_small_shapes() -> None:
    image = _canvas()
    image[80:220, 100:300] = 40
    for x in range(20, 380, 30):
        image[20:26, x : x + 6] = 40
    document = _document(image)
    assert len(generate_contours(document, ContourConfig(min_length_percent=1)).paths) > 5
    assert len(generate_contours(document, ContourConfig(min_length_percent=15)).paths) == 1


def test_more_detail_draws_fainter_edges() -> None:
    image = _canvas()
    image[80:220, 50:150] = 40
    image[80:220, 250:350] = 195
    document = _document(image)
    assert len(generate_contours(document, ContourConfig(detail=0)).paths) == 1
    assert len(generate_contours(document, ContourConfig(detail=100)).paths) == 2


def test_path_limit_keeps_longest_lines_and_is_reported() -> None:
    image = _canvas()
    image[80:220, 100:300] = 40
    image[20:50, 20:50] = 40
    result = generate_contours(_document(image), ContourConfig(max_paths=1))
    assert len(result.paths) == 1
    assert _ends(result.paths[0])[:, 0].max() > 290
    assert "longest" in result.notes[0]


@pytest.mark.parametrize("shape", [(100, 100), (1, 1), (1, 300)])
def test_featureless_image_gives_empty_result(shape: tuple[int, int]) -> None:
    assert generate_contours(_document(_canvas(*shape)), ContourConfig()).paths == ()


def test_noise_gives_valid_repeatable_svg() -> None:
    noise = np.random.default_rng(0).integers(0, 256, (200, 300), dtype=np.uint8)
    document = _document(cv2.GaussianBlur(noise, (0, 0), 2))
    config = ContourConfig(detail=100, min_length_percent=0)
    result = generate_contours(document, config)
    assert len(result.paths) > 20
    assert result == generate_contours(document, config)

    number = r"-?\d+\.\d\d"
    point = f"{number},{number}"
    syntax = re.compile(f"M{point}(L{point}|C{point} {point} {point})+Z?")
    assert all(syntax.fullmatch(to_svg_path_data(path)) for path in result.paths)


def test_svg_renders_in_the_right_place() -> None:
    image = _canvas()
    image[80:220, 100:300] = 40
    result = generate_contours(_document(image), ContourConfig())
    paths = "".join(
        f'<path fill="none" stroke="black" stroke-width="3" d="{to_svg_path_data(path)}"/>'
        for path in result.paths
    )
    renderer = QSvgRenderer()
    svg = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 400 300">{paths}</svg>'
    assert renderer.load(QByteArray(svg.encode()))
    picture = QImage(400, 300, QImage.Format.Format_RGB32)
    picture.fill(0xFFFFFFFF)
    painter = QPainter(picture)
    renderer.render(painter)
    painter.end()
    assert picture.pixelColor(200, 80).lightness() < 100
    assert picture.pixelColor(200, 150).lightness() == 255


def test_validation_reports_broken_paths() -> None:
    image = _canvas()
    image[80:220, 100:300] = 40
    result = generate_contours(_document(image), ContourConfig())
    assert find_problems(result) == []
    good = result.paths[0]
    broken = {
        "invalid coordinates": replace(good, start=(math.nan, 0)),
        "leaves the canvas": replace(good, segments=(LineSegment((500, 10)),), closed=False),
        "no segments": replace(good, segments=()),
        "no length": replace(good, segments=(LineSegment(good.start),)),
        "does not end": replace(good, segments=good.segments[:-1]),
    }
    for message, path in broken.items():
        (problem,) = find_problems(replace(result, paths=(path,)))
        assert message in problem


def test_invalid_settings_are_rejected() -> None:
    for settings in ({"detail": 101}, {"min_length_percent": -1}, {"max_paths": 0}):
        with pytest.raises(ValueError, match="must"):
            ContourConfig(**settings)
