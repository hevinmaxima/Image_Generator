"""Approximate curves by points, for measuring."""

from collections.abc import Iterable

import numpy as np
from numpy.typing import NDArray

from core.models.line_art import CubicSegment, Point, Segment

_SAMPLES_PER_CURVE = 8


def flatten(start: Point, segments: Iterable[Segment]) -> NDArray[np.float64]:
    """Return points along the segments, shaped (count, 2)."""
    t = np.linspace(0, 1, _SAMPLES_PER_CURVE + 1)[1:, np.newaxis]
    s = 1 - t
    basis = np.hstack([s**3, 3 * s * s * t, 3 * s * t * t, t**3])
    parts = [np.array([start], dtype=np.float64)]
    for segment in segments:
        if isinstance(segment, CubicSegment):
            control = np.array([start, segment.control1, segment.control2, segment.end])
            parts.append(basis @ control)
        else:
            parts.append(np.array([segment.end], dtype=np.float64))
        start = segment.end
    return np.vstack(parts)


def measure_length(points: NDArray[np.float64]) -> float:
    return float(np.hypot(*np.diff(points, axis=0).T).sum())


def count_crossings(lines: Iterable[NDArray[np.float64]]) -> int:
    """Count the places where straight pieces of the given lines properly cross.

    Lines that only share an end point or lie on top of each other do not count.
    """
    pieces = [np.hstack([points[:-1], points[1:]]) for points in lines if len(points) > 1]
    if not pieces:
        return 0
    piece = np.vstack(pieces)
    left = np.minimum(piece[:, 0], piece[:, 2])
    order = np.argsort(left, kind="stable")
    piece, left = piece[order], left[order]
    right = np.maximum(piece[:, 0], piece[:, 2])
    # Sorted by left edge, a piece can only meet the following ones that start before it ends.
    reach = np.searchsorted(left, right, side="right") - np.arange(len(piece)) - 1
    count = 0
    active = np.flatnonzero(reach > 0)
    step = 1
    while len(active):
        count += int(_cross(piece[active], piece[active + step]).sum())
        step += 1
        active = active[reach[active] >= step]
    return count


def _cross(first: NDArray[np.float64], second: NDArray[np.float64]) -> NDArray[np.bool_]:
    a, b, c, d = first[:, :2], first[:, 2:], second[:, :2], second[:, 2:]

    def side(
        p: NDArray[np.float64], q: NDArray[np.float64], r: NDArray[np.float64]
    ) -> NDArray[np.float64]:
        return (q[:, 0] - p[:, 0]) * (r[:, 1] - p[:, 1]) - (q[:, 1] - p[:, 1]) * (r[:, 0] - p[:, 0])

    return (side(a, b, c) * side(a, b, d) < -1e-12) & (side(c, d, a) * side(c, d, b) < -1e-12)
