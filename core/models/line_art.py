"""Generated vector line art."""

from dataclasses import dataclass
from enum import StrEnum

type Point = tuple[float, float]


class GenerationMode(StrEnum):
    MULTI_LINE = "multi_line"


@dataclass(frozen=True)
class LineSegment:
    """A straight segment from the previous end point."""

    end: Point


@dataclass(frozen=True)
class CubicSegment:
    """A cubic Bezier segment from the previous end point."""

    control1: Point
    control2: Point
    end: Point


type Segment = LineSegment | CubicSegment


@dataclass(frozen=True)
class PathData:
    """One uninterrupted stroke. A closed path ends at its start point."""

    start: Point
    segments: tuple[Segment, ...]
    closed: bool
    stroke_width: float
    layer: str


@dataclass(frozen=True)
class LineArtResult:
    """Line art in source-image coordinates: x to the right, y down, one unit per source pixel."""

    width: int
    height: int
    mode: GenerationMode
    engine: str
    paths: tuple[PathData, ...]
    notes: tuple[str, ...] = ()  # things the user should know about this result

    @property
    def segment_count(self) -> int:
        return sum(len(path.segments) for path in self.paths)
