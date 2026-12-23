"""Tests for texture reduction and subject focus."""

from pathlib import Path

import cv2
import numpy as np
import pytest

from core.engines.multi_line.contour_engine import generate_contours
from core.engines.multi_line.hatching_engine import generate_hatching
from core.engines.single_line.engine import generate_single_line
from core.geometry.polyline import Polyline
from core.image.importance import measure_importance
from core.image.outlines import Outlines, _select, find_outlines
from core.models.contour_config import ContourConfig
from core.models.emphasis_config import NO_EMPHASIS, EmphasisConfig
from core.models.image_document import ImageDocument
from core.models.line_art import LineArtResult
from core.models.normalized_image import NormalizedImage
from core.models.shading_config import HatchingConfig
from core.models.single_line_config import SingleLineConfig

TEXTURE_ONLY = EmphasisConfig(texture_reduction=60, subject_focus=0, color_edges=False)
FOCUS_ONLY = EmphasisConfig(texture_reduction=0, subject_focus=100, color_edges=False)


def _disk_beside_texture() -> np.ndarray:
    """A plain disk on the left, and on the right noise that rates like real fur or foliage."""
    gray = np.full((400, 600), 215, np.uint8)
    noise = np.random.default_rng(0).normal(0, 1, (400, 270)).astype(np.float32)
    texture = cv2.GaussianBlur(noise, (0, 0), 2)
    gray[:, 330:] = np.clip(137 + 55 * texture / texture.std(), 0, 255)
    cv2.circle(gray, (160, 200), 90, 60, -1)
    return cv2.cvtColor(gray, cv2.COLOR_GRAY2RGB)


def _normalized(pixels: np.ndarray) -> NormalizedImage:
    return NormalizedImage(pixels, pixels.shape[1], pixels.shape[0])


def _document(pixels: np.ndarray) -> ImageDocument:
    return ImageDocument(pixels, Path("a.png"), "PNG")


def _length(outlines: Outlines, left: int, right: int) -> float:
    centers = [(item.line.points[:, 0].mean(), item.line.length) for item in outlines.kept]
    return sum(length for x, length in centers if left <= x < right)


def _red_square(center: tuple[int, int]) -> np.ndarray:
    pixels = np.full((300, 400, 3), (120, 140, 150), np.uint8)
    x, y = center
    pixels[y - 50 : y + 50, x - 50 : x + 50] = (130, 20, 20)
    return pixels


# --- texture


def test_texture_is_removed_and_clear_outline_kept() -> None:
    image = _normalized(_disk_beside_texture())
    before = find_outlines(image, 50)
    after = find_outlines(image, 50, TEXTURE_ONLY)
    assert _length(after, 0, 300) == pytest.approx(_length(before, 0, 300))
    assert _length(after, 340, 600) < 0.35 * _length(before, 340, 600)
    total = sum(item.line.length for item in before.kept)
    kept = sum(item.line.length for item in after.kept)
    assert after.omitted_length == pytest.approx(total - kept)


def test_more_reduction_never_keeps_more() -> None:
    image = _normalized(_disk_beside_texture())
    lengths = [
        sum(
            item.line.length
            for item in find_outlines(image, 50, EmphasisConfig(level, 0, False)).kept
        )
        for level in (0, 1, 25, 50, 75, 100)
    ]
    assert lengths == sorted(lengths, reverse=True)
    assert lengths[-1] < 0.6 * lengths[0]


def test_lines_that_reach_far_are_never_texture() -> None:
    pixels = _disk_beside_texture()
    pixels[:, 330:] = np.minimum(pixels[:, 330:], 170)
    pixels[:, 440:470] = 255  # a wide bar across the texture, brighter than all of it
    image = _normalized(pixels)

    def far_lines(emphasis: EmphasisConfig) -> set[bytes]:
        lines = [item.line.points for item in find_outlines(image, 50, emphasis).kept]
        return {line.tobytes() for line in lines if np.hypot(*np.ptp(line, axis=0)) >= 0.12 * 600}

    before = far_lines(NO_EMPHASIS)
    assert len(before) >= 3  # the disk and pieces of the bar
    assert far_lines(EmphasisConfig(100, 0, False)) == before


# --- subject


@pytest.mark.parametrize("center", [(200, 150), (120, 110), (290, 190)])
def test_importance_finds_a_distinct_subject(center: tuple[int, int]) -> None:
    importance = measure_importance(_normalized(_red_square(center)))
    assert importance.shape == (300, 400)
    assert importance.min() >= 0
    assert importance.max() <= 1
    x, y = center
    assert importance[y - 40 : y + 40, x - 40 : x + 40].mean() > 0.7
    corners = importance[[0, 0, -1, -1], [0, -1, 0, -1]]
    assert corners.max() < 0.2


def test_importance_is_repeatable_and_handles_unusual_images() -> None:
    noise = np.random.default_rng(1).integers(0, 256, (90, 160, 3), dtype=np.uint8)
    np.testing.assert_array_equal(
        measure_importance(_normalized(noise)), measure_importance(_normalized(noise))
    )
    for shape in ((1, 1, 3), (1, 500, 3), (300, 2, 3)):
        importance = measure_importance(_normalized(np.zeros(shape, np.uint8)), shape=(20, 30))
        assert importance.shape == (20, 30)
        assert np.isfinite(importance).all()


def _subject_with_background_marks() -> ImageDocument:
    pixels = _red_square((200, 150))
    for x in range(12, 390, 40):
        pixels[8:15, x : x + 7] = (60, 70, 75)
        pixels[285:292, x : x + 7] = (60, 70, 75)
    return _document(pixels)


