"""Follow connected pixels in a mask of thin lines.

Pixels are identified by one number, `row * stride + column`.
"""

import numpy as np
from numpy.typing import NDArray


def pixel_neighbors(mask: NDArray[np.uint8], stride: int) -> dict[int, list[int]]:
    """Map each edge pixel to its neighbors, skipping diagonals that shortcut a corner pixel."""
    pixels = np.flatnonzero(mask).tolist()
    present = set(pixels)
    neighbors = {}
    for pixel in pixels:
        up, down = pixel - stride in present, pixel + stride in present
        left, right = pixel - 1 in present, pixel + 1 in present
        found = []
        if up:
            found.append(pixel - stride)
        if right:
            found.append(pixel + 1)
        if down:
            found.append(pixel + stride)
        if left:
            found.append(pixel - 1)
        if not (up or right) and pixel - stride + 1 in present:
            found.append(pixel - stride + 1)
        if not (right or down) and pixel + stride + 1 in present:
            found.append(pixel + stride + 1)
        if not (down or left) and pixel + stride - 1 in present:
            found.append(pixel + stride - 1)
        if not (left or up) and pixel - stride - 1 in present:
            found.append(pixel - stride - 1)
        neighbors[pixel] = found
    return neighbors


def split_at_junctions(neighbors: dict[int, list[int]]) -> tuple[list[list[int]], list[list[int]]]:
    """Return chains between end or junction pixels, and loops without any."""
    chains, loops = [], []
    used: set[tuple[int, int]] = set()
    visited: set[int] = set()

    def follow(start: int, following: int) -> list[int]:
        chain = [start, following]
        used.add((following, start))
        while len(neighbors[chain[-1]]) == 2 and chain[-1] != start:
            first, second = neighbors[chain[-1]]
            chain.append(second if first == chain[-2] else first)
        used.add((chain[-1], chain[-2]))
        visited.update(chain)
        return chain

    for pixel, adjacent in neighbors.items():
        if len(adjacent) == 2:
            continue
        for following in adjacent:
            if (pixel, following) not in used:
                chains.append(follow(pixel, following))
    for pixel, adjacent in neighbors.items():
        if len(adjacent) == 2 and pixel not in visited:
            loops.append(follow(pixel, adjacent[0])[:-1])
    return chains, loops
