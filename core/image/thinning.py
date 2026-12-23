"""Reduce lines in a mask to one-pixel width without changing how they connect.

A pixel is only removed when its surroundings stay connected without it (it is "simple") and it
is not the end of a line. Pixels removed together never touch each other, so every removal is
safe. Common parallel methods such as Zhang-Suen can erase small shapes completely.
"""

import cv2
import numpy as np
from numpy.typing import NDArray

from core.timing import stage

# Neighbors in order around the pixel, starting to the right: (row offset, column offset).
_RING = ((0, 1), (-1, 1), (-1, 0), (-1, -1), (0, -1), (1, -1), (1, 0), (1, 1))
_SIDES = (0, 2, 4, 6)  # positions of the direct neighbors in the ring


@stage("Build graph")
def thin(mask: NDArray[np.uint8]) -> NDArray[np.uint8]:
    """Return the center lines of a mask as a mask with the values 0 and 255."""
    if mask.dtype != np.uint8 or mask.ndim != 2:
        raise ValueError(f"Expected an 8-bit mask, got {mask.dtype} {mask.shape}")
    image = np.pad((mask > 0).astype(np.uint8), 1)
    rows, columns = np.indices(image.shape, sparse=True)
    groups = [(rows % 2 == i) & (columns % 2 == j) for i in (0, 1) for j in (0, 1)]
    changed = True
    while changed:
        changed = False
        for side in _SIDES:  # peeling one side at a time keeps lines centered
            row, column = _RING[side]
            outside = np.roll(image, (-row, -column), axis=(0, 1)) == 0
            for group in groups:
                removable = _REMOVABLE[_neighbor_codes(image)] & outside & group & (image > 0)
                if removable.any():
                    image[removable] = 0
                    changed = True
    return image[1:-1, 1:-1] * 255


def _neighbor_codes(image: NDArray[np.uint8]) -> NDArray[np.int16]:
    """Return a number per pixel whose bits tell which neighbors are set."""
    kernel = np.zeros((3, 3), dtype=np.float32)
    for bit, (row, column) in enumerate(_RING):
        kernel[row + 1, column + 1] = 1 << bit
    return cv2.filter2D(image, cv2.CV_16S, kernel, borderType=cv2.BORDER_CONSTANT)


def _is_removable(code: int) -> bool:
    ring = [code >> bit & 1 for bit in range(8)]
    # Yokoi's connectivity number: how many separate groups the pixel connects.
    groups = sum(
        (1 - ring[side]) * (1 - (1 - ring[side + 1]) * (1 - ring[(side + 2) % 8]))
        for side in _SIDES
    )
    return groups == 1 and sum(ring) >= 2


_REMOVABLE = np.array([_is_removable(code) for code in range(256)])
