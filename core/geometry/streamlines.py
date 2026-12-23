"""Evenly spaced curves that follow an orientation field.

Based on Jobard and Lefer, "Creating Evenly-Spaced Streamlines of Arbitrary Density" (1997),
with a separate spacing for every pixel. Candidates are traced in batches for speed and then
accepted one at a time, longest first.
"""

import cv2
import numpy as np
from numpy.typing import NDArray

from core.geometry.polyline import Polyline
from core.timing import stage

_STEP = 2.0  # pixels between traced points
_BATCH = 2048
_MAX_ROUNDS = 40
_MIN_ACCEPTED = 0.01  # stop when fewer candidates than this share find room
_STOP_RATIO = 0.6  # a line may come this close to another, relative to the spacing
_MAX_TURN = np.radians(150)  # total bend on each side of the starting point; prevents spirals
_MIN_CLARITY = 0.3  # interpolated directions shorter than this are contradictory
_STAMP_POINTS = 4

type Points = NDArray[np.float64]


@stage("Place strokes")
def place_streamlines(
    doubled_direction: NDArray[np.float32],
    spacing: NDArray[np.float32],
    min_length: float,
    max_length: float,
    max_lines: int,
    seed: int,
) -> tuple[list[Polyline], bool]:
    """Fill the image with lines, and tell whether the limit on their number was reached.

    `doubled_direction` holds the cosine and sine of the doubled angle for every pixel, and
    `spacing` the wanted distance between lines in pixels. No line enters infinite spacing.
    """
    random = np.random.default_rng(seed)
    open_area = np.isfinite(spacing)
    no_seed = np.zeros(spacing.shape, dtype=np.uint8)  # too close to a line to start another
    no_entry = np.zeros(spacing.shape, dtype=np.uint8)  # too close to a line to continue
    lines: list[Polyline] = []
    for _ in range(_MAX_ROUNDS):
        free = np.flatnonzero(open_area & (no_seed == 0))
        if len(free) == 0:
            break
        # Densely filled areas need more starting points.
        weight = 1 / spacing.ravel()[free].astype(np.float64) ** 2
        count = min(_BATCH, len(free))
        order = np.argsort(random.random(len(free)) ** (1 / weight * weight.mean()))
        y, x = np.divmod(free[order[-count:]], spacing.shape[1])
        candidates = _trace(np.column_stack([x, y]), doubled_direction, open_area, max_length / 2)
        accepted = 0
        for points, start in sorted(candidates, key=lambda item: -len(item[0])):
            x0, y0 = points[start].astype(int)
            if no_seed[y0, x0]:
                continue
            points = _free_part(points, start, no_entry)
            if (len(points) - 1) * _STEP < min_length:
                continue
            _stamp(points, spacing, no_seed, no_entry)
            lines.append(Polyline(points, closed=False))
            accepted += 1
            if len(lines) == max_lines:
                return lines, True
        if accepted < _MIN_ACCEPTED * count:
            break
    return lines, False


def _trace(
    seeds: NDArray[np.int64],
    doubled: NDArray[np.float32],
    open_area: NDArray[np.bool_],
    reach: float,
) -> list[tuple[Points, int]]:
    """Follow the field both ways from every seed. Return points and the seed's index in them."""
    steps = max(1, int(reach / _STEP))
    seeds = seeds.astype(np.float64)
    angle, _ = _direction(seeds, doubled)
    forward, forward_count = _follow(seeds, angle, doubled, open_area, steps)
    backward, backward_count = _follow(seeds, angle + np.pi, doubled, open_area, steps)
    return [
        (np.vstack([backward[behind:0:-1, i], forward[: ahead + 1, i]]), int(behind))
        for i, (ahead, behind) in enumerate(zip(forward_count, backward_count, strict=True))
    ]


def _follow(
    points: Points,
    angle: NDArray[np.float64],
    doubled: NDArray[np.float32],
    open_area: NDArray[np.bool_],
    steps: int,
) -> tuple[Points, NDArray[np.int64]]:
    """Trace all points at once. Return positions per step, and how many steps are valid."""
    height, width = open_area.shape
    track = np.empty((steps + 1, *points.shape))
    track[0] = points
    count = np.zeros(len(points), dtype=np.int64)
    alive = np.ones(len(points), dtype=bool)
    turned = np.zeros(len(points))
    for step in range(1, steps + 1):
        middle = points + _STEP / 2 * np.column_stack([np.cos(angle), np.sin(angle)])
        new_angle, clarity = _direction(middle, doubled)
        turn = (new_angle - angle + np.pi / 2) % np.pi - np.pi / 2  # either sign is the same line
        angle = angle + turn
        turned += turn
        points = points + _STEP * np.column_stack([np.cos(angle), np.sin(angle)])
        x, y = np.rint(points).astype(np.int64).T
        inside = (x >= 0) & (x < width) & (y >= 0) & (y < height)
        alive &= inside & (clarity > _MIN_CLARITY) & (np.abs(turned) < _MAX_TURN)
        alive[alive] = open_area[y[alive], x[alive]]
        if not alive.any():
            break
        track[step] = points
        count[alive] = step
    return track, count


def _direction(
    points: Points, doubled: NDArray[np.float32]
) -> tuple[NDArray[np.float64], NDArray[np.float32]]:
    """Interpolate the angle at each point, and how clear it is from 0 to 1."""
    where = points.astype(np.float32)[:, np.newaxis]
    vectors = cv2.remap(doubled, where, None, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
    cosine, sine = vectors.reshape(-1, 2).T
    return np.arctan2(sine, cosine).astype(np.float64) / 2, np.hypot(cosine, sine)


def _free_part(points: Points, start: int, no_entry: NDArray[np.uint8]) -> Points:
    """Return the stretch around the start that keeps its distance from other lines."""
    x, y = np.rint(points).astype(np.int64).T
    blocked = np.flatnonzero(no_entry[y, x])
    position = np.searchsorted(blocked, start)
    first = blocked[position - 1] + 1 if position > 0 else 0
    last = blocked[position] if position < len(blocked) else len(points)
    return points[first:last]


def _stamp(
    points: Points,
    spacing: NDArray[np.float32],
    no_seed: NDArray[np.uint8],
    no_entry: NDArray[np.uint8],
) -> None:
    """Reserve the space around a new line."""
    pixels = np.rint(points).astype(np.int32)
    for first in range(0, len(pixels) - 1, _STAMP_POINTS):
        part = pixels[first : first + _STAMP_POINTS + 1]
        x, y = part[len(part) // 2]
        distance = float(spacing[y, x])
        cv2.polylines(no_seed, [part], False, 1, max(1, round(2 * distance - 1)))
        cv2.polylines(no_entry, [part], False, 1, max(1, round(2 * _STOP_RATIO * distance - 1)))
