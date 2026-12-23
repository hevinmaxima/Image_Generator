"""Steps shared by all multi-line strategies."""

from collections.abc import Iterable, Sequence

import cv2

from core.geometry.curve_fitting import fit_segments
from core.geometry.polyline import Polyline
from core.geometry.validation import find_problems
from core.image.normalization import DEFAULT_WORKING_SIZE, normalize_image
from core.image.operations import GrayImage, to_grayscale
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
    """Line art could not be generated correctly."""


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

    def from_polyline(self, line: Polyline) -> PathData:
        """Fit lines and curves to dense points."""
        return self.from_segments(*fit_segments(line, FIT_TOLERANCE), closed=line.closed)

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
        raise GenerationError("; ".join(problems[:5]))
    return result


def prepare_shading_image(document: ImageDocument) -> GrayImage:
    """Return a grayscale image with a fixed longest side.

    Small images are enlarged, because stroke spacing needs a fine enough grid.
    """
    gray = to_grayscale(normalize_image(document, DEFAULT_WORKING_SIZE))
    height, width = gray.shape
    scale = DEFAULT_WORKING_SIZE / max(height, width)
    if scale <= 1:
        return gray
    size = (max(1, round(width * scale)), max(1, round(height * scale)))
    return cv2.resize(gray, size, interpolation=cv2.INTER_LINEAR)
