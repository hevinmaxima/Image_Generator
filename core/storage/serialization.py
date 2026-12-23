"""Convert settings and drawings to JSON and back.

Everything is validated when read, because project files can be damaged or edited.
"""

import json
from dataclasses import asdict
from typing import Any

from core.models.contour_config import ContourConfig
from core.models.emphasis_config import NO_EMPHASIS, EmphasisConfig
from core.models.line_art import (
    CubicSegment,
    GenerationMode,
    LineArtResult,
    LineSegment,
    PathData,
    Segment,
    SingleLineReport,
)
from core.models.multi_line_config import MultiLineConfig
from core.models.project import ProjectConfig
from core.models.shading_config import FlowConfig, HatchingConfig
from core.models.single_line_config import RouteCosts, SingleLineConfig

_SHADING = {"flow": FlowConfig, "hatching": HatchingConfig}


def config_to_json(config: ProjectConfig) -> str:
    if isinstance(config, SingleLineConfig):
        return json.dumps({"mode": GenerationMode.SINGLE_LINE, **asdict(config)})
    shading = None
    for name, kind in _SHADING.items():
        if isinstance(config.shading, kind):
            shading = {"kind": name, **asdict(config.shading)}
    contours = None if config.contours is None else asdict(config.contours)
    data = {
        "mode": GenerationMode.MULTI_LINE,
        "contours": contours,
        "shading": shading,
        "emphasis": asdict(config.emphasis),
    }
    return json.dumps(data)


def config_from_json(text: str) -> ProjectConfig:
    """Raises ValueError, TypeError, or KeyError for invalid data."""
    data = json.loads(text)
    mode = GenerationMode(data.pop("mode"))
    # Projects from before some of these settings existed were made without them.
    values = asdict(NO_EMPHASIS) | data.pop("emphasis", {})
    if values["subject_area"] is not None:
        values["subject_area"] = tuple(map(float, values["subject_area"]))
    emphasis = EmphasisConfig(**values)
    if mode is GenerationMode.SINGLE_LINE:
        costs = RouteCosts(**data.pop("costs"))
        return SingleLineConfig(**data, costs=costs, emphasis=emphasis)
    contours, shading = data["contours"], data["shading"]
    return MultiLineConfig(
        contours=None if contours is None else ContourConfig(**contours),
        shading=None if shading is None else _SHADING[shading.pop("kind")](**shading),
        emphasis=emphasis,
    )


def result_to_json(result: LineArtResult) -> str:
    """Segments are stored as flat lists: two numbers for a line, and six for a curve."""
    data = {
        "width": result.width,
        "height": result.height,
        "mode": result.mode,
        "engine": result.engine,
        "notes": result.notes,
        "report": None if result.report is None else asdict(result.report),
        "paths": [
            {
                "start": path.start,
                "segments": [_flatten(segment) for segment in path.segments],
                "closed": path.closed,
                "stroke_width": path.stroke_width,
                "layer": path.layer,
            }
            for path in result.paths
        ],
    }
    return json.dumps(data, separators=(",", ":"))


def result_from_json(text: str) -> LineArtResult:
    """Raises ValueError, TypeError, or KeyError for invalid data."""
    data = json.loads(text)
    report = data["report"]
    if report is not None:
        lists = {name: tuple(map(str, report[name])) for name in ("errors", "warnings")}
        report = SingleLineReport(**{**report, **lists})
    return LineArtResult(
        width=int(data["width"]),
        height=int(data["height"]),
        mode=GenerationMode(data["mode"]),
        engine=str(data["engine"]),
        paths=tuple(_read_path(path) for path in data["paths"]),
        notes=tuple(map(str, data["notes"])),
        report=report,
    )


def _flatten(segment: Segment) -> tuple[float, ...]:
    if isinstance(segment, CubicSegment):
        return (*segment.control1, *segment.control2, *segment.end)
    return segment.end


def _read_path(data: dict[str, Any]) -> PathData:
    x, y = map(float, data["start"])
    return PathData(
        start=(x, y),
        segments=tuple(_read_segment(values) for values in data["segments"]),
        closed=bool(data["closed"]),
        stroke_width=float(data["stroke_width"]),
        layer=str(data["layer"]),
    )


def _read_segment(values: list[float]) -> Segment:
    numbers = [float(value) for value in values]
    if len(numbers) == 2:
        return LineSegment((numbers[0], numbers[1]))
    a, b, c, d, e, f = numbers
    return CubicSegment((a, b), (c, d), (e, f))
