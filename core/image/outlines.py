"""The structural lines that both generation modes start from."""

from core.image.operations import (
    CannyConfig,
    DenoiseConfig,
    Mask,
    denoise,
    detect_edges,
    normalize_contrast,
    to_grayscale,
)
from core.models.normalized_image import NormalizedImage
from core.timing import stage


@stage("Find edges")
def detect_outlines(image: NormalizedImage, detail: int) -> Mask:
    """Return a mask of thin edges.

    Detail 0 keeps only the strongest edges, and 100 also keeps faint ones.
    """
    gray = denoise(to_grayscale(image), _denoise_config(detail))
    return detect_edges(normalize_contrast(gray), _canny_config(detail))


def _denoise_config(detail: int) -> DenoiseConfig:
    # From 50 gray levels at detail 0 to 18 at detail 100; 30 in the middle.
    return DenoiseConfig(color_sigma=50 * (18 / 50) ** (detail / 100))


def _canny_config(detail: int) -> CannyConfig:
    # Equal slider steps change the threshold by equal ratios; 24 in the middle.
    high = 58 * (10 / 58) ** (detail / 100)
    return CannyConfig(low=0.4 * high, high=high)
