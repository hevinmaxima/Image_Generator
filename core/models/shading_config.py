"""Settings of the strategies that express tone with many strokes.

Lengths, widths, and spacings are percentages of the image's longest side.
"""

from dataclasses import dataclass


def spacing_percent(density: int) -> float:
    """Return the distance between strokes in the darkest areas."""
    # Equal density steps change the distance by equal ratios; 0.5 % in the middle.
    return 1.0 * 0.25 ** (density / 100)


@dataclass(frozen=True)
class FlowConfig:
    """Settings of the flow-line strategy."""

    density: int = 50  # 0 to 100
    max_length_percent: float = 12.0
    min_length_percent: float = 1.0
    edge_emphasis: float = 0.5  # 0 places strokes by tone alone, 1 also strongly by edges
    line_width_percent: float = 0.1
    max_paths: int = 6000  # safety limit
    seed: int = 0  # the same seed gives the same drawing

    def __post_init__(self) -> None:
        _check_common(self.density, self.min_length_percent, self.line_width_percent)
        if not self.min_length_percent <= self.max_length_percent <= 100:
            raise ValueError("max_length_percent must be from min_length_percent to 100")
        if not 0 <= self.edge_emphasis <= 1:
            raise ValueError("edge_emphasis must be from 0 to 1")
        if self.max_paths < 1:
            raise ValueError("max_paths must be at least 1")


@dataclass(frozen=True)
class HatchingConfig:
    """Settings of the straight hatching strategy."""

    density: int = 50  # 0 to 100
    angle: float = 45.0  # degrees; 0 is horizontal, and positive angles rise to the right
    cross: bool = False  # add a second direction, in dark areas only
    min_length_percent: float = 0.8
    line_width_percent: float = 0.1
    max_paths: int = 6000  # safety limit; the longest strokes are kept

    def __post_init__(self) -> None:
        _check_common(self.density, self.min_length_percent, self.line_width_percent)
        if self.max_paths < 1:
            raise ValueError("max_paths must be at least 1")


def _check_common(density: int, min_length_percent: float, line_width_percent: float) -> None:
    if not 0 <= density <= 100:
        raise ValueError("density must be from 0 to 100")
    if not 0 < min_length_percent <= 100:
        raise ValueError("min_length_percent must be above 0 and at most 100")
    if line_width_percent <= 0:
        raise ValueError("line_width_percent must be positive")
