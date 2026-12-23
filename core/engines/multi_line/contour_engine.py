"""Contour-based multi-line art: the first, baseline strategy."""

from core.engines.multi_line.assembly import PathBuilder, build_result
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
from core.models.line_art import LineArtResult

ENGINE_ID = "contour/1"  # increase the number when the same settings give different results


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

    builder = PathBuilder(
        document, (image.width, image.height), config.line_width_percent, "contours"
    )
    paths = [builder.from_polyline(line) for line in lines]
    return build_result(document, ENGINE_ID, paths, notes, builder.bounds_margin)


def _denoise_config(detail: int) -> DenoiseConfig:
    # From 50 gray levels at detail 0 to 18 at detail 100; 30 in the middle.
    return DenoiseConfig(color_sigma=50 * (18 / 50) ** (detail / 100))


def _canny_config(detail: int) -> CannyConfig:
    # Equal slider steps change the threshold by equal ratios; 24 in the middle.
    high = 58 * (10 / 58) ** (detail / 100)
    return CannyConfig(low=0.4 * high, high=high)
