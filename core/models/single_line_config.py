"""Settings of the Single Continuous Line mode."""

from dataclasses import dataclass

from core.models.emphasis_config import EmphasisConfig


@dataclass(frozen=True)
class RouteCosts:
    """What the route planner tries to avoid. Costs are in pixels of plain, new line."""

    disruption: float = 1.0  # extra cost per pixel where a connector has nothing to follow
    misalignment: float = 1.0  # extra cost per pixel for leaving a line at a sharp angle
    branch: float = 6.0  # fixed cost of attaching a connector anywhere but at a line's end
    retrace: float = 0.25  # cost per pixel of drawing over an existing line again

    def __post_init__(self) -> None:
        if min(self.disruption, self.misalignment, self.branch) < 0:
            raise ValueError("Costs must not be negative")
        if self.retrace <= 0:
            raise ValueError("retrace must be positive")


@dataclass(frozen=True)
class SingleLineConfig:
    """Lengths are percentages of the image's longest side."""

    detail: int = 30  # 0 keeps only the strongest edges, 100 also keeps faint ones
    min_component_percent: float = 5.0  # separate pieces with less line than this are left out
    min_spur_percent: float = 0.8  # side branches shorter than this are left out
    line_width_percent: float = 0.2
    working_size: int = 1024
    costs: RouteCosts = RouteCosts()
    emphasis: EmphasisConfig = EmphasisConfig()

    def __post_init__(self) -> None:
        if not 0 <= self.detail <= 100:
            raise ValueError("detail must be from 0 to 100")
        if min(self.min_component_percent, self.min_spur_percent) < 0:
            raise ValueError("Minimum lengths must not be negative")
        if self.line_width_percent <= 0:
            raise ValueError("line_width_percent must be positive")
        if self.working_size < 1:
            raise ValueError("working_size must be at least 1")
