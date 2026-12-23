"""Tests for replacing polylines by curves."""

import numpy as np
import pytest

from core.geometry.curve_fitting import fit_segments
from core.geometry.polyline import Polyline
from core.models.line_art import CubicSegment, LineSegment, Point, Segment


def _sample(start: Point, segments: tuple[Segment, ...]) -> np.ndarray:
    points = [np.array([start])]
    for segment in segments:
        p0, p3 = points[-1][-1], np.array(segment.end)
        if isinstance(segment, CubicSegment):
            p1, p2 = np.array(segment.control1), np.array(segment.control2)
        else:
            p1, p2 = p0 + (p3 - p0) / 3, p0 + (p3 - p0) * 2 / 3
        t = np.linspace(0, 1, 50)[1:, np.newaxis]
        s = 1 - t
        points.append(s**3 * p0 + 3 * s * s * t * p1 + 3 * s * t * t * p2 + t**3 * p3)
    return np.vstack(points)


def _distances(points: np.ndarray, targets: np.ndarray) -> np.ndarray:
    return np.hypot(*(points[:, np.newaxis] - targets).transpose(2, 0, 1)).min(axis=1)


def _square() -> np.ndarray:
    side = np.arange(40.0)
    zero, full = np.zeros(40), np.full(40, 40.0)
    return np.vstack(
        [
            np.column_stack([side, zero]),
            np.column_stack([full, side]),
            np.column_stack([40 - side, full]),
            np.column_stack([zero, 40 - side]),
        ]
    )


def test_pixelated_diagonal_becomes_one_line() -> None:
    x = np.arange(100.0)
    points = np.column_stack([x, np.round(x * 0.37)])
    start, segments = fit_segments(Polyline(points, closed=False), 1.0)
    assert start == (0, 0)
    assert segments == (LineSegment((99, 37)),)


def test_square_keeps_four_sharp_corners() -> None:
    points = np.roll(_square(), 13, axis=0)  # start in the middle of a side
    start, segments = fit_segments(Polyline(points, closed=True), 1.0)
    assert all(isinstance(segment, LineSegment) for segment in segments)
    assert sorted(segment.end for segment in segments) == [(0, 0), (0, 40), (40, 0), (40, 40)]
    assert segments[-1].end == start


def test_circle_becomes_few_smooth_curves() -> None:
    angles = np.linspace(0, 2 * np.pi, 250, endpoint=False)
    points = np.round(np.column_stack([np.cos(angles), np.sin(angles)]) * 40)
    start, segments = fit_segments(Polyline(points, closed=True), 1.0)
    assert all(isinstance(segment, CubicSegment) for segment in segments)
    assert len(segments) <= 8
    assert segments[-1].end == start
    np.testing.assert_allclose(np.hypot(*_sample(start, segments).T), 40, atol=1.5)
    for before, after in zip(segments, segments[1:] + segments[:1], strict=True):
        arriving = np.subtract(before.end, before.control2)
        leaving = np.subtract(after.control1, before.end)
        cosine = arriving @ leaving / np.hypot(*arriving) / np.hypot(*leaving)
        assert cosine == pytest.approx(1)


@pytest.mark.parametrize("closed", [False, True])
def test_fit_stays_close_to_irregular_lines(closed: bool) -> None:
    rng = np.random.default_rng(3)
    for _ in range(40):
        steps = rng.normal(0, 0.35, 150).cumsum()
        points = np.column_stack([np.cos(steps), np.sin(steps)]).cumsum(axis=0)
        if closed:
            points -= np.linspace(0, 1, 150)[:, np.newaxis] * (points[-1] - points[0])
            points = points[:-1]
        start, segments = fit_segments(Polyline(points, closed), 1.0)
        curve = _sample(start, segments)
        assert np.isfinite(curve).all()
        assert _distances(points, curve).max() < 3
        assert _distances(curve, points).max() < 3
        assert closed is (segments[-1].end == start)


@pytest.mark.parametrize("count", [2, 3, 4, 5])
@pytest.mark.parametrize("closed", [False, True])
def test_tiny_lines_are_supported(count: int, closed: bool) -> None:
    points = np.array([[0, 0], [1, 0], [2, 1], [1, 2], [0, 1]], dtype=float)[:count]
    start, segments = fit_segments(Polyline(points, closed), 0.1)
    assert np.isfinite(_sample(start, segments)).all()
    assert segments[-1].end == (start if closed else tuple(points[-1]))


def test_loop_smaller_than_tolerance_keeps_its_extent() -> None:
    points = np.array([[1, 0], [2, 1], [1, 2], [0, 1]], dtype=float)
    curve = _sample(*fit_segments(Polyline(points, closed=True), 1.0))
    assert np.ptp(curve, axis=0).max() > 1
