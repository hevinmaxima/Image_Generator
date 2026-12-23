"""A saved piece of work."""

from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

from core.models.line_art import LineArtResult
from core.models.line_style import LineStyle
from core.models.multi_line_config import MultiLineConfig
from core.models.single_line_config import SingleLineConfig

type ProjectConfig = MultiLineConfig | SingleLineConfig


@dataclass(frozen=True)
class SourceReference:
    """Identifies the source image, which is not part of the project."""

    path: Path
    sha256: str
    width: int
    height: int
    format: str


@dataclass(frozen=True)
class ExportRecord:
    path: Path
    exported_at: datetime


@dataclass(frozen=True)
class Project:
    id: str
    created_at: datetime
    source: SourceReference
    settings: ProjectConfig = field(default_factory=MultiLineConfig)  # as last shown to the user
    result: LineArtResult | None = None
    result_settings: ProjectConfig | None = None  # those that the result was made with
    exports: tuple[ExportRecord, ...] = ()
    style: LineStyle = LineStyle()
