"""Independent image-processing operations.

Unless noted otherwise, a grayscale image is an 8-bit array shaped (height, width), and a mask is
the same with only the values 0 and 255. No operation modifies its input. Settings measured in
pixels apply at working resolution.
"""

from dataclasses import dataclass
from enum import StrEnum

import cv2
import numpy as np
from numpy.typing import NDArray

from core.models.normalized_image import NormalizedImage

GrayImage = NDArray[np.uint8]
Mask = NDArray[np.uint8]


class ThresholdMethod(StrEnum):
    """How the boundary between dark and light is chosen."""

    FIXED = "fixed"  # one given level
    OTSU = "otsu"  # one level, chosen from the image histogram
    ADAPTIVE = "adaptive"  # a level per pixel, from its neighborhood


@dataclass(frozen=True)
class DenoiseConfig:
    """Bilateral filter settings."""

    color_sigma: float = 30.0  # gray-level differences well above this are kept as edges
    spatial_sigma: float = 3.0  # smoothing distance in pixels

    def __post_init__(self) -> None:
        _require(self.color_sigma > 0, "color_sigma must be positive")
        _require(self.spatial_sigma > 0, "spatial_sigma must be positive")


@dataclass(frozen=True)
class ContrastConfig:
    """CLAHE (contrast-limited adaptive histogram equalization) settings."""

    clip_limit: float = 2.0  # higher values allow stronger amplification
    grid_size: int = 8  # tiles per side

    def __post_init__(self) -> None:
        _require(self.clip_limit > 0, "clip_limit must be positive")
        _require(self.grid_size >= 1, "grid_size must be at least 1")


@dataclass(frozen=True)
class ThresholdConfig:
    """Threshold settings. Each method uses only the settings marked for it."""

    method: ThresholdMethod = ThresholdMethod.ADAPTIVE
    level: int = 128  # fixed: values up to and including this are dark
    block_size: int = 31  # adaptive: neighborhood width in pixels
    offset: float = 8.0  # adaptive: how much darker than its surroundings a pixel must be

    def __post_init__(self) -> None:
        _require(0 <= self.level <= 255, "level must be from 0 to 255")
        _require(
            self.block_size >= 3 and self.block_size % 2 == 1,
            "block_size must be an odd number of at least 3",
        )


@dataclass(frozen=True)
class CannyConfig:
    """Canny thresholds, in gray levels per pixel like `Gradients.magnitude`."""

    low: float = 10.0  # weak edges above this are kept when connected to a strong edge
    high: float = 25.0  # strong edges are always kept

    def __post_init__(self) -> None:
        _require(0 <= self.low <= self.high, "thresholds must satisfy 0 <= low <= high")


@dataclass(frozen=True, eq=False)
class Gradients:
    """Per-pixel intensity change as 32-bit floats, in gray levels per pixel."""

    dx: NDArray[np.float32]  # positive when brightness increases to the right
    dy: NDArray[np.float32]  # positive when brightness increases downward

    @property
    def magnitude(self) -> NDArray[np.float32]:
        return cv2.magnitude(self.dx, self.dy)

    @property
    def direction(self) -> NDArray[np.float32]:
        """Direction of increasing brightness in radians; edges run perpendicular to it."""
        return np.arctan2(self.dy, self.dx)


# The 3x3 Sobel weights sum to 8, so dividing by 8 gives gray levels per pixel.
_SOBEL_GAIN = 8.0


def to_grayscale(image: NormalizedImage) -> GrayImage:
    """Convert to perceived brightness (Rec. 601 luma)."""
    return cv2.cvtColor(image.pixels, cv2.COLOR_RGB2GRAY)


def denoise(gray: GrayImage, config: DenoiseConfig | None = None) -> GrayImage:
    """Smooth noise and fine texture while keeping strong edges sharp."""
    _require_gray(gray)
    config = config or DenoiseConfig()
    return cv2.bilateralFilter(gray, 0, config.color_sigma, config.spatial_sigma)


def normalize_contrast(gray: GrayImage, config: ContrastConfig | None = None) -> GrayImage:
    """Even out local contrast so detail in dark and bright regions becomes comparable.

    This also amplifies noise, so denoise first.
    """
    _require_gray(gray)
    config = config or ContrastConfig()
    grid = (config.grid_size, config.grid_size)
    return cv2.createCLAHE(clipLimit=config.clip_limit, tileGridSize=grid).apply(gray)


def threshold(gray: GrayImage, config: ThresholdConfig | None = None) -> Mask:
    """Return a mask of the dark regions."""
    _require_gray(gray)
    config = config or ThresholdConfig()
    if config.method is ThresholdMethod.ADAPTIVE:
        return cv2.adaptiveThreshold(
            gray,
            255,
            cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
            cv2.THRESH_BINARY_INV,
            config.block_size,
            config.offset,
        )
    if config.method is ThresholdMethod.FIXED:
        return cv2.threshold(gray, config.level, 255, cv2.THRESH_BINARY_INV)[1]
    if gray.min() == gray.max():
        return np.zeros_like(gray)  # Otsu needs two levels; a flat image has no dark region
    return cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY_INV | cv2.THRESH_OTSU)[1]


def detect_edges(gray: GrayImage, config: CannyConfig | None = None) -> Mask:
    """Return a mask of thin edges found with the Canny method."""
    _require_gray(gray)
    config = config or CannyConfig()
    return cv2.Canny(
        gray, config.low * _SOBEL_GAIN, config.high * _SOBEL_GAIN, apertureSize=3, L2gradient=True
    )


def detect_gradient_edges(gradients: Gradients, config: CannyConfig) -> Mask:
    """Return a mask of thin edges like `detect_edges`, from given gradients."""
    dx, dy = (
        np.rint(change * _SOBEL_GAIN).clip(-32768, 32767).astype(np.int16)
        for change in (gradients.dx, gradients.dy)
    )
    return cv2.Canny(dx, dy, config.low * _SOBEL_GAIN, config.high * _SOBEL_GAIN, L2gradient=True)


def compute_gradients(gray: GrayImage) -> Gradients:
    """Measure intensity change with 3x3 Sobel filters."""
    _require_gray(gray)
    return Gradients(
        dx=cv2.Sobel(gray, cv2.CV_32F, 1, 0, ksize=3, scale=1 / _SOBEL_GAIN),
        dy=cv2.Sobel(gray, cv2.CV_32F, 0, 1, ksize=3, scale=1 / _SOBEL_GAIN),
    )


def _require_gray(gray: GrayImage) -> None:
    if gray.dtype != np.uint8 or gray.ndim != 2 or gray.size == 0:
        raise ValueError(f"Expected an 8-bit grayscale image, got {gray.dtype} {gray.shape}")


def _require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)
