"""Replace dense polylines by few line and cubic Bezier segments.

Corners are found first and kept sharp. Between corners, straight stretches become one line, and
the rest is fitted with smoothly joined cubic curves (Schneider's algorithm, "An Algorithm for
Automatically Fitting Digitized Curves", 1990), split until they stay within the tolerance.
"""

import numpy as np
from numpy.typing import NDArray

from core.geometry.polyline import Polyline
from core.models.line_art import CubicSegment, LineSegment, Point, Segment

type Points = NDArray[np.float64]

_CORNER_REACH = 6  # points on each side used to measure a turn
_CORNER_COSINE = np.cos(np.radians(55))  # sharper turns than this are corners
_TANGENT_REACH = 4  # points used to estimate the direction of a noisy pixel line
_FIT_ATTEMPTS = 4
_SMOOTHING = np.array([1, 2, 3, 2, 1]) / 9


def fit_segments(
    line: Polyline,
    tolerance: float,
    start_direction: Points | None = None,
    end_direction: Points | None = None,
) -> tuple[Point, tuple[Segment, ...]]:
    """Return a start point and segments following the line.

    The line is lightly smoothed first to remove pixel steps. The result stays within about
    `tolerance` of that smoothed line.

    The directions, unit vectors pointing into the line, are for open lines that continue another
    line. They are estimated from the points when missing.
    """
    points = line.points
    if len(points) < 2:
        raise ValueError("A line needs at least two points")
    corners = _find_corners(points, line.closed)
    if line.closed:
        if len(corners) == 0:
            ring = _smooth(points, closed=True)
            ring = np.vstack([ring, ring[:1]])
            tangent = _unit(
                ring[min(_TANGENT_REACH, len(ring) - 1)] - ring[-1 - _TANGENT_REACH :][0]
            )
            return _point(ring[0]), tuple(_fit_curves(ring, tangent, -tangent, tolerance))
        points = np.roll(points, -corners[0], axis=0)
        points = np.vstack([points, points[:1]])
        corners = corners[1:] - corners[0]

    bounds = [0, *corners, len(points) - 1]
    segments: list[Segment] = []
    for first, last in zip(bounds[:-1], bounds[1:], strict=True):
        piece = _smooth(points[first : last + 1], closed=False)
        is_loop = np.array_equal(piece[0], piece[-1])
        if not is_loop and _distance_to_chord(piece).max() <= tolerance:
            segments.append(LineSegment(_point(piece[-1])))
        else:
            start, end = _end_tangent(piece), _end_tangent(piece[::-1])
            if first == 0 and start_direction is not None:
                start = start_direction
            if last == len(points) - 1 and end_direction is not None:
                end = end_direction
            segments += _fit_curves(piece, start, end, tolerance)
    return _point(points[0]), tuple(segments)


def _find_corners(points: Points, closed: bool) -> NDArray[np.int64]:
    """Return the indices of sharp turns, at most one per neighborhood."""
    reach = _CORNER_REACH
    if len(points) < 2 * reach + 1:
        return np.array([], dtype=np.int64)
    if closed:
        before = points - np.roll(points, reach, axis=0)
        after = np.roll(points, -reach, axis=0) - points
        first_index = 0
    else:
        before = points[reach:-reach] - points[: -2 * reach]
        after = points[2 * reach :] - points[reach:-reach]
        first_index = reach
    lengths = np.hypot(*before.T) * np.hypot(*after.T)
    cosines = (before * after).sum(axis=1) / np.maximum(lengths, 1e-9)

    corners: list[int] = []
    for index in np.argsort(cosines, kind="stable"):
        if cosines[index] >= _CORNER_COSINE:
            break
        gaps = [abs(index - other) for other in corners]
        if closed:
            gaps = [min(gap, len(points) - gap) for gap in gaps]
        if all(gap > reach for gap in gaps):
            corners.append(int(index))
    return np.array(sorted(corners), dtype=np.int64) + first_index


def _smooth(points: Points, closed: bool) -> Points:
    """Average neighboring points. The ends of an open line stay in place."""
    if len(points) < 5:
        return points
    if closed:
        padded = np.vstack([points[-2:], points, points[:2]])
    else:
        padded = np.vstack(
            [2 * points[0] - points[2:0:-1], points, 2 * points[-1] - points[-2:-4:-1]]
        )
    smooth = np.column_stack([np.convolve(axis, _SMOOTHING, mode="valid") for axis in padded.T])
    if not closed:
        smooth[[0, -1]] = points[[0, -1]]  # exactly, so that adjoining pieces still meet
    return smooth


