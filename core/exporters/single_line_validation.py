"""Strict checks that a result really is one continuous line."""

import math

from core.exporters.svg_parser import find_continuity_errors, parse_path_data
from core.exporters.svg_path import to_svg_path_data
from core.geometry.validation import find_problems
from core.models.line_art import GenerationMode, LineArtResult, LineSegment
from core.timing import stage

PRIMARY_LAYER = "single_line"  # any other layer is decoration and not part of the claim

_ROUNDING = 0.006  # SVG coordinates have two decimals


@stage("Validate")
def find_single_line_errors(result: LineArtResult, margin: float = 0.0) -> list[str]:
    """Explain why the drawing is not one valid, uninterrupted line. Empty means that it is.

    Points may lie outside the canvas by up to `margin`.
    """
    if result.mode is not GenerationMode.SINGLE_LINE:
        return ["The drawing was not generated in single-line mode"]
    primary = [path for path in result.paths if path.layer == PRIMARY_LAYER]
    if len(primary) != 1:
        return [f"The drawing has {len(primary)} main paths instead of one"]
    path = primary[0]
    errors = find_problems(result, margin)
    if errors:
        return errors

    previous = path.start
    for segment in path.segments:
        if isinstance(segment, LineSegment) and segment.end == previous:
            errors.append("The line contains a segment without length")
            break
        previous = segment.end

    # Check what will be written, not only what is in memory.
    data = to_svg_path_data(path)
    continuity = find_continuity_errors(data)
    if continuity:
        return errors + continuity
    written = parse_path_data(data).subpaths[0].points
    expected = [path.start, *(segment.end for segment in path.segments)]
    if len(written) != len(expected) or any(
        math.dist(a, b) > 2 * _ROUNDING for a, b in zip(written, expected, strict=True)
    ):
        errors.append("The SVG path differs from the drawing")
    return errors
