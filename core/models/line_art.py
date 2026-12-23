"""Generated vector line art."""

from dataclasses import dataclass
from enum import StrEnum

type Point = tuple[float, float]


class GenerationMode(StrEnum):
    MULTI_LINE = "multi_line"
    SINGLE_LINE = "single_line"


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


class ReportStatus(StrEnum):
    SUCCESS = "success"
    WARNING = "warning"  # one continuous line, but with visible compromises
    FAILURE = "failure"  # not one continuous line; must not be presented or exported as one


@dataclass(frozen=True)
class SingleLineReport:
    """Measured properties of a single-line drawing. Lengths are in source pixels."""

    move_commands: int  # in the SVG path; exactly one is allowed
    subpaths: int
    point_count: int
    path_length: float  # the whole trajectory, including retraced parts
    retraced_length: float
    connector_count: int  # lines added to join parts of the image
    connector_length: float
    longest_connector: float
    intersections: int  # places where the visible line crosses or touches itself
    joined_components: int
    omitted_length: float  # detected lines left out as too short
    errors: tuple[str, ...]
    warnings: tuple[str, ...]
    suppressed_length: float = 0.0  # detected lines left out as texture or background

    @property
    def is_single_connected_path(self) -> bool:
        return not self.errors

    @property
    def status(self) -> ReportStatus:
        if self.errors:
            return ReportStatus.FAILURE
        return ReportStatus.WARNING if self.warnings else ReportStatus.SUCCESS


@dataclass(frozen=True)
class LineArtResult:
    """Line art in source-image coordinates: x to the right, y down, one unit per source pixel."""

    width: int
    height: int
    mode: GenerationMode
    engine: str
    paths: tuple[PathData, ...]
    notes: tuple[str, ...] = ()  # things the user should know about this result
    report: SingleLineReport | None = None  # only for single-line drawings

    @property
    def segment_count(self) -> int:
        return sum(len(path.segments) for path in self.paths)
