"""Tests for normalization and image operations on images with known properties."""

from collections.abc import Callable
from pathlib import Path

import numpy as np
import pytest

from core.image.normalization import normalize_image
from core.image.operations import (
    CannyConfig,
    ContrastConfig,
    DenoiseConfig,
    ThresholdConfig,
    ThresholdMethod,
    compute_gradients,
    denoise,
    detect_edges,
    normalize_contrast,
    threshold,
    to_grayscale,
)
from core.models.image_document import ImageDocument
from core.models.normalized_image import NormalizedImage


def _document(pixels: np.ndarray) -> ImageDocument:
    return ImageDocument(pixels.astype(np.uint8), Path("a.png"), "PNG")


def _step(dark: int = 50, light: int = 200) -> np.ndarray:
    """A 100x100 image, dark on the left half and light on the right."""
    image = np.full((100, 100), light, dtype=np.uint8)
    image[:, :50] = dark
    return image


@pytest.mark.parametrize(
    ("source", "expected"),
    [((3000, 4000), (768, 1024)), ((4000, 3000), (1024, 768)), ((20, 30), (20, 30))],
)
def test_normalize_limits_longest_side_without_enlarging(
    source: tuple[int, int], expected: tuple[int, int]
) -> None:
    image = normalize_image(_document(np.zeros((*source, 3))), 1024)
    assert (image.height, image.width) == expected
    assert (image.source_height, image.source_width) == source
    assert not image.pixels.flags.writeable


def test_normalize_keeps_extremely_thin_image() -> None:
    image = normalize_image(_document(np.zeros((1, 5000, 3))), 100)
    assert (image.height, image.width) == (1, 100)


def test_normalize_averages_fine_detail() -> None:
    checkerboard = (np.indices((400, 400)).sum(axis=0) % 2 * 255)[:, :, np.newaxis]
    image = normalize_image(_document(np.repeat(checkerboard, 3, axis=2)), 100)
    np.testing.assert_allclose(image.pixels, 127.5, atol=1)


def test_normalize_places_transparency_on_white() -> None:
    image = normalize_image(_document(np.array([[[255, 0, 0, 0], [0, 0, 0, 128], [9, 8, 7, 255]]])))
    assert image.pixels[0].tolist() == [[255] * 3, [127] * 3, [9, 8, 7]]


def test_grayscale_weighs_colors_by_perceived_brightness() -> None:
    colors = np.array([[[255, 0, 0], [0, 255, 0], [0, 0, 255], [255] * 3]], dtype=np.uint8)
    gray = to_grayscale(NormalizedImage(colors, 4, 1))
    assert gray.tolist() == [[76, 150, 29, 255]]


def test_denoise_reduces_noise_and_keeps_edge() -> None:
    noise = np.random.default_rng(0).normal(0, 8, (100, 100))
    noisy = np.clip(_step() + noise, 0, 255).astype(np.uint8)
    result = denoise(noisy).astype(float)
    assert result[:, 5:40].std() < noisy[:, 5:40].std() / 2
    assert result[:, 50].mean() - result[:, 49].mean() > 140  # the original step is 150


def test_contrast_strengthens_faint_local_detail_up_to_its_limit() -> None:
    texture = np.random.default_rng(0).normal(60, 5, (200, 200)).astype(np.uint8)
    mild = normalize_contrast(texture, ContrastConfig(clip_limit=1.5)).std()
    strong = normalize_contrast(texture, ContrastConfig(clip_limit=4)).std()
    assert 1.2 * texture.std() < mild < strong


def test_contrast_keeps_flat_image_flat() -> None:
    assert np.ptp(normalize_contrast(np.full((64, 64), 90, dtype=np.uint8))) == 0


@pytest.mark.parametrize("method", [ThresholdMethod.FIXED, ThresholdMethod.OTSU])
def test_global_threshold_marks_dark_region(method: ThresholdMethod) -> None:
    mask = threshold(_step(), ThresholdConfig(method=method))
    assert (mask[:, :50] == 255).all()
    assert (mask[:, 50:] == 0).all()


