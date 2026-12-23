"""Contour-based multi-line art: the first, baseline strategy."""

from core.geometry.curve_fitting import fit_segments
from core.geometry.polyline import Polyline
from core.geometry.validation import find_problems
from core.image.edge_tracing import trace_edges
from core.image.normalization import normalize_image
from core.image.operations import (
    CannyConfig,
    DenoiseConfig,
    denoise,
    detect_edges,
    normalize_contrast,
    to_grayscale,
)
from core.models.contour_config import ContourConfig
from core.models.image_document import ImageDocument
from core.models.line_art import (
    CubicSegment,
    GenerationMode,
    LineArtResult,
    LineSegment,
    PathData,
    Point,
    Segment,
)

ENGINE_ID = "contour/1"  # increase the number when the same settings give different results

_FIT_TOLERANCE = 1.0  # working-resolution pixels
_BOUNDS_MARGIN = 2.0  # working-resolution pixels a fitted curve may swing past the border


class GenerationError(Exception):
    """Line art could not be generated correctly."""


def generate_contours(document: ImageDocument, config: ContourConfig) -> LineArtResult:
    """Draw the image's edges as smooth strokes.

    The result has no paths when the image contains no edges at the chosen settings.
    """
    image = normalize_image(document, config.working_size)
    gray = denoise(to_grayscale(image), _denoise_config(config.detail))
    edges = detect_edges(normalize_contrast(gray), _canny_config(config.detail))

    min_length = max(image.width, image.height) * config.min_length_percent / 100
    lines = [line for line in trace_edges(edges) if line.length >= min_length]
    notes = []
    if len(lines) > config.max_paths:
        notes.append(f"Only the {config.max_paths} longest of {len(lines)} lines were kept.")
        lines = sorted(lines, key=lambda line: line.length, reverse=True)[: config.max_paths]

    scale = (document.width / image.width, document.height / image.height)
    stroke_width = max(document.width, document.height) * config.line_width_percent / 100
    result = LineArtResult(
        width=document.width,
        height=document.height,
        mode=GenerationMode.MULTI_LINE,
        engine=ENGINE_ID,
        paths=tuple(_to_path(line, scale, stroke_width) for line in lines),
        notes=tuple(notes),
    )
    problems = find_problems(result, margin=_BOUNDS_MARGIN * max(scale))
    if problems:
        raise GenerationError("; ".join(problems[:5]))
    return result


def _denoise_config(detail: int) -> DenoiseConfig:
    # From 50 gray levels at detail 0 to 18 at detail 100; 30 in the middle.
    return DenoiseConfig(color_sigma=50 * (18 / 50) ** (detail / 100))


def _canny_config(detail: int) -> CannyConfig:
    # Equal slider steps change the threshold by equal ratios; 24 in the middle.
    high = 58 * (10 / 58) ** (detail / 100)
    return CannyConfig(low=0.4 * high, high=high)


def _to_path(line: Polyline, scale: tuple[float, float], stroke_width: float) -> PathData:
    def convert(point: Point) -> Point:
        # Pixel (0, 0) covers the area from 0 to 1, so its center is at 0.5.
        return (point[0] + 0.5) * scale[0], (point[1] + 0.5) * scale[1]

    start, segments = fit_segments(line, _FIT_TOLERANCE)
    converted: list[Segment] = []
    for segment in segments:
        if isinstance(segment, CubicSegment):
            points = (segment.control1, segment.control2, segment.end)
            converted.append(CubicSegment(*(convert(point) for point in points)))
        else:
            converted.append(LineSegment(convert(segment.end)))
    return PathData(convert(start), tuple(converted), line.closed, stroke_width, "contours")
