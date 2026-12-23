"""Hatching: straight parallel strokes whose density follows tone."""

import numpy as np

from core.engines.assembly import PathBuilder, build_result
from core.engines.multi_line.shading_image import measure_shading_focus, prepare_shading_image
from core.geometry.hatching import hatch_lines
from core.image.tone import measure_darkness
from core.models.emphasis_config import NO_EMPHASIS, EmphasisConfig
from core.models.image_document import ImageDocument
from core.models.line_art import LineArtResult, LineSegment
from core.models.shading_config import HatchingConfig, spacing_percent

ENGINE_ID = "hatching/2"  # increase the number when the same settings give different results

_SMOOTHING = 3.0  # working-resolution pixels; avoids strokes broken up by fine texture
_CROSS_START = 0.5  # darkness from which cross-hatching begins


def generate_hatching(
    document: ImageDocument, config: HatchingConfig, emphasis: EmphasisConfig = NO_EMPHASIS
) -> LineArtResult:
    """Shade the image with straight strokes, leaving light areas empty."""
    gray = prepare_shading_image(document)
    size = max(gray.shape)
    darkness = measure_darkness(gray, _SMOOTHING)
    darkness = darkness * measure_shading_focus(document, gray.shape, emphasis)
    spacing = size * spacing_percent(config.density) / 100
    min_length = size * config.min_length_percent / 100
    strokes = hatch_lines(darkness, spacing, config.angle, min_length)
    if config.cross:
        shadows = np.clip((darkness - _CROSS_START) / (1 - _CROSS_START), 0, 1)
        crossing = hatch_lines(shadows, spacing, config.angle + 90, min_length)
        strokes = np.concatenate([strokes, crossing])

    notes = []
    if len(strokes) > config.max_paths:
        notes.append(f"Only the {config.max_paths} longest of {len(strokes)} strokes were kept.")
        lengths = np.hypot(*(strokes[:, 1] - strokes[:, 0]).T)
        strokes = strokes[np.sort(np.argsort(-lengths, kind="stable")[: config.max_paths])]
    builder = PathBuilder(document, gray.shape[::-1], config.line_width_percent, "hatching")
    paths = [
        builder.from_segments(tuple(start), [LineSegment(tuple(end))], closed=False)
        for start, end in strokes.tolist()
    ]
    return build_result(document, ENGINE_ID, paths, notes, builder.bounds_margin)
