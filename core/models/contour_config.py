"""Settings of the contour-based multi-line engine."""

from dataclasses import dataclass


@dataclass(frozen=True)
class ContourConfig:
    """Lengths and widths are percentages of the image's longest side, so results are comparable
    between small and large images.
    """

    detail: int = 50  # 0 keeps only the strongest edges, 100 also keeps faint ones
    min_length_percent: float = 2.0  # shorter lines are treated as noise
    line_width_percent: float = 0.15
    working_size: int = 1024
    max_paths: int = 2000  # safety limit; the longest lines are kept

    def __post_init__(self) -> None:
        if not 0 <= self.detail <= 100:
            raise ValueError("detail must be from 0 to 100")
        if not 0 <= self.min_length_percent <= 100:
            raise ValueError("min_length_percent must be from 0 to 100")
        if self.line_width_percent <= 0:
            raise ValueError("line_width_percent must be positive")
        if self.working_size < 1 or self.max_paths < 1:
            raise ValueError("working_size and max_paths must be at least 1")
