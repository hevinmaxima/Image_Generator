"""Convert a loaded image to the common processing input."""

import cv2
import numpy as np
from numpy.typing import NDArray

from core.models.image_document import ImageDocument
from core.models.normalized_image import NormalizedImage
from core.timing import stage

DEFAULT_WORKING_SIZE = 1024


@stage("Prepare image")
def normalize_image(
    document: ImageDocument, working_size: int = DEFAULT_WORKING_SIZE
) -> NormalizedImage:
    """Place the image on white and reduce its longest side to at most `working_size` pixels.

    Images that are already small enough are not enlarged.
    """
    if working_size < 1:
        raise ValueError(f"Working size must be at least 1, got {working_size}")
    pixels = _flatten_on_white(document.pixels) if document.has_alpha else document.pixels
    scale = working_size / max(document.width, document.height)
    if scale < 1:
        size = (max(1, round(document.width * scale)), max(1, round(document.height * scale)))
        # Area averaging avoids the false edges that plain subsampling creates.
        pixels = cv2.resize(pixels, size, interpolation=cv2.INTER_AREA)
    return NormalizedImage(pixels, document.width, document.height)


def _flatten_on_white(pixels: NDArray[np.uint8]) -> NDArray[np.uint8]:
    alpha = pixels[:, :, 3:].astype(np.uint16)
    blended = pixels[:, :, :3] * alpha + 255 * (255 - alpha)
    return ((blended + 127) // 255).astype(np.uint8)
