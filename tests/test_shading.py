"""Tests for tone and orientation maps, hatching, and flow lines."""

from pathlib import Path

import cv2
import numpy as np
import pytest

from core.engines.multi_line.contour_engine import generate_contours
from core.engines.multi_line.engine import generate_multi_line
from core.engines.multi_line.flow_engine import generate_flow
from core.engines.multi_line.hatching_engine import generate_hatching
from core.geometry.hatching import hatch_lines
from core.geometry.polyline import Polyline
from core.geometry.streamlines import place_streamlines
from core.image.tone import estimate_orientation, measure_darkness
from core.models.contour_config import ContourConfig
from core.models.emphasis_config import EmphasisConfig
from core.models.image_document import ImageDocument
from core.models.line_art import LineArtResult
from core.models.multi_line_config import MultiLineConfig
from core.models.shading_config import FlowConfig, HatchingConfig, spacing_percent


def _document(gray: np.ndarray) -> ImageDocument:
    rgb = cv2.cvtColor(gray.astype(np.uint8), cv2.COLOR_GRAY2RGB)
    return ImageDocument(rgb, Path("a.png"), "PNG")


def _tone_steps() -> ImageDocument:
    """White, light, medium, and black vertical bands, 256 pixels each."""
    return _document(np.repeat(np.array([[255, 170, 85, 0]]), 256, axis=1).repeat(512, axis=0))