def _in_square(result: LineArtResult) -> list[bool]:
    starts = np.array([path.start for path in result.paths])
    return (np.abs(starts - (200, 150)).max(axis=1) < 60).tolist()


def test_focus_drops_small_background_lines_and_widens_the_subject() -> None:
    document = _subject_with_background_marks()
    plain = generate_contours(document, ContourConfig())
    focused = generate_contours(document, ContourConfig(), FOCUS_ONLY)
    assert _in_square(plain).count(False) > 10
    assert _in_square(focused).count(False) < 0.3 * _in_square(plain).count(False)
    subject = next(
        path for path, inside in zip(focused.paths, _in_square(focused), strict=True) if inside
    )
    assert subject.stroke_width > 1.15 * plain.paths[0].stroke_width


def test_focus_lightens_shading_of_the_background() -> None:
    pixels = np.full((300, 400, 3), 90, np.uint8)
    pixels[100:200, 150:250] = (150, 30, 30)
    pixels[:5] = 255  # sets the white point

    def ink(emphasis: EmphasisConfig, x: slice, y: slice) -> float:
        total = 0.0
        for path in generate_hatching(_document(pixels), HatchingConfig(), emphasis).paths:
            t = np.linspace(0, 1, 50)[:, np.newaxis]
            points = np.array(path.start) * (1 - t) + np.array(path.segments[-1].end) * t
            inside = (points[:, 0] >= x.start) & (points[:, 0] < x.stop)
            inside &= (points[:, 1] >= y.start) & (points[:, 1] < y.stop)
            total += inside.mean() * np.hypot(*(points[-1] - points[0]))
        return total

    corner = slice(0, 60), slice(240, 300)
    middle = slice(170, 230), slice(120, 180)
    assert ink(FOCUS_ONLY, *corner) < 0.5 * ink(NO_EMPHASIS, *corner)
    assert ink(FOCUS_ONLY, *middle) == pytest.approx(ink(NO_EMPHASIS, *middle), rel=0.1)


def test_single_line_reports_what_was_left_out() -> None:
    document = _document(_disk_beside_texture())
    plain = generate_single_line(document, SingleLineConfig(emphasis=NO_EMPHASIS)).report
    reduced = generate_single_line(document, SingleLineConfig(emphasis=TEXTURE_ONLY)).report
    assert plain.suppressed_length == 0
    assert reduced.suppressed_length > 1000
    assert reduced.path_length < plain.path_length
    assert reduced.is_single_connected_path


def test_invalid_settings_are_rejected() -> None:
    for settings in (
        {"texture_reduction": 101},
        {"subject_focus": -1},
        {"subject_area": (0.5, 0, 0.4, 1)},
        {"subject_area": (0, 0, 1.2, 1)},
    ):
        with pytest.raises(ValueError, match="must"):
            EmphasisConfig(**settings)


def test_wide_tangle_is_treated_as_texture() -> None:
    x = np.arange(0, 200)
    zigzag = np.column_stack([np.repeat(x, 10), np.tile(np.r_[0:10, 10:0:-1], 100)])
    tangle = Polyline(zigzag.astype(float) + (100, 100), closed=False)
    straight = Polyline(np.column_stack([x + 100, np.full(200, 200)]).astype(float), closed=False)
    strength = np.random.default_rng(0).uniform(0, 100, (300, 400)).astype(np.float32)
    kept = _select([tangle, straight], strength, np.full((300, 400), 0.5, np.float32), TEXTURE_ONLY)
    assert [item.line for item in kept.kept] == [straight]


# --- color


def _equally_bright_square() -> np.ndarray:
    """A red square on green of the same brightness."""
    pixels = np.full((300, 400, 3), (60, 130, 60), np.uint8)
    pixels[80:220, 120:280] = (190, 58, 60)
    gray = cv2.cvtColor(pixels, cv2.COLOR_RGB2GRAY)
    assert np.ptp(gray) <= 3
    return pixels


def test_color_edges_outline_equally_bright_areas() -> None:
    image = _normalized(_equally_bright_square())
    assert find_outlines(image, 50).kept == []
    (outline,) = find_outlines(image, 50, EmphasisConfig(0, 0, color_edges=True)).kept
    assert outline.line.closed
    np.testing.assert_allclose(outline.line.points.min(axis=0), (120, 80), atol=2)
    np.testing.assert_allclose(outline.line.points.max(axis=0), (280, 220), atol=2)


def test_color_edges_do_not_change_gray_images() -> None:
    image = _normalized(_disk_beside_texture())
    plain = find_outlines(image, 50).to_mask(image)
    color = find_outlines(image, 50, EmphasisConfig(0, 0, color_edges=True)).to_mask(image)
    # OpenCV extends images differently in the two cases, which can affect the outermost pixels.
    np.testing.assert_array_equal(plain[3:-3, 3:-3], color[3:-3, 3:-3])


# --- area marked by the user


def test_marked_area_replaces_the_estimate() -> None:
    image = _normalized(_red_square((290, 190)))
    importance = measure_importance(image, (0.1, 0.2, 0.3, 0.6))
    assert importance.shape == (300, 400)
    assert importance[60:180, 40:120].min() > 0.99
    assert importance[150:230, 250:330].max() < 0.01


def test_marked_area_keeps_its_detail_and_simplifies_the_rest() -> None:
    pixels = _subject_with_background_marks().pixels.copy()
    image = _normalized(pixels)
    marked = EmphasisConfig(0, 100, False, subject_area=(0, 0, 1, 0.12))
    kept = [item.line.points[:, 1].mean() for item in find_outlines(image, 50, marked).kept]
    assert sum(y < 30 for y in kept) >= 9  # the small marks at the top
    assert sum(y > 270 for y in kept) == 0  # the same marks at the bottom
