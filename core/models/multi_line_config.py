"""Selection of the strategies used for one multi-line drawing."""

from dataclasses import dataclass, field

from core.models.contour_config import ContourConfig
from core.models.emphasis_config import EmphasisConfig
from core.models.shading_config import FlowConfig, HatchingConfig


@dataclass(frozen=True)
class MultiLineConfig:
    """Uses contours, one shading strategy, or both. Strategies set to None are not used."""

    contours: ContourConfig | None = field(default_factory=ContourConfig)
    shading: FlowConfig | HatchingConfig | None = None
    emphasis: EmphasisConfig = EmphasisConfig()

    def __post_init__(self) -> None:
        if self.contours is None and self.shading is None:
            raise ValueError("At least one strategy must be selected")