def _ink_per_band(result: LineArtResult) -> np.ndarray:
    """Return the length of all strokes in each band, by their middle."""
    ink = np.zeros(4)
    for path in result.paths:
        points = np.array([path.start, *(segment.end for segment in path.segments)])
        for start, end in zip(points[:-1], points[1:], strict=True):
            pieces = np.linspace(start, end, 21)
            middles = (pieces[:-1] + pieces[1:]) / 2
            bands = np.clip(middles[:, 0] // 256, 0, 3).astype(int)
            np.add.at(ink, bands, np.hypot(*(end - start)) / 20)
    return ink


# --- tone and orientation


def test_darkness_uses_full_range_but_does_not_stretch_flat_images() -> None:
    faded = np.repeat(np.array([[100, 180]], dtype=np.uint8), 50, axis=1).repeat(50, axis=0)
    darkness = measure_darkness(faded, 1)
    assert darkness[25, 5] == pytest.approx(1)
    assert darkness[25, 95] == pytest.approx(0)
    flat = measure_darkness(np.full((50, 50), 204, dtype=np.uint8), 1)
    np.testing.assert_allclose(flat, 0.2, atol=0.01)


@pytest.mark.parametrize("angle", [0, 30, 90, 135])
def test_orientation_follows_stripes(angle: int) -> None:
    y, x = np.mgrid[0:200, 0:200]
    radians = np.radians(angle)
    across = -np.sin(radians) * x + np.cos(radians) * y
    stripes = (128 + 100 * np.sin(across / 3)).astype(np.uint8)
    found = np.degrees(estimate_orientation(stripes).angle[50:150, 50:150])
    difference = (found - angle + 90) % 180 - 90
    assert np.abs(difference).max() < 3


def test_flat_areas_take_over_nearby_orientation() -> None:
    image = np.full((200, 200), 200, dtype=np.uint8)
    image[:, :80] = 50  # one vertical edge
    angles = np.degrees(estimate_orientation(image).angle)
    assert abs(angles[100, 150]) == pytest.approx(90, abs=3)


def test_image_without_structure_gets_default_orientation() -> None:
    angles = np.degrees(estimate_orientation(np.full((50, 50), 200, dtype=np.uint8)).angle)
    np.testing.assert_allclose(angles, -45, atol=0.1)  # y points down, so this rises


# --- hatching


@pytest.mark.parametrize("darkness", [0.25, 0.5, 1.0])
def test_hatching_ink_is_proportional_to_darkness(darkness: float) -> None:
    strokes = hatch_lines(np.full((400, 400), darkness, np.float32), 5, 30, 5)
    ink = np.hypot(*(strokes[:, 1] - strokes[:, 0]).T).sum()
    assert ink * 5 / 400**2 == pytest.approx(darkness, rel=0.05)


@pytest.mark.parametrize(("angle", "slope"), [(0, 0), (45, -1), (135, 1)])
def test_hatching_angle_rises_to_the_right(angle: float, slope: float) -> None:
    strokes = hatch_lines(np.ones((100, 100), np.float32), 10, angle, 5)
    change = strokes[:, 1] - strokes[:, 0]
    np.testing.assert_allclose(change[:, 1] / change[:, 0], slope, atol=1e-6)


def test_hatching_stays_inside_image_and_leaves_white_empty() -> None:
    darkness = np.zeros((100, 200), np.float32)
    darkness[:, 100:] = 1
    strokes = hatch_lines(darkness, 6, 20, 3)
    assert len(strokes) > 5
    assert strokes[:, :, 0].min() > 99
    assert strokes[:, :, 0].max() < 200
    assert strokes[:, :, 1].min() > -1
    assert strokes[:, :, 1].max() < 100
    assert len(hatch_lines(np.zeros((50, 50), np.float32), 6, 20, 3)) == 0


def test_hatching_engine_shades_by_tone_and_crosses_only_dark_areas() -> None:
    document = _tone_steps()
    plain = _ink_per_band(generate_hatching(document, HatchingConfig()))
    crossed = _ink_per_band(generate_hatching(document, HatchingConfig(cross=True)))
    assert plain[0] < 0.02 * plain[3]
    np.testing.assert_allclose(plain[1:3] / plain[3], (1 / 3, 2 / 3), atol=0.08)
    assert crossed[1] == pytest.approx(plain[1], rel=0.02)
    assert crossed[3] == pytest.approx(2 * plain[3], rel=0.05)


def test_hatching_limit_keeps_longest_strokes() -> None:
    result = generate_hatching(_tone_steps(), HatchingConfig(max_paths=10))
    assert len(result.paths) == 10
    assert "longest" in result.notes[0]


# --- flow lines


def _uniform_field(angle: float, shape: tuple[int, int] = (300, 300)) -> np.ndarray:
    doubled = np.radians(2 * angle)
    return np.full((*shape, 2), (np.cos(doubled), np.sin(doubled)), dtype=np.float32)


def _place(field: np.ndarray, spacing: np.ndarray, seed: int = 0) -> list[Polyline]:
    lines, is_limited = place_streamlines(field, spacing, 10, 120, 5000, seed)
    assert not is_limited
    return lines


def test_streamlines_follow_field_with_limited_length() -> None:
    lines = _place(_uniform_field(30), np.full((300, 300), 8, np.float32))
    assert len(lines) > 30
    for line in lines:
        assert 9.9 <= line.length <= 121
        dx, dy = line.points[-1] - line.points[0]
        assert np.degrees(np.arctan2(dy, dx)) % 180 == pytest.approx(30, abs=0.5)


def test_streamlines_keep_their_distance_and_fill_the_area() -> None:
    y, x = np.mgrid[0:300, 0:300] - 150.0
    tangent = 2 * (np.arctan2(y, x) + np.pi / 2)  # circles, with a singular center
    field = np.dstack([np.cos(tangent), np.sin(tangent)]).astype(np.float32)
    lines = _place(field, np.full((300, 300), 10, np.float32))

    owner = np.concatenate([np.full(len(line.points), i) for i, line in enumerate(lines)])
    points = np.vstack([line.points for line in lines])
    gaps = np.hypot(*(points[:, np.newaxis] - points).transpose(2, 0, 1))
    gaps[owner[:, np.newaxis] == owner] = np.inf
    assert gaps.min() > 4  # the stopping distance is 6; pixel rounding costs a little

    grid = np.mgrid[20:280:8, 20:280:8].reshape(2, -1).T
    nearest = np.hypot(*(grid[:, np.newaxis] - points).transpose(2, 0, 1)).min(axis=1)
    assert np.percentile(nearest, 95) < 12


def test_streamlines_avoid_blank_areas_and_are_repeatable() -> None:
    spacing = np.full((300, 300), 8, np.float32)
    spacing[:, 150:] = np.inf
    first = _place(_uniform_field(10), spacing)
    again = _place(_uniform_field(10), spacing)
    other = _place(_uniform_field(10), spacing, seed=1)
    assert max(line.points[:, 0].max() for line in first) < 150
    assert all(np.array_equal(a.points, b.points) for a, b in zip(first, again, strict=True))
    assert not np.array_equal(first[0].points, other[0].points)


def test_streamline_limit_is_reported() -> None:
    spacing = np.full((300, 300), 8, np.float32)
    lines, is_limited = place_streamlines(_uniform_field(0), spacing, 10, 120, 7, 0)
    assert (len(lines), is_limited) == (7, True)


def test_flow_engine_puts_more_ink_in_darker_areas() -> None:
    ink = _ink_per_band(generate_flow(_tone_steps(), FlowConfig(edge_emphasis=0)))
    assert ink[0] < 0.05 * ink[3]
    assert ink[1] < 0.7 * ink[2] < 0.7 * ink[3]


def test_flow_controls_have_their_stated_effect() -> None:
    document = _tone_steps()
    base = generate_flow(document, FlowConfig())
    dense = generate_flow(document, FlowConfig(density=80))
    short = generate_flow(document, FlowConfig(max_length_percent=3))
    assert _ink_per_band(dense).sum() > 1.3 * _ink_per_band(base).sum()
    assert len(short.paths) > 1.5 * len(base.paths)
    assert base == generate_flow(document, FlowConfig())


# --- combination and edge cases


def test_combined_drawing_has_contours_on_top_of_shading() -> None:
    document = _tone_steps()
    result = generate_multi_line(document, MultiLineConfig(ContourConfig(), HatchingConfig()))
    layers = [path.layer for path in result.paths]
    assert layers == sorted(layers, reverse=True)  # hatching, then contours
    assert set(layers) == {"hatching", "contours"}
    assert result.engine == "hatching/3+contour/3"


def test_contours_alone_match_the_contour_engine() -> None:
    document = _tone_steps()
    emphasis = EmphasisConfig(30, 70)
    combined = generate_multi_line(document, MultiLineConfig(emphasis=emphasis))
    assert combined == generate_contours(document, ContourConfig(), emphasis)


@pytest.mark.parametrize("shading", [FlowConfig(density=100), HatchingConfig(density=100)])
@pytest.mark.parametrize("shape", [(1, 1), (1, 300), (300, 2), (30, 40)])
def test_small_and_white_images_are_supported(
    shading: FlowConfig | HatchingConfig, shape: tuple[int, int]
) -> None:
    config = MultiLineConfig(None, shading)
    noise = np.random.default_rng(0).integers(0, 256, shape)
    generate_multi_line(_document(noise), config)
    assert generate_multi_line(_document(np.full(shape, 255)), config).paths == ()


def test_invalid_settings_are_rejected() -> None:
    with pytest.raises(ValueError, match="strategy"):
        MultiLineConfig(None, None)
    for settings in ({"density": 101}, {"max_length_percent": 0.5}, {"edge_emphasis": 2}):
        with pytest.raises(ValueError, match="must"):
            FlowConfig(**settings)
    with pytest.raises(ValueError, match="must"):
        HatchingConfig(density=-1)
    assert spacing_percent(100) < spacing_percent(0)
