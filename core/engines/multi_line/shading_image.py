"""The image that shading strategies work on."""

import cv2

from core.image.normalization import DEFAULT_WORKING_SIZE, normalize_image
from core.image.operations import GrayImage, to_grayscale
from core.models.image_document import ImageDocument


def prepare_shading_image(document: ImageDocument) -> GrayImage:
    """Return a grayscale image with a fixed longest side.

    Small images are enlarged, because stroke spacing needs a fine enough grid.
    """
    gray = to_grayscale(normalize_image(document, DEFAULT_WORKING_SIZE))
    height, width = gray.shape
    scale = DEFAULT_WORKING_SIZE / max(height, width)
    if scale <= 1:
        return gray
    size = (max(1, round(width * scale)), max(1, round(height * scale)))
    return cv2.resize(gray, size, interpolation=cv2.INTER_LINEAR)
