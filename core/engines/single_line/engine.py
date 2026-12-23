"""Entry point of the Single Continuous Line mode."""

from collections import Counter
from dataclasses import replace
from itertools import pairwise

from core.engines.assembly import FIT_TOLERANCE, GenerationError, PathBuilder
from core.engines.single_line.route_geometry import fit_route
from core.engines.single_line.route_planner import RoutePlan, SectionKind, plan_image_route
from core.exporters.single_line_validation import PRIMARY_LAYER, find_single_line_errors
from core.exporters.svg_parser import parse_path_data
from core.exporters.svg_path import to_svg_path_data
from core.geometry.flattening import count_crossings, flatten, measure_length
from core.image.normalization import normalize_image
from core.models.image_document import ImageDocument
from core.models.line_art import (
    GenerationMode,
    LineArtResult,
    PathData,
    ReportStatus,
    SingleLineReport,
)
from core.models.single_line_config import SingleLineConfig
from core.timing import stage

ENGINE_ID = "single-line/3"  # increase the number when the same settings give different results


def generate_single_line(document: ImageDocument, config: SingleLineConfig) -> LineArtResult:
    """Draw the image's outlines as one uninterrupted line.

    Raises GenerationError if there is nothing to draw, or if the drawing turns out not to be
    one continuous line. Such a drawing is never returned.
    """
    image = normalize_image(document, config.working_size)
    plan = plan_image_route(image, config)
    size = (image.width, image.height)
    sections = fit_route(plan, FIT_TOLERANCE, size)

    builder = PathBuilder(document, size, config.line_width_percent, PRIMARY_LAYER)
    first = plan.sections[0].points[0]
    path = builder.from_segments(
        (float(first[0]), float(first[1])),
        [segment for section in sections for segment in section],
        closed=plan.is_closed,
    )
    result = LineArtResult(
        width=document.width,
        height=document.height,
        mode=GenerationMode.SINGLE_LINE,
        engine=ENGINE_ID,
        paths=(path,),
        notes=plan.warnings,
    )
    errors = find_single_line_errors(result, builder.bounds_margin)
    scale = max(document.width, document.height) / max(size)
    report = _measure(plan, path, [len(section) for section in sections], scale, errors)
    if report.status is ReportStatus.FAILURE:
        raise GenerationError(
            "The result is not one continuous line and was discarded: " + "; ".join(errors[:3])
        )
    return replace(result, report=report)


@stage("Measure report")
def _measure(
    plan: RoutePlan, path: PathData, segment_counts: list[int], scale: float, errors: list[str]
) -> SingleLineReport:
    # Cut the finished path into the route's sections again, to measure what is really drawn.
    bounds = [0]
    for count in segment_counts:
        bounds.append(bounds[-1] + count)
    starts = [path.start, *(segment.end for segment in path.segments)]
    lines = [flatten(starts[a], path.segments[a:b]) for a, b in pairwise(bounds)]
    lengths = [measure_length(line) for line in lines]
    kinds = [section.kind for section in plan.sections]
    connectors = [
        length for length, kind in zip(lengths, kinds, strict=True) if kind is SectionKind.CONNECTOR
    ]
    visible = [
        line for line, kind in zip(lines, kinds, strict=True) if kind is not SectionKind.RETRACED
    ]
    meetings = Counter(tuple(line[end].tolist()) for line in visible for end in (0, -1))
    parsed = parse_path_data(to_svg_path_data(path)) if not errors else None
    return SingleLineReport(
        move_commands=parsed.move_commands if parsed else 0,
        subpaths=len(parsed.subpaths) if parsed else 0,
        point_count=len(starts),
        path_length=sum(lengths),
        retraced_length=sum(
            length
            for length, kind in zip(lengths, kinds, strict=True)
            if kind is SectionKind.RETRACED
        ),
        connector_count=len(connectors),
        connector_length=sum(connectors),
        longest_connector=max(connectors, default=0.0),
        intersections=count_crossings(visible) + sum(n > 2 for n in meetings.values()),
        joined_components=plan.joined_components,
        omitted_length=plan.omission.length * scale,
        suppressed_length=plan.suppressed_length * scale,
        errors=tuple(errors),
        warnings=plan.warnings,
    )
