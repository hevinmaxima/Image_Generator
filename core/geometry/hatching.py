"""Straight hatching whose line density follows a tone map."""

import cv2
import numpy as np
from numpy.typing import NDArray

from core.timing import stage

# Lines repeat in groups of eight. The first line of a group appears in light areas, and the
# others join in this order as the tone gets darker, so lines stay evenly spread.
_ORDER = np.array([0, 4, 2, 6, 1, 5, 3, 7])
_THRESHOLDS = (_ORDER + 0.5) / len(_ORDER)


@stage("Place strokes")
def hatch_lines(
    darkness: NDArray[np.float32], spacing: float, angle: float, min_length: float
) -> NDArray[np.float64]:
    """Return strokes shaped (count, 2, 2): start and end points as x, y in pixels.

    Lines are `spacing` apart where darkness is 1, and proportionally fewer where it is lower.
    Strokes shorter than `min_length` are left out. The angle is in degrees and counts from
    horizontal, rising to the right.
    """
    height, width = darkness.shape
    along = np.array([np.cos(np.radians(angle)), -np.sin(np.radians(angle))])
    across = np.array([-along[1], along[0]])
    center = np.array([(width - 1) / 2, (height - 1) / 2])
    reach = np.hypot(width, height) / 2 + 1
    count = int(reach // spacing)
    numbers = np.arange(-count, count + 1)
    steps = np.arange(-np.ceil(reach), np.ceil(reach) + 1)

    x = center[0] + numbers[:, np.newaxis] * spacing * across[0] + steps * along[0]
    y = center[1] + numbers[:, np.newaxis] * spacing * across[1] + steps * along[1]
    # Everything outside the image counts as brighter than white.
    tone = cv2.remap(
        darkness,
        x.astype(np.float32),
        y.astype(np.float32),
        cv2.INTER_LINEAR,
        borderMode=cv2.BORDER_CONSTANT,
        borderValue=-1000,
    )
    drawn = tone > _THRESHOLDS[numbers % len(_ORDER), np.newaxis]
    changes = np.diff(np.pad(drawn, ((0, 0), (1, 1))).astype(np.int8), axis=1)
    rows, first = np.nonzero(changes == 1)
    last = np.nonzero(changes == -1)[1] - 1
    long_enough = last - first >= max(min_length, 1)
    rows, first, last = rows[long_enough], first[long_enough], last[long_enough]
    starts = np.column_stack([x[rows, first], y[rows, first]])
    ends = np.column_stack([x[rows, last], y[rows, last]])
    return np.stack([starts, ends], axis=1)
