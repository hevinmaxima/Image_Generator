"""Contour-based multi-line art: the first, baseline strategy."""

from core.engines.assembly import PathBuilder, build_result
from core.image.normalization import normalize_image
from core.image.outlines import find_outlines
from core.models.contour_config import ContourConfig
from core.models.emphasis_config import NO_EMPHASIS, EmphasisConfig
from core.models.image_document import ImageDocument
from core.models.line_art import LineArtResult
from core.timing import stage

ENGINE_ID = "contour/3"  # increase the number when the same settings give different results


def generate_contours(
    document: ImageDocument, config: ContourConfig, emphasis: EmphasisConfig = NO_EMPHASIS
) -> LineArtResult:
    """Draw the image's edges as smooth strokes.

    The result has no paths when the image contains no edges at the chosen settings.
    """
    image = normalize_image(document, config.working_size)
    outlines = find_outlines(image, config.detail, emphasis).kept

    min_length = max(image.width, image.height) * config.min_length_percent / 100
    lines = [outline for outline in outlines if outline.line.length >= min_length]
    notes = []
    if len(lines) > config.max_paths:
        notes.append(f"Only the {config.max_paths} longest of {len(lines)} lines were kept.")
        lines = sorted(lines, key=lambda item: item.line.length, reverse=True)[: config.max_paths]

    builder = PathBuilder(
        document, (image.width, image.height), config.line_width_percent, "contours"
    )
    with stage("Fit curves"):
        # Lines of the subject are drawn wider than those of the background.
        focus = emphasis.subject_focus / 100
        paths = [
            builder.from_polyline(item.line, 1 + focus * (0.8 * item.importance - 0.3))
            for item in lines
        ]
    return build_result(document, ENGINE_ID, paths, notes, builder.bounds_margin)
