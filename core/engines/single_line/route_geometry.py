"""Turn a planned route into smooth curves without changing its order or connections.

Every line is fitted once, with its end points fixed. Retraced sections reuse exactly the same
curve, so that both passes coincide. Where the route runs straight on from one line to the next,
both get the same direction. Connectors bend into the lines that they join.
"""

import numpy as np

from core.engines.single_line.network import Points
from core.engines.single_line.route_planner import RoutePlan, SectionKind
from core.geometry.curve_fitting import fit_segments
from core.geometry.polyline import Polyline
from core.models.line_art import CubicSegment, LineSegment, Point, Segment
from core.timing import stage

type _LineEnd = tuple[int, int]  # line number, and 0 for its start or 1 for its end

_DIRECTION_POINTS = 6
_SMOOTH_COSINE = np.cos(np.radians(50))  # sharper turns stay corners
_CONNECTOR_COSINE = np.cos(np.radians(100))  # connectors may bend further into a line
_HANDLE = 1 / 3  # of the connector's length


@stage("Fit curves")
def fit_route(plan: RoutePlan, tolerance: float, size: tuple[int, int]) -> list[list[Segment]]:
    """Return the segments of each section, in drawing order.

    The curves stay within about `tolerance` of the lightly smoothed pixel lines, and connectors
    stay inside the image of the given width and height.
    """
    connectors = {item.line for item in plan.sections if item.kind is SectionKind.CONNECTOR}
    directions = _choose_directions(plan, connectors)
    fitted: dict[int, tuple[Point, list[Segment]]] = {}
    result = []
    for section in plan.sections:
        if section.line not in fitted:
            points = section.points[::-1] if section.is_reversed else section.points
            start, end = (directions.get((section.line, side)) for side in (0, 1))
            if section.line in connectors:
                segments = [_connect(points, start, end, size)]
            else:
                line = Polyline(points, closed=False)
                segments = list(fit_segments(line, tolerance, start, end)[1])
            fitted[section.line] = (_point(points[0]), segments)
        start_point, segments = fitted[section.line]
        result.append(_reverse(start_point, segments) if section.is_reversed else segments)
    return result


def _choose_directions(plan: RoutePlan, connectors: set[int]) -> dict[_LineEnd, Points]:
    """Find a common direction for lines that continue each other, pointing into each line."""
    sections = plan.sections
    passages = list(zip(sections[:-1], sections[1:], strict=True))
    if plan.is_closed:
        passages.append((sections[-1], sections[0]))
    directions: dict[_LineEnd, Points] = {}
    # Lines of the image come first, because connectors have to adapt to them.
    passages.sort(key=lambda pair: sum(item.line in connectors for item in pair))
    for before, after in passages:
        if before.line == after.line:
            continue  # turning back at a dead end
        arriving, leaving = -_direction(before.points[::-1]), _direction(after.points)
        cosine = arriving @ leaving
        count = (before.line in connectors) + (after.line in connectors)
        if cosine < (_CONNECTOR_COSINE if count == 1 else _SMOOTH_COSINE):
            continue
        before_end = (before.line, 0 if before.is_reversed else 1)
        after_end = (after.line, 1 if after.is_reversed else 0)
        if count == 1:
            if before.line in connectors:
                directions.setdefault(before_end, -directions.get(after_end, leaving))
            else:
                directions.setdefault(after_end, -directions.get(before_end, -arriving))
        elif before_end not in directions and after_end not in directions:
            common = (arriving + leaving) / np.hypot(*(arriving + leaving))
            directions[before_end], directions[after_end] = -common, common
    return directions


def _connect(
    points: Points, start: Points | None, end: Points | None, size: tuple[int, int]
) -> Segment:
    first, last = points
    if start is None and end is None:
        return LineSegment(_point(last))
    chord = last - first
    length = np.hypot(*chord)
    start = chord / length if start is None else start
    end = -chord / length if end is None else end
    limits = np.array(size) - 0.5
    controls = (first + start * length * _HANDLE, last + end * length * _HANDLE)
    # A curve never leaves the area spanned by its control points.
    control1, control2 = (_point(np.clip(control, -0.5, limits)) for control in controls)
    return CubicSegment(control1, control2, _point(last))


def _reverse(start: Point, segments: list[Segment]) -> list[Segment]:
    ends = [start, *(segment.end for segment in segments[:-1])]
    return [
        CubicSegment(segment.control2, segment.control1, end)
        if isinstance(segment, CubicSegment)
        else LineSegment(end)
        for segment, end in zip(reversed(segments), reversed(ends), strict=True)
    ]


def _direction(points: Points) -> Points:
    vector = points[min(_DIRECTION_POINTS, len(points) - 1)] - points[0]
    if not vector.any():
        vector = points[1] - points[0]  # a tiny loop
    return vector / np.hypot(*vector)


def _point(row: Points) -> Point:
    return float(row[0]), float(row[1])
