"""The common input of all image processing."""

from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray


@dataclass(frozen=True, eq=False)
class NormalizedImage:
    """An opaque 8-bit RGB image at working resolution.

    `pixels` is a read-only array shaped (height, width, 3). The source size is kept so results
    can be mapped back to source coordinates.
    """

    pixels: NDArray[np.uint8]
    source_width: int
    source_height: int

    def __post_init__(self) -> None:
        pixels = self.pixels
        if pixels.dtype != np.uint8 or pixels.ndim != 3 or pixels.shape[2] != 3:
            raise ValueError(f"Expected 8-bit RGB pixels, got {pixels.dtype} {pixels.shape}")
        pixels.flags.writeable = False

    @property
    def width(self) -> int:
        return self.pixels.shape[1]

    @property
    def height(self) -> int:
        return self.pixels.shape[0]
