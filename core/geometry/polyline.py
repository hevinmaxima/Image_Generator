"""Ordered points forming an open line or a closed loop."""

from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray


@dataclass(frozen=True, eq=False)
class Polyline:
    """Points shaped (count, 2) as x, y. A closed polyline does not repeat its first point."""

    points: NDArray[np.float64]
    closed: bool

    @property
    def length(self) -> float:
        points = np.vstack([self.points, self.points[:1]]) if self.closed else self.points
        return float(np.hypot(*np.diff(points, axis=0).T).sum())
