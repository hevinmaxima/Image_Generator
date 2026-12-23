"""Tone and local orientation maps that guide strokes."""

from dataclasses import dataclass

import cv2
import numpy as np
from numpy.typing import NDArray

from core.image.operations import GrayImage, compute_gradients
from core.timing import stage

type FloatMap = NDArray[np.float32]

_MIN_TONE_RANGE = 32  # gray levels; flatter images are not stretched, which would amplify noise
_TENSOR_SCALES = ((4.0, 1.0), (16.0, 0.3), (48.0, 0.1))  # smoothing distance and weight


@stage("Measure tone and direction")
def measure_darkness(gray: GrayImage, smoothing: float) -> FloatMap:
    """Return smoothed darkness from 0 (white) to 1 (black).

    The image's tones are stretched to the full range, ignoring 2 % at either end.
    """
    low, high = np.percentile(gray, (2, 98))
    if high - low < _MIN_TONE_RANGE:
        low, high = 0, 255
    darkness = np.clip((high - gray.astype(np.float32)) / (high - low), 0, 1).astype(np.float32)
    return cv2.GaussianBlur(darkness, (0, 0), smoothing)


@stage("Measure tone and direction")
def measure_edge_strength(gray: GrayImage, smoothing: float) -> FloatMap:
    """Return smoothed edge strength from 0 to 1, where 1 is a strong edge."""
    magnitude = compute_gradients(gray).magnitude
    return np.clip(cv2.GaussianBlur(magnitude, (0, 0), smoothing) / 20, 0, 1)


@dataclass(frozen=True, eq=False)
class OrientationField:
    """The direction along local structure, such as an edge or a strand of hair.

    Directions have no sign: a line has the same orientation both ways. They are therefore
    stored as the cosine and sine of the doubled angle, which can be interpolated safely.
    """

    doubled: NDArray[np.float32]  # shaped (height, width, 2), unit length

    @property
    def angle(self) -> FloatMap:
        """Return angles in radians from -pi/2 to pi/2, with y pointing down."""
        return np.arctan2(self.doubled[:, :, 1], self.doubled[:, :, 0]) / 2


@stage("Measure tone and direction")
def estimate_orientation(gray: GrayImage) -> OrientationField:
    """Estimate orientation with structure tensors at several scales.

    Clear local structure wins. Flat areas take over the orientation of their wider
    surroundings, and an image without any structure gets lines rising to the right.
    """
    gradients = compute_gradients(gray)
    # The doubled angle of the gradient is that of the structure plus a half turn.
    difference = gradients.dx**2 - gradients.dy**2
    product = 2 * gradients.dx * gradients.dy
    cosine = np.zeros_like(difference)
    sine = np.full_like(difference, -1e-6)
    for smoothing, weight in _TENSOR_SCALES:
        cosine -= weight * cv2.GaussianBlur(difference, (0, 0), smoothing)
        sine -= weight * cv2.GaussianBlur(product, (0, 0), smoothing)
    length = np.maximum(np.hypot(cosine, sine), 1e-12)
    return OrientationField(np.dstack([cosine / length, sine / length]).astype(np.float32))
