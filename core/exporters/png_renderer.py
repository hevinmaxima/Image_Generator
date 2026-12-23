"""Draw line art as pixels, from the same geometry as the SVG export.

OpenCV draws thick lines up to three pixels too wide. Therefore every line is put together from
short filled pieces, joined by disks, with corrected sizes. This also gives round line ends, and
lines may change their width.
"""

import cv2
import numpy as np
from numpy.typing import NDArray
from PIL import Image

from core.geometry.brush import BrushStroke, make_brush_stroke, uses_brush
from core.geometry.flattening import flatten
from core.models.line_art import LineArtResult, PathData
from core.models.line_style import LineStyle

_LARGE = 4000  # pixels; from here on, lines are wide enough for less oversampling
_FRACTION_BITS = 4  # OpenCV takes coordinates in sixteenths of a pixel
_STRIP_HEIGHT = 256  # output rows drawn at once, to limit memory


def output_size(result: LineArtResult, longest_side: int) -> tuple[int, int]:
    """Return the width and height with the drawing's proportions."""
    scale = longest_side / max(result.width, result.height)
    return max(1, round(result.width * scale)), max(1, round(result.height * scale))


def render_image(
    result: LineArtResult, longest_side: int, transparent: bool, style: LineStyle | None = None
) -> Image.Image:
    """Return the lines on white, or on a transparent background."""
    style = style or LineStyle()
    width, height = output_size(result, longest_side)
    oversampling = 4 if longest_side < _LARGE else 2  # the average gives smooth edges
    scale = np.array([width / result.width, height / result.height]) * oversampling
    make = make_brush_stroke if uses_brush(result, style) else _make_even_stroke
    strokes = [_enlarge(make(path, style, float(scale.max())), scale) for path in result.paths]
    strokes.sort(key=_darkness)  # where lines cross, the darker one wins

    ink = np.empty((height, width), dtype=np.uint8)
    for top in range(0, height, _STRIP_HEIGHT):
        rows = min(_STRIP_HEIGHT, height - top)
        fine = np.zeros((rows * oversampling, width * oversampling), dtype=np.uint8)
        for stroke in strokes:
            _draw(fine, stroke, top * oversampling)
        ink[top : top + rows] = cv2.resize(fine, (width, rows), interpolation=cv2.INTER_AREA)

    if transparent:
        pixels = np.empty((height, width, 4), dtype=np.uint8)
        pixels[:, :, :3] = style.rgb
        pixels[:, :, 3] = ink
        return Image.fromarray(pixels)
    if style.color == "#000000":
        return Image.fromarray(255 - ink)
    return Image.composite(
        Image.new("RGB", (width, height), style.color),
        Image.new("RGB", (width, height), "white"),
        Image.fromarray(ink),
    )


def _make_even_stroke(path: PathData, style: LineStyle, scale: float) -> BrushStroke:
    points = flatten(path.start, path.segments, scale)
    width = path.stroke_width * style.thickness / 100
    return BrushStroke(points, np.full(len(points), width), path.closed)


def _enlarge(stroke: BrushStroke, scale: NDArray[np.float64]) -> BrushStroke:
    return BrushStroke(
        stroke.points * scale - 0.5, stroke.widths * float(scale.mean()), stroke.closed
    )


def _darkness(stroke: BrushStroke) -> float:
    """Lines thinner than one fine pixel are drawn paler instead of wider."""
    return min(1.0, float(stroke.widths.mean()))


def _draw(canvas: NDArray[np.uint8], stroke: BrushStroke, top: int) -> None:
    """Draw the part of a stroke that lies on a canvas whose first row is `top`."""
    margin = stroke.widths.max() / 2 + 1
    rows = stroke.points[:, 1] - top
    low, high = np.minimum(rows[:-1], rows[1:]), np.maximum(rows[:-1], rows[1:])
    chosen = np.flatnonzero((high >= -margin) & (low <= len(canvas) + margin))
    if len(chosen) == 0:
        return
    ink = round(255 * _darkness(stroke))
    unit = 1 << _FRACTION_BITS
    centers = stroke.points - (0, top)
    radii = np.maximum(stroke.widths / 2 - 0.5, 0)  # OpenCV fills half a pixel too much

    start, end = centers[chosen], centers[chosen + 1]
    along = end - start
    along /= np.maximum(np.hypot(*along.T), 1e-9)[:, np.newaxis]
    across = np.column_stack([-along[:, 1], along[:, 0]])
    first = across * radii[chosen, np.newaxis]
    last = across * radii[chosen + 1, np.newaxis]
    corners = np.stack([start + first, end + last, end - last, start - first], axis=1)
    for piece in np.rint(corners * unit).astype(np.int32):
        cv2.fillConvexPoly(canvas, piece, ink, cv2.LINE_8, _FRACTION_BITS)

    joints = np.union1d(chosen, chosen + 1)
    disks = np.rint(np.column_stack([centers[joints], radii[joints]]) * unit).astype(int)
    for x, y, radius in disks.tolist():
        cv2.circle(canvas, (x, y), radius, ink, cv2.FILLED, cv2.LINE_8, _FRACTION_BITS)
