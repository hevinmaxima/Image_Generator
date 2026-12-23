"""Flow lines: curved strokes along local structure, denser in dark and detailed areas."""

import numpy as np

from core.engines.assembly import PathBuilder, build_result
from core.engines.multi_line.shading_image import measure_shading_focus, prepare_shading_image
from core.geometry.streamlines import place_streamlines
from core.image.operations import denoise
from core.image.tone import estimate_orientation, measure_darkness, measure_edge_strength
from core.models.emphasis_config import NO_EMPHASIS, EmphasisConfig
from core.models.image_document import ImageDocument
from core.models.line_art import LineArtResult
from core.models.shading_config import FlowConfig, spacing_percent
from core.timing import stage

ENGINE_ID = "flow/3"  # increase the number when the same settings give different results

_MIN_WEIGHT = 0.2  # lighter areas stay empty
_SMOOTHING = 2.0  # working-resolution pixels


def generate_flow(
    document: ImageDocument, config: FlowConfig, emphasis: EmphasisConfig = NO_EMPHASIS
) -> LineArtResult:
    """Draw evenly spaced strokes that follow the shapes in the image."""
    gray = denoise(prepare_shading_image(document))
    size = max(gray.shape)
    weight = measure_darkness(gray, _SMOOTHING)
    weight += config.edge_emphasis * measure_edge_strength(gray, _SMOOTHING)
    weight = np.clip(weight, 0, 1) * measure_shading_focus(document, gray.shape, emphasis)
    # Ink per area is line width divided by spacing, so spacing is the inverse of the weight.
    closest = size * spacing_percent(config.density) / 100
    spacing = np.full(gray.shape, np.inf, dtype=np.float32)
    np.divide(closest, weight, out=spacing, where=weight >= _MIN_WEIGHT)

    lines, is_limited = place_streamlines(
        estimate_orientation(gray).doubled,
        spacing,
        min_length=size * config.min_length_percent / 100,
        max_length=size * config.max_length_percent / 100,
        max_lines=config.max_paths,
        seed=config.seed,
    )
    notes = [f"Stopped at the limit of {config.max_paths} flow lines."] if is_limited else []
    builder = PathBuilder(document, gray.shape[::-1], config.line_width_percent, "flow")
    with stage("Fit curves"):
        paths = [builder.from_polyline(line) for line in lines]
    return build_result(document, ENGINE_ID, paths, notes, builder.bounds_margin)
