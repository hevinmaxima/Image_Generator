"""The structural lines that both generation modes start from."""

from dataclasses import dataclass

import cv2
import numpy as np

from core.geometry.polyline import Polyline
from core.image.edge_tracing import trace_edges
from core.image.importance import measure_importance
from core.image.operations import (
    CannyConfig,
    DenoiseConfig,
    Gradients,
    Mask,
    compute_gradients,
    denoise,
    detect_edges,
    detect_gradient_edges,
    normalize_contrast,
    to_grayscale,
)
from core.image.tone import FloatMap
from core.models.emphasis_config import NO_EMPHASIS, EmphasisConfig
from core.models.normalized_image import NormalizedImage
from core.timing import stage

# Color changes in photos are much weaker than brightness changes between the same areas.
_COLOR_WEIGHT = 4.0

# Sizes are relative to the image's longest side.
_SURROUND = 0.02  # size of the neighborhood that is examined for texture
_FAR_LINE = 0.12  # lines that reach this far are never texture, unless they are tangles
_TANGLE = 0.2  # tangles reach less far than this share of their length; a circle has 0.45
_BACKGROUND_REACH = 0.08  # at full focus, smaller lines vanish from the farthest background


@dataclass(frozen=True, eq=False)
class Outline:
    line: Polyline  # in pixels
    importance: float  # mean along the line, from 0 (background) to 1 (likely subject)


@dataclass(frozen=True, eq=False)
class Outlines:
    kept: list[Outline]
    omitted_length: float  # of lines left out as texture or background

    def to_mask(self, image: NormalizedImage) -> Mask:
        """Return the pixels of all kept lines."""
        mask = np.zeros((image.height, image.width), dtype=np.uint8)
        for outline in self.kept:
            x, y = outline.line.points.astype(np.int64).T
            mask[y, x] = 255
        return mask


def find_outlines(
    image: NormalizedImage, detail: int, emphasis: EmphasisConfig = NO_EMPHASIS
) -> Outlines:
    """Trace edges, leaving out texture and unimportant background.

    Detail 0 keeps only the strongest edges, and 100 also keeps faint ones.
    """
    strength, edges = _detect(image, detail, emphasis.color_edges)
    lines = trace_edges(edges)
    if emphasis.texture_reduction == emphasis.subject_focus == 0:
        return Outlines([Outline(line, 0.5) for line in lines], 0.0)
    importance = measure_importance(image, emphasis.subject_area)
    return _select(lines, strength, importance, emphasis)


@stage("Find edges")
def _detect(image: NormalizedImage, detail: int, use_color: bool) -> tuple[FloatMap, Mask]:
    """Return the edge strength of every pixel, and a mask of thin edges."""
    gray = normalize_contrast(denoise(to_grayscale(image), _denoise_config(detail)))
    config = _canny_config(detail)
    if not use_color:
        return compute_gradients(gray).magnitude, detect_edges(gray, config)
    gradients = _add_color_gradients(compute_gradients(gray), image)
    return gradients.magnitude, detect_gradient_edges(gradients, config)


def _add_color_gradients(gradients: Gradients, image: NormalizedImage) -> Gradients:
    """Use the change in color wherever it is stronger than the change in brightness."""
    dx, dy = gradients.dx.copy(), gradients.dy.copy()
    strongest = dx**2 + dy**2
    colors = cv2.cvtColor(image.pixels, cv2.COLOR_RGB2LAB)
    for channel in (1, 2):  # green to red, and blue to yellow
        smooth = denoise(colors[:, :, channel].copy(), DenoiseConfig(color_sigma=20))
        # JPEG files store color coarsely, which would show up as false edges.
        change = compute_gradients(cv2.GaussianBlur(smooth, (0, 0), 1))
        x, y = _COLOR_WEIGHT * change.dx, _COLOR_WEIGHT * change.dy
        is_stronger = x**2 + y**2 > strongest
        dx[is_stronger], dy[is_stronger] = x[is_stronger], y[is_stronger]
        strongest = np.maximum(strongest, x**2 + y**2)
    return Gradients(dx, dy)


@stage("Select lines")
def _select(
    lines: list[Polyline], strength: FloatMap, importance: FloatMap, emphasis: EmphasisConfig
) -> Outlines:
    """Drop lines that do not stand out from their surroundings (surround suppression).

    In fur or foliage, every edge has equally strong edges all around it. The outline of an
    object, or an eye, is much stronger than what surrounds it.
    """
    size = max(strength.shape)
    focus = emphasis.subject_focus / 100
    surroundings = _measure_surroundings(strength, _SURROUND * size)
    strength = cv2.dilate(strength, np.ones((3, 3), dtype=np.uint8))  # tolerate a pixel's offset
    # Practically no line is dropped at 1.6, and hardly any texture is left at 4.2.
    sensitivity = 1.6 + 0.026 * emphasis.texture_reduction if emphasis.texture_reduction else 0.0

    kept, omitted = [], 0.0
    for line in lines:
        x, y = line.points.astype(np.int64).T
        value = float(importance[y, x].mean())
        reach = float(np.hypot(*np.ptp(line.points, axis=0)))
        clutter = float(surroundings[y, x].mean() / max(strength[y, x].mean(), 1e-6))
        # The subject may keep more of its detail, and the background less.
        is_texture = clutter * sensitivity * (1 + focus * (0.6 - 1.2 * value)) > 1
        min_reach = focus * _BACKGROUND_REACH * (1 - value) ** 2 * size
        is_clear = reach >= max(_FAR_LINE * size, _TANGLE * line.length)
        if (is_texture and not is_clear) or reach < min_reach:
            omitted += line.length
        else:
            kept.append(Outline(line, value))
    return Outlines(kept, omitted)


def _measure_surroundings(strength: FloatMap, radius: float) -> FloatMap:
    """Average the edge strength around each pixel, without its immediate vicinity."""
    outer, inner = max(1.6 * radius, 0.5), max(0.4 * radius, 0.1)
    # Subtracting a narrow average from a wide one, by their areas, leaves a ring.
    ring = cv2.GaussianBlur(strength, (0, 0), outer) * outer**2
    ring -= cv2.GaussianBlur(strength, (0, 0), inner) * inner**2
    return np.maximum(ring, 0) / (outer**2 - inner**2)


def _denoise_config(detail: int) -> DenoiseConfig:
    # From 50 gray levels at detail 0 to 18 at detail 100; 30 in the middle.
    return DenoiseConfig(color_sigma=50 * (18 / 50) ** (detail / 100))


def _canny_config(detail: int) -> CannyConfig:
    # Equal slider steps change the threshold by equal ratios; 24 in the middle.
    high = 58 * (10 / 58) ** (detail / 100)
    return CannyConfig(low=0.4 * high, high=high)
