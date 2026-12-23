"""Find points that are close to each other without comparing all pairs."""

from collections.abc import Iterator

import numpy as np
from numpy.typing import NDArray

type Points = NDArray[np.float64]
type Indices = NDArray[np.int64]

_MAX_PAIRS = 4_000_000  # examined at once, to limit memory


def pairs_within(
    points: Points, queries: Indices, radius: float
) -> Iterator[tuple[Indices, Indices, Points]]:
    """Yield batches of query index, neighbor index, and distance, for distances up to `radius`.

    A point is not its own neighbor. Coordinates must not be negative.
    """
    cells = np.floor(points / radius).astype(np.int64) + 1
    stride = int(cells[:, 0].max()) + 2
    keys = cells[:, 1] * stride + cells[:, 0]
    order = np.argsort(keys, kind="stable")
    sorted_keys = keys[order]
    # Three neighboring cells of a row are contiguous, so three ranges cover all nine cells.
    centers = keys[queries, np.newaxis] + stride * np.array([-1, 0, 1])
    first = np.searchsorted(sorted_keys, centers - 1, side="left")
    counts = np.searchsorted(sorted_keys, centers + 1, side="right") - first

    batches = np.cumsum(counts.sum(axis=1)) // _MAX_PAIRS
    for batch in np.unique(batches):
        rows = np.flatnonzero(batches == batch)
        begins, sizes = first[rows].ravel(), counts[rows].ravel()
        query = np.repeat(np.repeat(queries[rows], 3), sizes)
        offsets = np.arange(sizes.sum()) - np.repeat(np.cumsum(sizes) - sizes, sizes)
        neighbor = order[np.repeat(begins, sizes) + offsets]
        distance = np.hypot(*(points[neighbor] - points[query]).T)
        near = (distance <= radius) & (neighbor != query)
        yield query[near], neighbor[near], distance[near]
