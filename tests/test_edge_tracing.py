"""Tests for tracing thin edges."""

import cv2
import numpy as np

from core.image.edge_tracing import trace_edges


def _mask(height: int = 60, width: int = 60) -> np.ndarray:
    return np.zeros((height, width), dtype=np.uint8)


def test_line_becomes_one_ordered_stroke() -> None:
    mask = _mask()
    mask[20, 0:60] = 255  # touches both borders
    (line,) = trace_edges(mask)
    assert not line.closed
    assert line.length == 59
    assert sorted(line.points[[0, -1]].tolist()) == [[0, 20], [59, 20]]
    assert (np.abs(np.diff(line.points[:, 0])) == 1).all()


def test_circle_becomes_one_closed_loop() -> None:
    mask = _mask()
    cv2.circle(mask, (30, 30), 20, 255, 1)
    (line,) = trace_edges(mask)
    assert line.closed
    radii = np.hypot(*(line.points - 30).T)
    np.testing.assert_allclose(radii, 20, atol=1)
    assert len(np.unique(line.points, axis=0)) == len(line.points)


def test_crossing_lines_become_two_straight_strokes() -> None:
    mask = _mask()
    mask[30, 5:55] = 255
    mask[5:55, 30] = 255
    lines = trace_edges(mask)
    assert sorted(line.length for line in lines) == [49, 49]
    assert all(np.ptp(line.points, axis=0).min() == 0 for line in lines)


def test_side_branch_does_not_interrupt_main_stroke() -> None:
    mask = _mask()
    mask[30, 5:55] = 255
    mask[31:50, 20] = 255
    assert max(line.length for line in trace_edges(mask)) == 49


def test_every_edge_pixel_is_traced_in_dense_noise() -> None:
    noise = np.random.default_rng(0).integers(0, 256, (80, 80), dtype=np.uint8)
    mask = cv2.Canny(noise, 300, 600)
    traced = np.zeros_like(mask)
    for line in trace_edges(mask):
        x, y = line.points.astype(int).T
        traced[y, x] = 255
        steps = np.abs(np.diff(line.points, axis=0)).max(axis=1)
        assert (steps == 1).all()
    neighbors = cv2.filter2D((mask > 0).astype(np.uint8), -1, np.ones((3, 3)), borderType=0)
    np.testing.assert_array_equal(traced > 0, (mask > 0) & (neighbors > 1))


def test_empty_mask_and_isolated_pixel_give_no_lines() -> None:
    mask = _mask()
    assert trace_edges(mask) == []
    mask[10, 10] = 255
    assert trace_edges(mask) == []
