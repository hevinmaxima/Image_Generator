"""Structural checks of generated line art."""

import math

from core.models.line_art import CubicSegment, LineArtResult, PathData, Point
from core.timing import stage

_SAMPLES = (0.25, 0.5, 0.75)


@stage("Validate")
def find_problems(result: LineArtResult, margin: float = 0.0) -> list[str]:
    """Describe every invalid path. Points may lie outside the canvas by up to `margin`."""
    problems = []
    for index, path in enumerate(result.paths):
        points = _sample(path)
        if not path.segments:
            problems.append(f"Path {index} has no segments")
        elif not all(math.isfinite(value) for point in _all_points(path) for value in point):
            problems.append(f"Path {index} has invalid coordinates")
        elif not all(
            -margin <= x <= result.width + margin and -margin <= y <= result.height + margin
            for x, y in points
        ):
            problems.append(f"Path {index} leaves the canvas")
        elif all(point == points[0] for point in points):
            problems.append(f"Path {index} has no length")
        elif path.closed and path.segments[-1].end != path.start:
            problems.append(f"Path {index} is closed but does not end at its start")
    return problems


def _all_points(path: PathData) -> list[Point]:
    points = [path.start]
    for segment in path.segments:
        if isinstance(segment, CubicSegment):
            points += [segment.control1, segment.control2]
        points.append(segment.end)
    return points


def _sample(path: PathData) -> list[Point]:
    points = [path.start]
    for segment in path.segments:
        if isinstance(segment, CubicSegment):
            p0, p1, p2, p3 = points[-1], segment.control1, segment.control2, segment.end
            for t in _SAMPLES:
                s = 1 - t
                a, b, c, d = s**3, 3 * s * s * t, 3 * s * t * t, t**3
                points.append(
                    (
                        a * p0[0] + b * p1[0] + c * p2[0] + d * p3[0],
                        a * p0[1] + b * p1[1] + c * p2[1] + d * p3[1],
                    )
                )
        points.append(segment.end)
    return points