def test_fixed_threshold_includes_its_level() -> None:
    row = np.array([[99, 100, 101]], dtype=np.uint8)
    config = ThresholdConfig(method=ThresholdMethod.FIXED, level=100)
    assert threshold(row, config).tolist() == [[255, 255, 0]]


def test_adaptive_threshold_finds_line_across_uneven_lighting() -> None:
    image = np.tile(np.linspace(60, 220, 200), (100, 1))
    image[50:52] -= 40
    image = image.astype(np.uint8)
    adaptive = threshold(image, ThresholdConfig(method=ThresholdMethod.ADAPTIVE))
    assert (adaptive[50:52] == 255).all()
    assert (adaptive[:40] == 0).all()
    # One global level cannot do this, which is why the adaptive method exists.
    assert (threshold(image, ThresholdConfig(method=ThresholdMethod.OTSU))[:40] == 255).any()


def test_canny_finds_one_thin_edge_at_the_step() -> None:
    edges = detect_edges(_step())
    assert set(np.unique(edges)) == {0, 255}
    inner = edges[5:-5]
    assert ((inner == 255).sum(axis=1) == 1).all()
    assert set(np.nonzero(inner)[1]) <= {49, 50}


def test_canny_thresholds_use_gradient_units() -> None:
    step = _step(100, 140)  # Sobel spreads a step of 40 over two pixels: 20 per pixel
    assert compute_gradients(step).magnitude.max() == pytest.approx(20)
    assert detect_edges(step, CannyConfig(low=19, high=19)).any()
    assert not detect_edges(step, CannyConfig(low=21, high=21)).any()


@pytest.mark.parametrize(
    ("slope", "angle"), [((3, 0), 0), ((0, 3), 90), ((-3, 0), 180), ((2, 2), 45)]
)
def test_gradients_measure_slope_and_direction(slope: tuple[int, int], angle: float) -> None:
    y, x = np.mgrid[0:20, 0:20]
    ramp = (128 + slope[0] * (x - 10) + slope[1] * (y - 10)).astype(np.uint8)
    gradients = compute_gradients(ramp)
    assert gradients.magnitude[10, 10] == pytest.approx(np.hypot(*slope))
    assert np.degrees(gradients.direction[10, 10]) == pytest.approx(angle)


@pytest.mark.parametrize("method", list(ThresholdMethod))
def test_flat_image_has_no_features(method: ThresholdMethod) -> None:
    flat = np.full((50, 50), 200, dtype=np.uint8)
    assert not threshold(flat, ThresholdConfig(method=method)).any()
    assert not detect_edges(flat).any()
    assert not compute_gradients(flat).magnitude.any()


OPERATIONS = [denoise, normalize_contrast, threshold, detect_edges, compute_gradients]


@pytest.mark.parametrize("operation", OPERATIONS)
def test_operations_accept_read_only_input_and_tiny_images(
    operation: Callable[[np.ndarray], object],
) -> None:
    for shape in ((1, 1), (1, 7), (40, 30)):
        gray = np.random.default_rng(0).integers(0, 256, shape, dtype=np.uint8)
        before = gray.copy()
        gray.flags.writeable = False
        operation(gray)
        np.testing.assert_array_equal(gray, before)


@pytest.mark.parametrize("operation", OPERATIONS)
@pytest.mark.parametrize(
    "image", [np.zeros((4, 4, 3), np.uint8), np.zeros((4, 4)), np.zeros((0, 4), np.uint8)]
)
def test_operations_reject_other_images(
    operation: Callable[[np.ndarray], object], image: np.ndarray
) -> None:
    with pytest.raises(ValueError, match="grayscale"):
        operation(image)


@pytest.mark.parametrize(
    "create",
    [
        lambda: DenoiseConfig(color_sigma=0),
        lambda: ContrastConfig(grid_size=0),
        lambda: ThresholdConfig(block_size=10),
        lambda: ThresholdConfig(level=256),
        lambda: CannyConfig(low=30, high=20),
    ],
)
def test_invalid_settings_are_rejected(create: Callable[[], object]) -> None:
    with pytest.raises(ValueError, match="must"):
        create()
