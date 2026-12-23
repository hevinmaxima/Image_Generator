"""The loaded source image."""

from dataclasses import dataclass
from pathlib import Path

import numpy as np
from numpy.typing import NDArray


@dataclass(frozen=True, eq=False)
class ImageDocument:
    """An upright 8-bit image and where it came from.

    `pixels` is a read-only, C-contiguous array shaped (height, width, channels), with three
    channels for RGB or four for RGBA with straight alpha.
    """

    pixels: NDArray[np.uint8]
    source_path: Path
    source_format: str
    source_sha256: str = ""  # of the file as it was loaded

    def __post_init__(self) -> None:
        pixels = self.pixels
        if pixels.dtype != np.uint8 or pixels.ndim != 3 or pixels.shape[2] not in (3, 4):
            raise ValueError(
                f"Expected 8-bit RGB or RGBA pixels, got {pixels.dtype} {pixels.shape}"
            )
        if not pixels.flags.c_contiguous:
            raise ValueError("Pixels must be C-contiguous")
        pixels.flags.writeable = False

    @property
    def width(self) -> int:
        return self.pixels.shape[1]

    @property
    def height(self) -> int:
        return self.pixels.shape[0]

    @property
    def has_alpha(self) -> bool:
        return self.pixels.shape[2] == 4
