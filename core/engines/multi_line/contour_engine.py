"""Contour-based multi-line art: the first, baseline strategy."""

from core.engines.assembly import PathBuilder, build_result
from core.image.edge_tracing import trace_edges
from core.image.normalization import normalize_image
from core.image.outlines import detect_outlines
from core.models.contour_config import ContourConfig
from core.models.image_document import ImageDocument
from core.models.line_art import LineArtResult
from core.timing import stage

ENGINE_ID = "contour/1"  # increase the number when the same settings give different results


def generate_contours(document: ImageDocument, config: ContourConfig) -> LineArtResult:
    """Draw the image's edges as smooth strokes.

    The result has no paths when the image contains no edges at the chosen settings.
    """
    image = normalize_image(document, config.working_size)
    edges = detect_outlines(image, config.detail)

    min_length = max(image.width, image.height) * config.min_length_percent / 100
    lines = [line for line in trace_edges(edges) if line.length >= min_length]
    notes = []
    if len(lines) > config.max_paths:
        notes.append(f"Only the {config.max_paths} longest of {len(lines)} lines were kept.")
        lines = sorted(lines, key=lambda line: line.length, reverse=True)[: config.max_paths]

    builder = PathBuilder(
        document, (image.width, image.height), config.line_width_percent, "contours"
    )
    with stage("Fit curves"):
        paths = [builder.from_polyline(line) for line in lines]
    return build_result(document, ENGINE_ID, paths, notes, builder.bounds_margin)
