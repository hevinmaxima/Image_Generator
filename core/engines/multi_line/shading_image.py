"""The image that shading strategies work on."""

import cv2
import numpy as np

from core.image.importance import measure_importance
from core.image.normalization import DEFAULT_WORKING_SIZE, normalize_image
from core.image.operations import GrayImage, to_grayscale
from core.image.tone import FloatMap
from core.models.emphasis_config import EmphasisConfig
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


def measure_shading_focus(
    document: ImageDocument, shape: tuple[int, int], emphasis: EmphasisConfig
) -> FloatMap | float:
    """Return a factor for the amount of shading: 1 on the subject, and less elsewhere."""
    if emphasis.subject_focus == 0:
        return 1.0
    importance = measure_importance(
        normalize_image(document, DEFAULT_WORKING_SIZE), emphasis.subject_area, shape
    )
    # Everything from half importance on counts as the subject.
    background = 1 - np.clip(2 * importance, 0, 1)
    return 1 - emphasis.subject_focus / 100 * 0.85 * background
