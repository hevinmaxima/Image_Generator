"""Find out where the subject of an image is.

The user can mark it. Otherwise it is estimated from three hints: subjects differ in color from
the image's border, are in focus, and are rarely at the edge. This finds most clear subjects, but
it does not know what matters to people. In a portrait, bright clothes can outweigh the face.
"""

import cv2
import numpy as np

from core.image.tone import FloatMap
from core.models.emphasis_config import Area
from core.models.normalized_image import NormalizedImage
from core.timing import stage

_MAP_SIZE = 128  # pixels; only rough areas matter
_BORDER = 0.06  # of the longest side
_BORDER_COLORS = 5
_MIN_COLOR_SHARE = 0.04  # rarer border colors may belong to a subject that touches the edge
_MARKED_FALLOFF = 0.05  # of the longest side; softens the border of a marked area
_COLOR_WEIGHT, _FOCUS_WEIGHT, _CENTER_WEIGHT = 0.55, 0.2, 0.25


@stage("Find subject")
def measure_importance(
    image: NormalizedImage, area: Area | None = None, shape: tuple[int, int] | None = None
) -> FloatMap:
    """Return a smooth map from 0 (background) to 1 (subject).

    An area marked by the user replaces the estimate. The map has the given height and width, or
    those of the image.
    """
    rows, columns = shape or (image.height, image.width)
    if area is not None:
        return _from_area(area, rows, columns)
    scale = _MAP_SIZE / max(image.width, image.height)
    width, height = max(8, round(image.width * scale)), max(8, round(image.height * scale))
    small = cv2.resize(image.pixels, (width, height), interpolation=cv2.INTER_AREA)

    y, x = np.mgrid[0:height, 0:width].astype(np.float32)
    across = (x - (width - 1) / 2) / (0.38 * width)
    down = (y - (height - 1) / 2) / (0.42 * height)
    center = np.exp(-(across**2 + down**2) / 2)

    combined = (
        _COLOR_WEIGHT * _measure_color_difference(small)
        + _FOCUS_WEIGHT * _measure_focus(image, (width, height))
        + _CENTER_WEIGHT * center
    ) * (0.4 + 0.6 * center)
    smooth = cv2.GaussianBlur(combined.astype(np.float32), (0, 0), 3)
    smooth = (smooth - smooth.min()) / max(float(np.ptp(smooth)), 1e-6)
    return cv2.resize(smooth, (columns, rows), interpolation=cv2.INTER_LINEAR)


def _from_area(area: Area, rows: int, columns: int) -> FloatMap:
    left, top, right, bottom = area
    x = (np.arange(columns, dtype=np.float32) + 0.5)[np.newaxis]
    y = (np.arange(rows, dtype=np.float32) + 0.5)[:, np.newaxis]
    outside_x = np.maximum(np.maximum(left * columns - x, x - right * columns), 0)
    outside_y = np.maximum(np.maximum(top * rows - y, y - bottom * rows), 0)
    distance = np.hypot(outside_x, outside_y) / (_MARKED_FALLOFF * max(rows, columns))
    return np.exp(-(distance**2)).astype(np.float32)


def _measure_color_difference(small: np.ndarray) -> FloatMap:
    """Rate how much each pixel differs from the main colors along the border."""
    colors = cv2.cvtColor(small.astype(np.float32) / 255, cv2.COLOR_RGB2LAB)
    margin = max(2, round(_BORDER * max(small.shape)))
    is_border = np.ones(small.shape[:2], dtype=bool)
    is_border[margin:-margin, margin:-margin] = False
    samples = colors[is_border]
    cv2.setRNGSeed(0)  # the same image must always give the same map
    criteria = (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_COUNT, 30, 0.5)
    count = min(_BORDER_COLORS, len(samples))
    _, labels, centers = cv2.kmeans(samples, count, None, criteria, 2, cv2.KMEANS_PP_CENTERS)
    shares = np.bincount(labels.ravel(), minlength=count) / len(labels)
    common = centers[shares > _MIN_COLOR_SHARE]
    distances = np.linalg.norm(colors[:, :, np.newaxis] - common, axis=3).min(axis=2)
    return _normalize(cv2.GaussianBlur(distances.astype(np.float32), (0, 0), 4), minimum=12)


def _measure_focus(image: NormalizedImage, size: tuple[int, int]) -> FloatMap:
    gray = cv2.cvtColor(image.pixels, cv2.COLOR_RGB2GRAY).astype(np.float32)
    fine = np.abs(gray - cv2.GaussianBlur(gray, (0, 0), 2))
    fine = cv2.resize(fine, size, interpolation=cv2.INTER_AREA)
    return _normalize(cv2.GaussianBlur(fine, (0, 0), 5), minimum=2)


def _normalize(values: FloatMap, minimum: float) -> FloatMap:
    """Scale to 0..1. The minimum keeps nearly even images from being exaggerated."""
    return np.clip(values / max(float(np.percentile(values, 97)), minimum), 0, 1)
