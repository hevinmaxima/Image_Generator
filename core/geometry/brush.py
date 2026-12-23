"""Strokes whose width changes along the way, like those of a brush or pen.

Lines get thinner toward open ends, and swell slightly at irregular places in between. The same
line always gets the same shape.
"""

from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray

from core.geometry.flattening import flatten
from core.models.line_art import GenerationMode, LineArtResult, PathData
from core.models.line_style import LineStyle

type Points = NDArray[np.float64]

# Lengths are multiples of the line's full width.
_TAPER_LENGTH = 22.0
_SWELL_LENGTH = 45.0
_KNOT_SPACING = 6.0
_SWELL = 0.35  # relative change of the width at full effect
_THINNEST = 0.12  # relative width of the tips at full effect
_TAPER_KNOTS = np.array([0.0, 0.08, 0.2, 0.4, 0.65, 1.0])
_END_POINTS = 7  # on the half circle around an open end
_MAX_MITER = 1.6  # keeps sharp corners from growing spikes


@dataclass(frozen=True, eq=False)
class BrushStroke:
    points: Points  # along the center, shaped (count, 2)
    widths: Points  # at each point
    closed: bool  # the last point then repeats the first


def uses_brush(result: LineArtResult, style: LineStyle) -> bool:
    """A single-line drawing always stays an even line, because it must remain one stroke."""
    return style.brush > 0 and result.mode is not GenerationMode.SINGLE_LINE


def make_brush_stroke(path: PathData, style: LineStyle, scale: float = 1.0) -> BrushStroke:
    """Give a path its varying width. The scale tells how much it will be enlarged."""
    points = flatten(path.start, path.segments, scale)
    steps = np.hypot(*np.diff(points, axis=0).T)
    points = points[np.concatenate([[True], steps > 0])]
    position = np.concatenate([[0], np.cumsum(steps[steps > 0])])
    length = position[-1]
    width = path.stroke_width * style.thickness / 100
    effect = style.brush / 100

    # Straight lines have only two points, but the width needs some in between.
    knots = [position, np.linspace(0, length, 2 + int(length / (_KNOT_SPACING * width)))]
    taper = min(_TAPER_LENGTH * width, length / 2)
    if not path.closed:
        knots += [_TAPER_KNOTS * taper, length - _TAPER_KNOTS * taper]
    where = np.unique(np.concatenate(knots).clip(0, length))
    where = where[np.concatenate([[True], np.diff(where) > 1e-6 * length])]
    x, y = (np.interp(where, position, axis) for axis in points.T)

    # The start position decides where a line swells, so that neighbors differ.
    phase = (path.start[0] * 12.9898 + path.start[1] * 78.233) % (2 * np.pi)
    waves = max(1, round(length / (_SWELL_LENGTH * width)))
    factor = 1 + effect * _SWELL * np.sin(2 * np.pi * waves * where / length + phase)
    if not path.closed:
        rise = np.clip(np.minimum(where, length - where) / taper, 0, 1)
        factor *= 1 - effect * (1 - _THINNEST) * (1 - np.sin(rise * np.pi / 2))
    return BrushStroke(np.column_stack([x, y]), width * factor, path.closed)


def outline(stroke: BrushStroke) -> list[Points]:
    """Return the stroke's border as closed rings, to be filled by the nonzero rule."""
    points = stroke.points
    if stroke.closed:
        before = np.vstack([points[-2], points[:-1]])
        after = np.vstack([points[1:], points[1]])
    else:
        before = np.vstack([points[0], points[:-1]])
        after = np.vstack([points[1:], points[-1]])
    arriving, leaving = _units(points - before), _units(after - points)
    if not stroke.closed:
        arriving[0], leaving[-1] = leaving[0], arriving[-1]
    direction = _units(arriving + leaving)
    # Around a corner, the border has to be farther away to keep the width.
    miter = 1 / np.maximum((direction * leaving).sum(axis=1), 1 / _MAX_MITER)
    normal = np.column_stack([-direction[:, 1], direction[:, 0]])
    offset = normal * (stroke.widths / 2 * miter)[:, np.newaxis]
    left, right = points + offset, (points - offset)[::-1]
    if stroke.closed:
        return [left[:-1], right[:-1]]
    end = _round_end(points[-1], normal[-1], stroke.widths[-1] / 2)
    start = _round_end(points[0], -normal[0], stroke.widths[0] / 2)
    return [np.vstack([left, end, right, start])]


def _round_end(center: Points, side: Points, radius: float) -> Points:
    """Return a half circle from the given side around the end of a line to the other side."""
    outward = np.array([side[1], -side[0]])
    angles = np.linspace(0, np.pi, _END_POINTS + 2)[1:-1, np.newaxis]
    return center + radius * (np.cos(angles) * side + np.sin(angles) * outward)


def _units(vectors: Points) -> Points:
    lengths = np.hypot(*vectors.T)
    return vectors / np.maximum(lengths, 1e-12)[:, np.newaxis]
