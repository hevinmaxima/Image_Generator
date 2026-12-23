"""Steps shared by all generation engines."""

from collections.abc import Iterable, Sequence
from dataclasses import replace

from core.geometry.curve_fitting import fit_segments
from core.geometry.polyline import Polyline
from core.geometry.validation import find_problems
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

FIT_TOLERANCE = 1.0  # working-resolution pixels
_BOUNDS_MARGIN = 2.0  # working-resolution pixels a fitted curve may swing past the border


class GenerationError(Exception):
    """Line art could not be generated. The message is suitable for showing to the user."""


class PathBuilder:
    """Converts working-resolution geometry to paths in source coordinates."""

    def __init__(
        self,
        document: ImageDocument,
        working_size: tuple[int, int],
        line_width_percent: float,
        layer: str,
    ) -> None:
        self._scale = (document.width / working_size[0], document.height / working_size[1])
        self._stroke_width = max(document.width, document.height) * line_width_percent / 100
        self._layer = layer

    @property
    def bounds_margin(self) -> float:
        return _BOUNDS_MARGIN * max(self._scale)

    def from_polyline(self, line: Polyline, width_factor: float = 1.0) -> PathData:
        """Fit lines and curves to dense points."""
        path = self.from_segments(*fit_segments(line, FIT_TOLERANCE), closed=line.closed)
        return replace(path, stroke_width=path.stroke_width * width_factor)

    def from_segments(self, start: Point, segments: Iterable[Segment], closed: bool) -> PathData:
        converted: list[Segment] = []
        for segment in segments:
            if isinstance(segment, CubicSegment):
                points = (segment.control1, segment.control2, segment.end)
                converted.append(CubicSegment(*(self._convert(point) for point in points)))
            else:
                converted.append(LineSegment(self._convert(segment.end)))
        return PathData(
            self._convert(start), tuple(converted), closed, self._stroke_width, self._layer
        )

    def _convert(self, point: Point) -> Point:
        # Pixel (0, 0) covers the area from 0 to 1, so its center is at 0.5.
        return (point[0] + 0.5) * self._scale[0], (point[1] + 0.5) * self._scale[1]


def build_result(
    document: ImageDocument,
    engine: str,
    paths: Iterable[PathData],
    notes: Sequence[str],
    bounds_margin: float,
) -> LineArtResult:
    """Create a result, or raise GenerationError if its geometry is invalid."""
    result = LineArtResult(
        width=document.width,
        height=document.height,
        mode=GenerationMode.MULTI_LINE,
        engine=engine,
        paths=tuple(paths),
        notes=tuple(notes),
    )
    problems = find_problems(result, margin=bounds_margin)
    if problems:
        raise GenerationError("The drawing is invalid: " + "; ".join(problems[:5]))
    return result
