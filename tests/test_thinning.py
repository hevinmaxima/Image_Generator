"""Tests for topology-preserving thinning."""

import cv2
import numpy as np
import pytest

from core.image.thinning import thin


def _topology(mask: np.ndarray) -> tuple[int, int]:
    """Return the number of connected shapes, and of background regions around and in them."""
    padded = np.pad(mask, 1)
    shapes = cv2.connectedComponents(padded, connectivity=8)[0] - 1
    background = cv2.connectedComponents(255 - padded, connectivity=4)[0] - 1
    return shapes, background


def test_thick_bar_becomes_centered_line() -> None:
    mask = np.zeros((40, 100), np.uint8)
    mask[15:22, 10:90] = 255
    y, x = np.nonzero(thin(mask))
    assert len(np.unique(x)) == len(x)
    assert len(x) > 70
    np.testing.assert_allclose(y, 18, atol=1)


def test_one_pixel_line_is_unchanged() -> None:
    mask = np.zeros((30, 30), np.uint8)
    mask[10, 3:27] = 255
    np.testing.assert_array_equal(thin(mask), mask)


@pytest.mark.parametrize("seed", range(6))
def test_connections_and_holes_are_preserved(seed: int) -> None:
    noise = np.random.default_rng(seed).integers(0, 256, (90, 120), dtype=np.uint8)
    smooth = cv2.GaussianBlur(noise, (0, 0), 0.6 + seed / 2)
    mask = np.where(smooth > np.median(smooth), 255, 0).astype(np.uint8)
    result = thin(mask)
    assert _topology(result) == _topology(mask)
    assert not (result & ~mask).any()
    np.testing.assert_array_equal(thin(result), result)


def test_small_shapes_do_not_vanish() -> None:
    for size in (1, 2, 3):
        mask = np.zeros((9, 9), np.uint8)
        mask[3 : 3 + size, 3 : 3 + size] = 255
        assert thin(mask).any()
    assert not thin(np.zeros((5, 5), np.uint8)).any()


def test_other_arrays_are_rejected() -> None:
    with pytest.raises(ValueError, match="mask"):
        thin(np.zeros((4, 4)))
