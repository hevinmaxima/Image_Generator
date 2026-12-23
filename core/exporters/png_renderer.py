"""Draw line art as pixels, from the same geometry as the SVG export.

OpenCV draws thick lines up to three pixels too wide. Therefore only center lines are drawn with
it, and the ink follows from each pixel's distance to them. This also gives round line ends.
"""

import math
from collections import defaultdict

import cv2
import numpy as np
from numpy.typing import NDArray
from PIL import Image

from core.geometry.flattening import flatten
from core.models.line_art import LineArtResult

_LARGE = 4000  # pixels; from here on, lines are wide enough for less oversampling
_FRACTION_BITS = 4  # OpenCV takes coordinates in sixteenths of a pixel
_STRIP_HEIGHT = 256  # output rows drawn at once, to limit memory


def output_size(result: LineArtResult, longest_side: int) -> tuple[int, int]:
    """Return the width and height with the drawing's proportions."""
    scale = longest_side / max(result.width, result.height)
    return max(1, round(result.width * scale)), max(1, round(result.height * scale))


def render_image(result: LineArtResult, longest_side: int, transparent: bool) -> Image.Image:
    """Return black lines on white, or on a transparent background."""
    width, height = output_size(result, longest_side)
    oversampling = 4 if longest_side < _LARGE else 2  # the average gives smooth edges
    scale = np.array([width / result.width, height / result.height]) * oversampling
    lines = defaultdict(list)  # by half the line width, in fine pixels
    for path in result.paths:
        points = flatten(path.start, path.segments, float(scale.max())) * scale - 0.5
        lines[path.stroke_width * float(scale.mean()) / 2].append(points)

    ink = np.empty((height, width), dtype=np.uint8)
    for top in range(0, height, _STRIP_HEIGHT):
        rows = min(_STRIP_HEIGHT, height - top)
        fine = np.zeros((rows * oversampling, width * oversampling), dtype=np.float32)
        for reach, group in lines.items():
            np.maximum(fine, _draw(group, reach, top * oversampling, fine.shape), out=fine)
        strip = cv2.resize(fine, (width, rows), interpolation=cv2.INTER_AREA)
        ink[top : top + rows] = np.rint(strip * 255)
    if not transparent:
        return Image.fromarray(255 - ink)
    pixels = np.zeros((height, width, 4), dtype=np.uint8)
    pixels[:, :, 3] = ink
    return Image.fromarray(pixels)


def _draw(
    lines: list[NDArray[np.float64]], reach: float, top: int, shape: tuple[int, int]
) -> NDArray[np.float32]:
    """Return the ink from 0 to 1 for rows starting at `top`."""
    margin = math.ceil(reach) + 1  # lines just outside also leave ink inside
    first, last = top - margin, top + shape[0] + margin
    canvas = np.full((last - first, shape[1] + 2 * margin), 255, dtype=np.uint8)
    is_empty = True
    for points in lines:
        if points[:, 1].max() >= first and points[:, 1].min() <= last:
            shifted = (points + (margin, -first)) * (1 << _FRACTION_BITS)
            pixels = np.rint(shifted).astype(np.int32)
            cv2.polylines(canvas, [pixels], False, 0, 1, cv2.LINE_8, _FRACTION_BITS)
            is_empty = False
    if is_empty:
        return np.zeros(shape, dtype=np.float32)
    distance = cv2.distanceTransform(canvas, cv2.DIST_L2, cv2.DIST_MASK_PRECISE)
    inner = distance[margin : margin + shape[0], margin : margin + shape[1]]
    # A line thinner than one fine pixel is drawn paler instead of vanishing.
    return np.clip(reach + 0.5 - inner, 0, min(1.0, 2 * reach))
