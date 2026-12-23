"""Turn a mask of thin edges into ordered polylines.

Edges are followed along their center. Outline-based contour extraction would instead walk around
both sides of each thin edge and produce every line twice.
"""

import numpy as np
from numpy.typing import NDArray

from core.geometry.polyline import Polyline

_DIRECTION_STEPS = 6  # pixels used to estimate a line's direction at a junction
_MIN_STRAIGHTNESS = np.cos(np.radians(40))  # larger bends are not joined at a junction

type _End = tuple[int, int]  # chain index, and 0 for its first or -1 for its last pixel


def trace_edges(mask: NDArray[np.uint8]) -> list[Polyline]:
    """Return the lines in a mask of one-pixel-wide edges, in pixel coordinates.

    Where lines meet, the two that continue each other most directly are joined into one stroke.
    Isolated pixels are ignored.
    """
    stride = mask.shape[1] + 2  # padding keeps neighbors from wrapping around rows
    neighbors = _pixel_neighbors(np.pad(mask, 1), stride)
    chains, loops = _split_at_junctions(neighbors)
    strokes = _join_chains(chains, neighbors, stride)
    strokes += [(loop, True) for loop in loops]
    return [_to_polyline(pixels, closed, stride) for pixels, closed in strokes]


def _pixel_neighbors(mask: NDArray[np.uint8], stride: int) -> dict[int, list[int]]:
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


def _split_at_junctions(neighbors: dict[int, list[int]]) -> tuple[list[list[int]], list[list[int]]]:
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


def _join_chains(
    chains: list[list[int]], neighbors: dict[int, list[int]], stride: int
) -> list[tuple[list[int], bool]]:
    links = _link_ends(chains, neighbors, stride)
    joined: set[int] = set()
    strokes = []

    def walk(end: _End) -> list[int]:
        """Collect pixels from the given end onward, through all linked chains."""
        pixels: list[int] = []
        next_end: _End | None = end
        while next_end is not None and next_end[0] not in joined:
            index, side = next_end
            joined.add(index)
            chain = chains[index] if side == 0 else chains[index][::-1]
            pixels += chain[1:] if pixels else chain
            next_end = links.get((index, -1 if side == 0 else 0))
        return pixels

    for index in range(len(chains)):
        for side in (0, -1):
            if index not in joined and (index, side) not in links:
                strokes.append((walk((index, side)), False))
    for index in range(len(chains)):
        if index not in joined:  # only rings of linked chains are left
            strokes.append((walk((index, 0))[:-1], True))
    return strokes


def _link_ends(
    chains: list[list[int]], neighbors: dict[int, list[int]], stride: int
) -> dict[_End, _End]:
    """Pair up the chain ends that continue each other at each junction."""
    ends_at: dict[int, list[tuple[_End, complex]]] = {}
    for index, chain in enumerate(chains):
        for side in (0, -1):
            pixel = chain[side]
            if len(neighbors[pixel]) < 3:
                continue
            inner = chain[: _DIRECTION_STEPS + 1] if side == 0 else chain[-_DIRECTION_STEPS - 1 :]
            y0, x0 = divmod(pixel, stride)
            y1, x1 = divmod(inner[-1 if side == 0 else 0], stride)
            vector = complex(x1 - x0, y1 - y0)
            if vector:
                ends_at.setdefault(pixel, []).append(((index, side), vector / abs(vector)))

    links: dict[_End, _End] = {}
    for ends in ends_at.values():
        candidates = sorted(
            (
                (-(first[1] * second[1].conjugate()).real, first[0], second[0])
                for position, first in enumerate(ends)
                for second in ends[position + 1 :]
            ),
            reverse=True,
        )
        for straightness, first_end, second_end in candidates:
            if straightness < _MIN_STRAIGHTNESS:
                break
            if first_end not in links and second_end not in links:
                links[first_end] = second_end
                links[second_end] = first_end
    return links


def _to_polyline(pixels: list[int], closed: bool, stride: int) -> Polyline:
    y, x = np.divmod(np.array(pixels), stride)
    return Polyline(np.column_stack([x, y]).astype(np.float64) - 1, closed)