def _fit_curves(points: Points, start: Points, end: Points, tolerance: float) -> list[Segment]:
    """Fit curves leaving along `start` and arriving against `end` (both point inward)."""
    segments: list[Segment] = []
    pending = [(points, start, end)]
    while pending:
        points, start, end = pending.pop()
        if len(points) == 2:
            segments.append(LineSegment(_point(points[1])))
            continue
        control, split = _fit_curve(points, start, end, tolerance)
        if control is not None:
            segments.append(CubicSegment(*(_point(row) for row in control[1:])))
            continue
        reach = min(_TANGENT_REACH, split, len(points) - 1 - split)
        tangent = _unit(points[split - reach] - points[split + reach])
        pending.append((points[split:], -tangent, end))
        pending.append((points[: split + 1], start, tangent))
    return segments


def _fit_curve(
    points: Points, start: Points, end: Points, tolerance: float
) -> tuple[Points | None, int]:
    """Return control points, or None and the index where the line should be split."""
    steps = np.hypot(*np.diff(points, axis=0).T)
    u = np.concatenate([[0], np.cumsum(steps)])
    u /= u[-1]
    split = len(points) // 2
    for _ in range(_FIT_ATTEMPTS):
        control = _least_squares(points, u, start, end)
        offsets = _evaluate(control, u) - points
        errors = (offsets**2).sum(axis=1)
        worst = int(errors.argmax())
        split = min(max(worst, 1), len(points) - 2)
        if errors[worst] <= tolerance**2:
            if np.ptp(control, axis=0).max() > 1e-9:
                return control, split
            return None, len(points) // 2  # a tiny loop must not collapse to a point
        if errors[worst] > (4 * tolerance) ** 2:
            break
        u = _improve_parameters(control, u, offsets)
    return None, split


def _least_squares(points: Points, u: Points, start: Points, end: Points) -> Points:
    """Find the handle lengths that bring the curve closest to the points."""
    first, last = points[0], points[-1]
    v = 1 - u
    b1, b2 = 3 * u * v**2, 3 * u**2 * v
    fixed = np.outer(v**3 + b1, first) + np.outer(b2 + u**3, last)
    rest = points - fixed
    a1, a2 = np.outer(b1, start), np.outer(b2, end)
    c11, c12, c22 = (a1 * a1).sum(), (a1 * a2).sum(), (a2 * a2).sum()
    x1, x2 = (a1 * rest).sum(), (a2 * rest).sum()
    determinant = c11 * c22 - c12 * c12
    chord = float(np.hypot(*(last - first)))
    span = max(chord, float(np.ptp(points, axis=0).max()))
    length1 = length2 = 0.0
    if determinant > 1e-9:
        length1 = (x1 * c22 - x2 * c12) / determinant
        length2 = (c11 * x2 - c12 * x1) / determinant
    # Negative or very long handles would create kinks and loops.
    if not (1e-3 * span < length1 < 3 * span and 1e-3 * span < length2 < 3 * span):
        length1 = length2 = chord / 3
    return np.array([first, first + start * length1, last + end * length2, last])


def _evaluate(control: Points, u: Points) -> Points:
    v = 1 - u
    basis = np.column_stack([v**3, 3 * u * v**2, 3 * u**2 * v, u**3])
    return basis @ control


def _improve_parameters(control: Points, u: Points, offsets: Points) -> Points:
    """Move each parameter toward the curve point nearest to its data point (Newton step)."""
    first = 3 * np.diff(control, axis=0)
    second = 2 * np.diff(first, axis=0)
    v = 1 - u
    slope = np.column_stack([v**2, 2 * u * v, u**2]) @ first
    bend = np.column_stack([v, u]) @ second
    numerator = (offsets * slope).sum(axis=1)
    denominator = (slope**2).sum(axis=1) + (offsets * bend).sum(axis=1)
    step = np.divide(numerator, denominator, out=np.zeros_like(u), where=np.abs(denominator) > 1e-9)
    improved = np.clip(u - step, 0, 1)
    improved[0], improved[-1] = 0, 1
    return np.maximum.accumulate(improved)


def _end_tangent(points: Points) -> Points:
    return _unit(points[min(_TANGENT_REACH, len(points) - 1)] - points[0])


def _distance_to_chord(points: Points) -> Points:
    chord = points[-1] - points[0]
    offsets = points - points[0]
    length = np.hypot(*chord)
    if length < 1e-9:
        return np.hypot(*offsets.T)
    return np.abs(offsets[:, 0] * chord[1] - offsets[:, 1] * chord[0]) / length


def _unit(vector: Points) -> Points:
    length = np.hypot(*vector)
    return vector / length if length > 1e-9 else np.array([1.0, 0.0])


def _point(row: Points) -> Point:
    return float(row[0]), float(row[1])
